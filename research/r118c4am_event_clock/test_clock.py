import unittest,numpy as np
from event_clock import cum,anchor,exposure
class ClockTest(unittest.TestCase):
 def test_affine(self):
  t=np.array([0.,.2,.9,2.]);r=1+3*t;self.assertTrue(np.allclose(cum(t,r),t+1.5*t*t,rtol=1e-15,atol=1e-15))
 def test_anchor(self):
  v={'a':np.array([.1,.2,.3]),'time_s':np.array([0.,1.,2.]),'Gamma_HI_per_s':np.array([2.,3.,4.]),'x_HII':np.array([.1,.2,.3])}
  q=exposure(v,.15);self.assertEqual(q['a'][0],.15);self.assertAlmostEqual(q['tau'][-1],4.875);self.assertTrue(np.all(np.diff(q['tau'])>0))
if __name__=='__main__':unittest.main()
