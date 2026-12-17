import unittest
from datetime import datetime, timezone
from hallway_curves import hourly,predict,windows,STEP

class CurveTest(unittest.TestCase):
    def test_darkness(self):
        self.assertEqual(hourly([(25,10,False)]*12),(25,0,0))
        self.assertEqual(hourly([(25,500,True)]*6+[(25,10,False)]*6),(25,.25,.5))
    def test_missing_is_not_dark(self):
        self.assertIsNone(hourly([(20,None,True)]*12))
        self.assertIsNone(hourly([(None,350,True)]*12))
    def test_origin_and_target(self):
        t=datetime(2026,1,1,tzinfo=timezone.utc)
        table={t+STEP*i:[65,66,20,200,1] for i in range(13)}
        table[t+12*STEP]=[67,66,20,400,1]
        self.assertEqual(windows(table),[(t,(65,66),((20,.2,1),),[67,66])])
        del table[t+2*STEP]
        self.assertFalse(windows(table))
    def test_invalid_trajectory(self):
        p=[.01,.1,8,0,0,0,.01,2,0,0]
        self.assertRaises(ValueError,predict,p,65,66,[None])
        self.assertRaises(ValueError,predict,p,65,66,[(22,0,0)]*25)
        self.assertRaises(ValueError,predict,[1]+p[1:],65,66,[(22,0,0)])
    def test_no_shade_input(self):
        p=[.01,.1,8,0,0,0,.01,2,0,0]
        self.assertRaises(ValueError,predict,p,65,66,[(22,0,0,1)])
        cold=predict(p,65,66,[(22,0,0)])
        sunny=predict(p,65,66,[(22,.5,1)])
        self.assertAlmostEqual(sunny[0][0]-cold[0][0],4)

class WindowTest(unittest.TestCase):
    def weighted(self, elevation, azimuth, horizontal=400):
        from hallway_curves import window_weighted_irradiance
        return window_weighted_irradiance(horizontal, elevation, azimuth, facing=165, tilt=64.5)

    def test_orientation(self):
        self.assertAlmostEqual(self.weighted(25.5, 165), 400)
        self.assertGreater(self.weighted(25.5, 165), self.weighted(75, 165))
        self.assertGreater(self.weighted(25.5, 135), self.weighted(25.5, 225))
        self.assertEqual(self.weighted(10, 345), 0)
        self.assertEqual(self.weighted(-1, 165), 0)

    def test_sensor_failures(self):
        self.assertIsNone(self.weighted(30, 140, None))
        for invalid in (-1, 1601, float('nan'), True):
            self.assertRaises(ValueError, self.weighted, 30, 140, invalid)
        self.assertRaises(ValueError, self.weighted, 10, 370)

class FitTest(unittest.TestCase):
    def test_optin_and_deadline(self):
        from unittest.mock import patch
        from hallway_curves import fit
        with patch.dict('os.environ', {'EARTHSHIP_QUALIFICATION_FIT':'0','EARTHSHIP_REMOTE_QUALIFICATION_FIT':'0'}):
            with self.assertRaisesRegex(ValueError, 'opt-in'):
                fit([], deadline=0, guard=lambda: None)
        with patch.dict('os.environ', {'EARTHSHIP_QUALIFICATION_FIT':'1'}):
            with self.assertRaisesRegex(ValueError, 'deadline'):
                fit([], deadline=0, guard=lambda: None)
