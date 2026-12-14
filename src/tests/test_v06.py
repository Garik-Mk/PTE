import unittest
from pte.document import Document
from pte.noise import render
from PIL import Image

class VersionSix(unittest.TestCase):
    def test_mask_wrap_history(self):
        d=Document(8,8); d.add_solid_layer((100,50,20,255)); d.layer.mask=Image.new('L',(8,8),255); d.mask_edit=True
        d.begin(); d.dab(0,0,(0,0,0,255),3); d.end()
        self.assertEqual(d.composite().getpixel((7,7))[3],0); self.assertEqual(d.layer.kind,'solid')
        d.undo(); self.assertEqual(d.composite().getpixel((7,7))[3],255)
        d.redo(); self.assertEqual(d.composite().getpixel((7,7))[3],0)
    def test_rasterize_preserves_composite(self):
        d=Document(8,8); d.add_solid_layer((100,50,20,255)); d.layer.opacity=100; d.layer.mask=Image.new('L',(8,8),128)
        before=d.composite().tobytes(); d.rasterize_active(); self.assertEqual(before,d.composite().tobytes())
    def test_preview_transaction(self):
        d=Document(8,8); original=d.snapshot(); d.add_noise_layer({'seed':1}); d.restore(original); d.add_noise_layer({'seed':2}); d.before=original; d.end()
        self.assertEqual(len(d.layers),2); d.undo(); self.assertEqual(len(d.layers),1); d.redo(); self.assertEqual(d.layer.params['seed'],2)
    def test_new_generators(self):
        for a in ('Cracks','Grains','Minerals'):
            self.assertEqual(render(32,32,algorithm=a).tobytes(),render(32,32,algorithm=a).tobytes())
    def test_blend_transparent_base(self):
        d=Document(1,1); d.add_solid_layer((100,50,20,128)); d.layer.blend_mode='Multiply'; self.assertEqual(d.composite().getpixel((0,0)),(100,50,20,128))
