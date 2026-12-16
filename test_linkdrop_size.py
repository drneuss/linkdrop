import unittest
from linkdrop_size import cm_pixels, resize_margin, enough_visible

class SizeTests(unittest.TestCase):
    def test_dpi(self):
        self.assertEqual(cm_pixels(96),38)
        self.assertEqual(cm_pixels(120),48)
        self.assertEqual(cm_pixels(144),57)
    def test_bad_dpi(self):
        for dpi in (0,-1,float('nan'),float('inf')):
            self.assertEqual(cm_pixels(dpi),38)
    def test_resize_centre(self):
        self.assertEqual(resize_margin(38,38),6)
        self.assertEqual(resize_margin(170,112),8)
        self.assertLess(resize_margin(20,20)*2,20)
    def test_restore_micro(self):
        self.assertTrue(enough_visible(38,38,38,38))
        self.assertTrue(enough_visible(38,38,19,19))
        self.assertFalse(enough_visible(38,38,1,38))
        self.assertTrue(enough_visible(170,112,60,40))

if __name__=='__main__': unittest.main()
