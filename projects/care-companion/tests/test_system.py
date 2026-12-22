import copy
import json
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import time
import unittest
from unittest.mock import patch
from urllib.error import URLError, HTTPError
from urllib.request import Request

from fusion import MC, analyze, scenario
from relay import Relay, http
from server import make_server
from storage import Store


class FusionTests(unittest.TestCase):
    def test_original_case(self):
        result = analyze(MC['input'])
        expected = MC['expected_output']
        for key in ('event_type','risk_level','confidence','risk_score','status'):
            self.assertEqual(result[key], expected[key])
        self.assertEqual(len(result['evidence']),3)
        self.assertTrue(result['companion_action']['enabled'])
        self.assertIn('成人',result['recommended_actions'][0])
        self.assertIn('医疗',result['disclaimer'])

    def test_normal_and_edge_cases(self):
        for scene, level in [('sleep','normal'),('awake','normal'),('knee','medium'),
                             ('conflict','medium'),('blocked','medium')]:
            with self.subTest(scene=scene):
                self.assertEqual(analyze(scenario(scene))['risk_level'],level)
        self.assertFalse(analyze(scenario('blocked'))['details']['vision']['valid'])

    def test_alignment_and_missing_features(self):
        f = scenario('climb')
        f['vision']['timestamp']='2026-11-25T15:47:03.501+08:00'
        self.assertNotEqual(analyze(f)['risk_level'],'high')
        f['vision']['timestamp']='2026-11-25T15:47:03.500+08:00'
        self.assertEqual(analyze(f)['risk_level'],'high')
        del f['mmwave']
        self.assertNotEqual(analyze(f)['risk_level'],'high')
        f=scenario('sleep')
        del f['vision']
        self.assertEqual(analyze(f)['risk_level'],'observe')

    def test_validation(self):
        for bad in [True,1.1,-1,None,float('nan'),'0.9']:
            f=scenario('climb')
            f['vision']['confidence']=bad
            with self.assertRaises(ValueError):
                analyze(f)
        for bad in [None,'',{}, {'timestamp':'2026-05-04'}]:
            with self.assertRaises(ValueError):
                analyze(bad)


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)/'demo.sqlite3'
        self.store=Store(self.path,True)

    def test_repeat_dedup_and_restart(self):
        self.store.write('scene',{'name':'climb'})
        self.store.write('scene',{'name':'climb'})
        self.store.write('scene',{'name':'sleep'})
        events=Store(self.path,True).snapshot()['events']
        self.assertEqual(len(events),1)
        self.assertEqual(events[0]['hits'],2)
        self.assertIsNone(events[0]['closed'])
        self.assertEqual(events[0]['frame'],MC['input'])

    def test_ack_required_and_observation_window(self):
        self.store.write('scene',{'name':'climb'})
        a={'id':1,'outcome':'handled','note':'已查看'}
        with self.assertRaises(ValueError):
            self.store.write('resolve',a)
        self.store.write('ack',a)
        with self.assertRaises(ValueError):
            self.store.write('resolve',a)
        with patch('storage.time.time',return_value=time.time()+16):
            self.store.write('resolve',a)
        saved=Store(self.path,True).snapshot()['events'][0]
        self.assertEqual(saved['note'],'已查看')
        self.assertGreaterEqual(saved['closed']-saved['ack'],15)

    def test_record_retry_and_rollback(self):
        p={'kind':'temp','value':100,'request_id':'case-1'}
        with self.assertRaises(ValueError):
            self.store.write('records',p)
        p['value']=36.7
        self.store.write('records',p)
        self.store.write('records',p)
        records=[x for x in self.store.snapshot()['records'] if x['source']=='manual']
        self.assertEqual(len(records),1)
        self.store.write('remove',{'id':records[0]['id']})
        self.assertTrue(all(r['source']!='manual' for r in self.store.snapshot()['records']))

    def test_delayed_frame_does_not_override_current_state(self):
        frame=copy.deepcopy(MC['input'])
        frame['timestamp']='2020-01-01T01:00:00Z'
        result=self.store.write('frames',{'input':frame})
        self.assertTrue(result['historical'])
        self.assertEqual(self.store.snapshot()['scene'],'sleep')
        self.assertEqual(len(self.store.snapshot()['events']),1)

    def test_no_interpolation_over_device_outage(self):
        s=Store(self.path.parent/'local.sqlite3')
        t=time.time()
        for at in (t,t+1200):
            f=scenario('sleep')
            f['timestamp']=datetime.fromtimestamp(at,timezone.utc).isoformat()
            with patch('storage.time.time',return_value=at):
                s.write('frames',f)
        sleep=[r for r in s.snapshot()['records'] if r['kind']=='sleep']
        self.assertEqual(sleep[0]['value'],1)

    def test_notification(self):
        s=self.store.snapshot()
        version=s['instance']+'-'+str(s['revision'])
        flag=[]
        thread=Thread(target=lambda:flag.append(self.store.watch(version)),daemon=True)
        thread.start()
        self.store.write('scene',{'name':'climb'})
        thread.join(2)
        self.assertEqual(flag,[True])


class HttpTests(unittest.TestCase):
    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory=Path(temp.name)
        self.app=make_server(self.directory,0)
        Thread(target=self.app.serve_forever,daemon=True).start()
        self.addCleanup(self.app.server_close)
        self.addCleanup(self.app.shutdown)
        self.root='http://127.0.0.1:%d/' % self.app.server_port

    def test_outbox_retry_after_connection_error(self):
        adapter=Relay(self.directory,'demo',self.app.server_port)
        adapter.enqueue(MC)
        with patch.object(http,'open',side_effect=URLError('offline')):
            self.assertFalse(adapter.flush())
        adapter.db.close()
        adapter=Relay(self.directory,'demo',self.app.server_port)
        self.addCleanup(adapter.db.close)
        self.assertTrue(adapter.flush())
        self.assertTrue(adapter.flush())
        with http.open(self.root+'api/demo/state',timeout=2) as r:
            state=json.load(r)
            self.assertEqual(len(state['events']),1)
        with http.open(self.root+'api/local/state',timeout=2) as r:
            local=json.load(r)
            self.assertFalse(local['events'] or local['records'])

    def test_loopback_origin_and_file_isolation(self):
        for item in ['data/demo.sqlite3','../storage.py','samples/MC-001.json']:
            with self.assertRaises(HTTPError) as err:
                http.open(self.root+item,timeout=2)
            self.assertEqual(err.exception.code,404)
        with self.assertRaises(HTTPError) as err:
            http.open(Request(self.root+'api/demo/state',headers={'Origin':'https://example.org'}),timeout=2)
        self.assertEqual(err.exception.code,403)


if __name__=='__main__':
    unittest.main()
