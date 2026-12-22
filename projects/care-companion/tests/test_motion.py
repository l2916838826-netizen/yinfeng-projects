"""Event routing and validation for the local pose tracker."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from motion import motion_event
from storage import Store


def packet(kind,source='camera'):
    features={
        'climb':dict(line=.49,lift=.7,rise=.27),
        'fall':dict(tilt=84,drop=1.1,hip_drop=.43,transition_ms=620),
        'zone':dict(part='hip',zone=dict(left=.2,right=.7,top=.2,bottom=.7)),
        'mouth':dict(distance=.12),
        'lost':dict(reason='multiple')
    }
    return dict(source=source,kind=kind,duration_ms=3100,frames=16,visibility=.82,
                position_ms=4300,metrics=features[kind])


class MotionTests(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'local.sqlite3'
        self.store=Store(self.path)

    def test_real_events_persist_separately_from_sensor_state(self):
        for key in ['climb','fall','zone','mouth','lost']:
            self.store.write('motion',packet(key))
        state=Store(self.path).snapshot()
        self.assertEqual(state['activity'],'unknown')
        self.assertEqual(state['scene'],'idle')
        self.assertEqual([e['level'] for e in state['events']],['observe','medium','high','high','high'])
        self.assertEqual(len(set(e['scene'] for e in state['events'])),5)

    def test_bad_quality_short_duration_and_invalid_areas(self):
        for data in [
            {**packet('fall'),'duration_ms':399},{**packet('fall'),'visibility':.49},
            {**packet('climb'),'metrics':dict(line=.5,lift=.45,rise=0)},
            {**packet('zone'),'metrics':dict(part='wrist',zone=dict(left=.8,right=.6,top=0,bottom=.4))},
            {**packet('mouth'),'metrics':dict(distance=.9)},
            {**packet('lost'),'frames':1},
            packet('zone','sample')
        ]:
            with self.assertRaises(ValueError):
                self.store.write('motion',data)
        self.assertFalse(self.store.snapshot()['events'])

    def test_no_uploaded_fields_saved(self):
        p=packet('zone')
        p['image']='unexpected'
        p['metrics']['landmarks']=['unwanted']
        f,r=motion_event(p,False)
        self.assertNotIn('image',f)
        self.assertNotIn('landmarks',f['metrics'])
        self.assertNotIn('confidence',r)
        self.assertNotIn('risk_score',r)

    def test_idempotent_delivery_and_camera_dedup(self):
        data=dict(packet('fall'),request_id='retry')
        self.store.write('motion',data)
        self.store.write('motion',data)
        self.store.write('motion',packet('fall'))
        events=self.store.snapshot()['events']
        self.assertEqual(len(events),1)
        self.assertEqual(events[0]['hits'],2)

    def test_playback_does_not_resolve_live_alert(self):
        self.store.write('motion',packet('fall'))
        self.store.write('motion',packet('fall','file'))
        self.store.write('motion',packet('fall','file'))
        with self.assertRaises(ValueError):
            self.store.write('review',dict(id=1,outcome='reviewed'))
        with self.assertRaises(ValueError):
            self.store.write('ack',dict(id=2))
        self.store.write('review',dict(id=2,outcome='reviewed'))
        events=self.store.snapshot()['events']
        self.assertEqual(len(events),3)
        self.assertTrue(events[1]['closed'])
        self.assertIsNone(events[2]['closed'])

    def test_sample_requires_demo_mode(self):
        store=Store(Path(self.tmp.name)/'demo.sqlite3',True)
        store.write('motion',packet('climb','sample'))
        event=store.snapshot()['events'][0]
        self.assertEqual(event['result']['status'],'review')
        self.assertEqual(event['result']['source'],'sample')
        self.assertEqual(event['frame']['position_ms'],4300)
