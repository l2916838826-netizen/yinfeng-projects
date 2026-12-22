import unittest
import tempfile
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch
import engine as eng
import daily
import power
import catalog


class Cases(unittest.TestCase):
    def setUp(self):
        self.folder=tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.today=date.today()
        self.db=eng.Store(Path(self.folder.name)/'test.db')
        self.addCleanup(lambda:self.db.db.close())
        self.p=dict(eng.default_profile(),one_rm=dict(back=140,bench=95,dead=180),
                    goal=catalog.POWER,days=[(self.today.weekday()+i)%7 for i in (0,2,4)])
        self.db.plan=eng.make_plan(self.p)
        self.first=self.db.plan['lessons'][0]
        self.check=dict(mental=4,focus=3,sore=2,stress=4,need=8,sleep=7,unwell=False)
        self.days={self.today.isoformat():{'check':self.check}}

    def test_power(self):
        self.assertEqual(len(self.db.plan['lessons']),12)
        self.assertEqual(self.first['items'][0]['kg'],102.5)
        self.assertEqual([l['items'][0]['pct'] for l in self.db.plan['lessons'][::3]],[72.5,77.5,85,60])
        for n in range(2,6):
            plan=eng.make_plan(dict(self.p,days=list(range(n))))
            self.assertEqual(len(plan['lessons']),4*n)
            self.assertEqual(set(catalog.LIFTS),{t['id'] for l in plan['lessons'] if l['week']==1 for t in l['items']})
        with self.assertRaises(ValueError):
            eng.make_plan(dict(self.p,days=[3]))

    def test_maxima_inputs(self):
        self.assertNotIn('level',eng.default_profile())
        self.assertEqual(power.parse_maxima(dict(bench='92.5'),False),{'bench':92.5})
        for v in ('',0,None,-10,'abc','inf','nan',1001):
            with self.assertRaises(ValueError):
                eng.make_plan(dict(self.p,one_rm=dict(back=v,bench=95,dead=180)))
        self.assertEqual(self.first['items'][0]['basis'],'1RM')
        self.assertGreater(power.work('back',4,130,7,self.p),
                           power.work('back',4,130,7,dict(self.p,one_rm=dict(back=185))))

    def test_update_maxima(self):
        self.first['done']='finished'
        self.db.plan['lessons'][1]['items'][0].update(kg=80,manual_kg=True)
        updated=power.revise_maxima(self.db.plan,dict(back=160,bench=100,dead=200))
        self.assertEqual(updated['lessons'][0],self.first)
        self.assertEqual(updated['lessons'][1]['items'][0]['kg'],80)
        self.assertEqual(updated['lessons'][1]['items'][0]['pct'],80)
        self.assertEqual(updated['lessons'][2]['items'][0]['kg'],145)
        self.assertEqual(self.db.plan['profile']['one_rm']['dead'],180)
        self.assertEqual(self.db.plan['lessons'][2]['items'][0]['kg'],130)

    def test_legacy_profile(self):
        plan=self.db.plan
        p=plan['profile']
        p.update(level=1,tm=p.pop('one_rm'))
        for l in plan['lessons']:
            for item in l['items']:
                item.pop('basis')
        self.db.start('原课表',self.first['items'],self.first)
        eng.log_set(self.db.active,5,100,7)
        record=self.db.finish()
        old_load=power.actual(record)
        self.assertEqual(power.basis(p)['back'],140)
        self.assertTrue(power.modify(plan,'reduce',self.today))
        self.db.plan=power.revise_maxima(plan,dict(back=180,bench=110,dead=220))
        self.db.save()
        self.assertEqual(power.actual(self.db.records()[0]),old_load)
        self.assertNotIn('tm',self.db.profile)
        self.assertNotIn('level',self.db.profile)
        self.assertEqual(self.db.plan['lessons'][0],self.first)
        self.assertEqual(self.db.plan['lessons'][1]['items'][0]['basis'],'1RM')
        self.assertEqual(self.db.plan['lessons'][1]['items'][0]['kg'],80)

    def test_splits(self):
        for split in catalog.SPLITS:
            p=dict(eng.default_profile(),split=split,avoid=['弯举'])
            for l in eng.make_plan(p)['lessons']:
                self.assertTrue(l['items'])
                self.assertFalse(any(catalog.MOVES[t['id']].group=='肱二头肌' for t in l['items']))

    def test_swaps(self):
        p=eng.default_profile()
        s=eng.new_session('三项连练',eng.quick_items(p),p)
        for _ in range(2):
            eng.log_set(s,10,23)
        eng.change(s,'floor')
        for _ in range(2):
            eng.log_set(s,11,7)
        self.assertIn(catalog.MOVES['ccurl'],catalog.candidates(s))
        s['missing']=['直杆握把']
        self.assertNotIn(catalog.MOVES['ccurl'],catalog.candidates(s))
        eng.change(s,'ez')
        for i in range(3):
            self.assertEqual(eng.log_set(s,9,20),i==2)
        self.assertEqual(eng.stats(s),dict(total=7,done=7,alt=5,original=2,complete=3,missed=0))
        self.assertIn('E40',s['busy'])

    def test_partial_swap_and_persistence(self):
        self.db.start('测试',[eng.task('curl',3)])
        eng.log_set(self.db.active,12,10)
        eng.change(self.db.active,'ez')
        self.db.save()
        self.db.db.close()
        self.db=eng.Store(Path(self.folder.name)/'test.db')
        eng.log_set(self.db.active,11,15)
        rec=self.db.finish('提前结束')
        self.assertEqual([e['id'] for e in rec['items'][0]['logs']],['curl','ez'])
        self.assertEqual(eng.stats(rec)['missed'],1)
        self.assertEqual(self.db.records()[0],rec)

    def test_feedback(self):
        self.db.plan=eng.make_plan(dict(eng.default_profile(),days=self.p['days']))
        self.db.start('腿举',[eng.task('leg',1)])
        eng.log_set(self.db.active,10,30)
        rec=self.db.finish()
        advice=eng.advice(rec,self.db.plan,'偏难')
        item=next(t for t in self.db.plan['lessons'][0]['items'] if t['id']=='leg')
        self.assertEqual(item['sets'],2)
        self.db.confirm(rec,advice,True)
        self.assertEqual(item['sets'],1)
        with self.assertRaises(ValueError):
            self.db.confirm(rec,advice,True)

    def test_training_recovery(self):
        f=power.forecast(self.today,self.days,[],self.db.plan)
        self.assertGreater(f['points'][0]['plan'],f['points'][0]['rest'])
        less=power.modify(self.db.plan,'reduce',self.today)
        later=power.modify(self.db.plan,'delay',self.today)
        g=power.forecast(self.today,self.days,[],less)
        self.assertLess(g['points'][0]['plan'],f['points'][0]['plan'])
        self.assertEqual(later['lessons'][0]['date'],(self.today+timedelta(days=1)).isoformat())
        self.assertEqual(self.first['items'][0]['sets'],4)
        self.assertEqual(self.first['date'],self.today.isoformat())
        self.check['unwell']=True
        self.assertFalse(power.forecast(self.today,self.days,[],None)['points'])
        self.assertFalse(power.forecast(self.today,{},[],None)['points'])

    def test_validation(self):
        self.db.start('测试',self.first['items'],self.first)
        for data in [(5,None,7),(5,70,None),(5,60,12),(0,40,6),(6,-2,5),(5,80,float('nan'))]:
            with self.assertRaises(ValueError):
                eng.log_set(self.db.active,*data)
        self.assertEqual(eng.stats(self.db.active)['done'],0)
        eng.log_set(self.db.active,5,100,9)
        f=power.forecast(self.today,self.days,[],self.db.plan,self.db.active)
        self.assertEqual(f['hard']['back'],1)
        self.assertGreater(f['loads']['back'],0)
        self.assertEqual(f['points'][0]['plan'],f['points'][0]['rest'])

    def export(self):
        return daily.create_sheet(self.db,self.folder.name)

    def fill(self,file,inputs):
        data=daily.read_sheet(file)
        data.update(inputs)
        with patch.object(daily,'read_sheet',return_value=data):
            return daily.preview_import(self.db,file)

    def test_excel_plan(self):
        file=self.export()
        self.assertNotEqual(file,self.export())
        data=daily.read_sheet(file)
        self.assertEqual(data['B15'],'杠铃深蹲')
        self.assertEqual(data['D15'],102.5)
        result=self.fill(file,dict(B8=7,C8=8,D8=3,E8=2,F8=1,G8=1,H8='否',G15=100,H15=5,I15=7))
        self.assertTrue(result['partial'])
        daily.commit(self.db,result)
        self.assertEqual(eng.stats(self.db.active)['done'],1)
        with self.assertRaises(ValueError):
            daily.commit(self.db,result)
        other=self.export()
        data=daily.read_sheet(other)
        self.assertEqual(data['G15'],100)
        self.assertEqual(data['J15'],'已记录')
        rest={f'{c}{n}':v for n in range(16,22) for c,v in zip('GHI',(80,5,7))}
        daily.commit(self.db,self.fill(other,rest))
        self.assertIsNone(self.db.active)
        self.assertEqual(eng.stats(self.db.records()[0])['done'],7)
        self.assertTrue(self.first['done'])

    def test_excel_free(self):
        self.db.plan=None
        file=self.export()
        with self.assertRaises(ValueError):
            daily.preview_import(self.db,file)
        for bad in [dict(B8=2),dict(B15='杠铃深蹲',G15=100,H15=4,I15=11),dict(G15=40,H15=5,I15=8)]:
            with self.assertRaises(ValueError):
                self.fill(file,bad)
        result=self.fill(file,dict(B15='传统硬拉',G15=110,H15=4,I15=8))
        daily.commit(self.db,result)
        self.assertEqual(self.db.records()[0]['items'][0]['id'],'dead')
        with self.assertRaises(ValueError):
            self.fill(file,dict(B15='传统硬拉',G15=110,H15=4,I15=8))


if __name__=='__main__':
    unittest.main()

