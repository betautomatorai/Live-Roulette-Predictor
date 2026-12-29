import unittest
import cv2
import numpy as np
from selective import Gate
from view_fit import Views, project

class ViewTests(unittest.TestCase):
    def test_history(self):
        v=Views()
        h=np.float64([[120,0,330],[10,64,220],[0,0,1]])
        for i in range(1,5):
            q=h.copy()
            q[0,2]+=i
            self.assertEqual(v.learn(q,(480,640),i),(1,i))
        scaled=next(v.candidates((960,1280)))
        self.assertAlmostEqual(scaled[0,2],665)
        self.assertAlmostEqual(scaled[1,2],440)
        self.assertEqual(v.learn(scaled,(960,1280),4),(1,4))
        h[1,1]=120
        self.assertEqual(v.learn(h,(480,640),5),(2,1))

    def test_reacquisition(self):
        g=Gate()
        f=np.zeros((540,960,3),'uint8')
        h=np.float64([[157,30,475],[-20,75,270],[.05,.025,1]])
        for i in range(37):
            angle=2*np.pi*i/37
            a=np.linspace(angle-.077,angle+.077,12)
            ring=np.r_[np.c_[np.cos(a),np.sin(a)]*1.08,np.c_[np.cos(a[::-1]),np.sin(a[::-1])]*.92]
            cv2.fillPoly(f,[project(h,ring.astype('f')).astype('int32')],(0,180,0) if i==0 else (0,0,210) if i%2 else (21,21,21))
        self.assertIsNotNone(g.acquire(f))
        self.assertEqual(g.mode,'Perspective')
        g.views.learn(g.geometry,f.shape[:2],1)
        g.reset()
        g.maps=None
        self.assertIsNotNone(g.acquire(f))
        self.assertEqual(g.mode,'Reused')
        self.assertIsNone(g.acquire(np.zeros_like(f)))
        f[:,:,1]=0
        self.assertIsNone(g.acquire(f))

