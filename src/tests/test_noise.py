import unittest
import numpy as np
from pte.noise import ALGORITHMS,field,render
from pte.document import Document
class NoiseTests(unittest.TestCase):
    def test_algorithms(self):
        for a in ALGORITHMS:
            f=field(37,19,a); self.assertEqual(f.shape,(19,37)); self.assertTrue(np.isfinite(f).all()); self.assertTrue(((f>=0)&(f<=1)).all()); np.testing.assert_array_equal(f,field(37,19,a))
    def test_seed(self): self.assertFalse(np.array_equal(field(32,32,seed=1),field(32,32,seed=2)))
    def test_alpha(self):
        im=render(32,32,low=(0,0,0,20),high=(255,255,255,100)); a=np.asarray(im)[...,3]; self.assertTrue(((a>=20)&(a<=100)).all())
    def test_levels(self): self.assertLessEqual(len(set(render(32,32,levels=4).getdata())),4)
    def test_rgba_drawing(self):
        d=Document(8,8); d.begin(); d.dab(0,0,(12,34,56,90),3); d.end(); self.assertEqual(d.image.getpixel((7,7)),(12,34,56,90)); d.undo(); self.assertEqual(d.image.getpixel((7,7))[3],0)
