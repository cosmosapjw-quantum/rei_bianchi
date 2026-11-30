import unittest,numpy as np
from native_clock import clock,attach
class Native(unittest.TestCase):
 def test_anchor(self):
  v={'a':np.array([.1,.2,.3]),'time_s':np.array([0.,1.,2.]),'Gamma_HI_per_s':np.array([2.,3.,4.]),'x_HII':np.array([.1,.2,.3])}
  z=clock(attach(v,np.array([[0.,1.],[1.,2.],[2.,4.]])),.15)
  self.assertEqual(z['event'][0],0.);self.assertAlmostEqual(z['event'][-1],2.5)
 def test_refuse_plateau(self):
  with self.assertRaises(AssertionError):attach({'time_s':np.array([0.,1.])},np.array([[0.,1.],[1.,1.]]))
if __name__=='__main__':unittest.main()
