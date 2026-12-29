import csv, unittest, math
from pathlib import Path
from types import SimpleNamespace
from tempfile import TemporaryDirectory
from research import quality,label,trial,shifts,error,calibrate,rates,sample_speeds,records
from drop_trace import Drop
from astra_trial import picks

class ResearchTests(unittest.TestCase):
    def test_order_and_width(self):
        self.assertEqual(error(26,0),1)
        for centre in range(37):
            for width in range(5,19):
                self.assertEqual({i for i in range(37) if label(centre,i,width)!='miss'},set(picks(centre,width)))
    def test_camera_loss(self):
        self.assertIsNone(sample_speeds([(1,22),(1.4,18)]))
        self.assertEqual(sample_speeds([(i,-20+.2*i) for i in range(5)]),-.2)
        self.assertEqual(quality(dict(span=.3,zero_age_s=.02),None),'Limited')
        self.assertEqual(quality(dict(span=.3,zero_age_s=.02),8),'Strong')
    def test_drop(self):
        d=Drop()
        d.anchor=0,.25,30
        for i,r in enumerate([34,31,28,24],1):
            event=d.observe(i*.05,.25+.025*i,r,0)
        self.assertEqual(event['samples'],4)
        self.assertIsNone(d.observe(.32,.42,18,0))
        d=Drop()
        d.anchor=0,.25,30
        for i,r in enumerate([34,20,31,32],1):
            self.assertIsNone(d.observe(i*.05,.8,r,0))
    def test_shift_boundaries(self):
        events=[dict(seconds=15,event='inferred',alias='Auto 1'),dict(seconds=22,event='confirmed',alias='A')]
        self.assertEqual(shifts(events)[-1],(15,'A'))
        events[-1]['event']='reverted'
        self.assertEqual(shifts(events),[(0,'Unassigned')])
    def test_rates(self):
        d=dict(at=5,wheel_rpm=-15,current_rpm=50)
        wheel=[(i*.2,-16+.2*i*.2) for i in range(10,26)]
        laps=[(3,4,55,-15),(4,5,52,-15)]
        k,b=rates((wheel,laps),d)
        self.assertAlmostEqual(k,math.log(55/52))
        self.assertAlmostEqual(b,-.2)
        self.assertEqual(rates(([],[(3,4,55,-15),(4,6,52,-15)]),d),(None,None))
    def test_lock_uses_verified_past_only(self):
        with TemporaryDirectory() as folder:
            old=[dict(quality='Strong',at=i,resultAt=i+1,width=12,view='wide_view',wheel=14,ballSlope=-1.4,wheelSlope=-.1,
                      tick=4,Math=0,Motion=5,actual=0) for i in range(20)]
            old.append(dict(old[0],resultAt=150))
            s=SimpleNamespace(folder=Path(folder),lab_packet=dict(rows=old),
                prior=dict(at=92,centre=0,picks=picks(0,12),timer=16))
            source=SimpleNamespace(session=s,board=SimpleNamespace(send=lambda **kw:None))
            data=dict(at=100,centre=5,picks=picks(5,12),kind='Wide view',countdown=4,
                      current_rpm=-42,wheel_rpm=14,span=.4,zero_age_s=.1)
            trial(source,data,.9,.25)
            self.assertEqual(s.last_research_lock['training'],20)
            self.assertEqual(s.last_research_lock['Adaptive'],0)
            self.assertIsNotNone(s.last_research_lock['Calibrated'])
            s.shift_start=90
            trial(source,dict(data,at=101),.9,.25)
            self.assertIsNone(s.last_research_lock['Adaptive'])
            self.assertIsNone(s.last_research_lock['Calibrated'])
            self.assertEqual(len(records(Path(folder)/'research-locks.csv')),2)

