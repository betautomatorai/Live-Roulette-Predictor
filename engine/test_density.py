import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from types import SimpleNamespace
from score import Board
from astra_trial import density_trial as d
from research import seven_report,snapshot,write
from speed_trial import predict

class TrialTests(unittest.TestCase):
    def test_distinct(self):
        c,p,w=d.predict((0,36,15,.9),[],12)
        self.assertAlmostEqual(sum(w),1)
        self.assertEqual(len(set(d.individual(w,12))),12)
        self.assertEqual(p[2:10],d.sector(d.ORDER.index(c),8))
        self.assertEqual(d.bounded(0,d.ORDER[-6]),d.ORDER[-2])

    def test_no_future(self):
        rows=[(1,4,'old',0,12,1),(3,5,'ok',0,12,2),(4,6,'future',0,12,3),(4,5,'other',0,8,4)]
        self.assertEqual(d.eligible(rows,2,6,12),[('ok',0)])

    def test_overlap(self):
        rows=[dict(width=12,spin=i,Math=0,actual=d.ORDER[6],individual=list(d.ORDER[:12])) for i in range(8)]
        self.assertEqual(seven_report(rows)[0]['hits'],8)
        self.assertEqual(seven_report(rows,8)[0]['failed'],2)
        self.assertEqual(seven_report(rows,8)[3]['failed'],0)
        self.assertEqual(seven_report(rows,8)[1]['windows'],0)

    def test_early_zoom(self):
        with TemporaryDirectory() as folder:
            b=Board(lambda **k:None)
            b.begin(Path(folder),1,0)
            b.lock(dict(spin=1,picks=d.sector(0,12),at=1,early=True,used=1))
            b.begin(Path(folder),2,12)
            self.assertEqual(b.forecast['spin'],2)
            self.assertEqual(b.forecast['at'],1)

    def test_live(self):
        with TemporaryDirectory() as root:
            f=Path(root)
            s=SimpleNamespace(folder=f,prior=dict(at=1,rpm=15,centre=0,end_angle=30))
            info=dict(at=1,width=12,state='locked',centre=0)
            self.assertIsNone(d.lock(s,dict(info,state='late')))
            result=d.lock(s,info)
            self.assertEqual(result['training'],0)
            sector=' '.join(map(str,result['picks']))
            write(f,'scores.csv',[dict(spin=1,locked_s=3,banner_s=15,center=0,banner=0,method='wide_view',sector=sector,verdict='exact')])
            write(f,'prior.csv',[dict(at=1,picks=sector)])
            write(f,'prior-results.csv',[dict(at=1,spin=1,centre=0,actual=0,verdict='exact')])
            write(f,'astra-comparison.csv',[dict(spin=1,astra=0)])
            row=snapshot(f)['rows'][0]
            self.assertEqual(row['Limited'],0)
            self.assertIn(0,row['individual'])
            self.assertTrue((f/'seven-report.csv').exists())

    def test_speed(self):
        rows=[dict(view='rear_arc',ball=-42,wheel=15,Motion=0,actual=0) for i in range(5)]
        data=dict(kind='Rear arc',centre=0,current_rpm=-45,wheel_rpm=15)
        v=predict(rows,data,0,12)
        self.assertEqual(v['baseline'],42)
        self.assertEqual(v['relative'],-60)
        self.assertEqual(v['Speed'],0)
        self.assertIsNone(predict(rows,dict(data,current_rpm=40,wheel_rpm=-15),0,12)['baseline'])

