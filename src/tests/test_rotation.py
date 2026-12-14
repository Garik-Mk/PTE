import tempfile
import unittest
from pathlib import Path
from PIL import Image
from pte.document import Document
from pte.rotation import compatible_edges, rotated_tiles, linked_edge_pixels, tile_turns
from pte.scene import Scene, Material

class RotationTests(unittest.TestCase):
    def assert_joins(self, im):
        n=im.width
        for a in rotated_tiles(im):
            for b in rotated_tiles(im):
                for k in range(n):
                    self.assertEqual(a.getpixel((n-1,k)),b.getpixel((0,k)))
                    self.assertEqual(a.getpixel((k,n-1)),b.getpixel((k,0)))
    def test_all_rotation_pairs(self):
        for n in (1,2,5,16,32):
            im=Image.new('RGBA',(n,n)); im.putdata([((x*27+y*19)%256,(x*y*31)%256,120, (x+y+10)%256) for y in range(n) for x in range(n)])
            result=compatible_edges(im); self.assert_joins(result)
            for y in range(1,n-1):
                for x in range(1,n-1): self.assertEqual(im.getpixel((x,y)),result.getpixel((x,y)))
            self.assertEqual(result.tobytes(),compatible_edges(result).tobytes())
    def test_brush_and_undo(self):
        d=Document(16,16); d.begin(); d.set_rotation_safe(True); d.end()
        c=(90,60,20,200); d.begin(); d.dab(3,0,c); d.end()
        self.assertEqual(d.footprint(3,0),linked_edge_pixels(3,0,16))
        for p in d.footprint(3,0): self.assertEqual(d.image.getpixel(p),c)
        self.assert_joins(d.composite()); d.undo(); self.assertEqual(d.image.getpixel((3,0))[3],0)
        d.undo(); self.assertFalse(d.rotation_safe); d.redo(); self.assertTrue(d.rotation_safe)
    def test_noise_mask_and_export(self):
        d=Document(16,16); d.set_rotation_safe(True); d.add_noise_layer({'seed':9,'algorithm':'Cracks'}); d.layer.mask=Image.new('L',(16,16),255); d.mask_edit=True; d.dab(0,2,(0,0,0,255)); original=d.layer.image.tobytes(); self.assert_joins(d.composite()); self.assertEqual(original,d.layer.image.tobytes())
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp); d.export(p/'t.png'); self.assert_joins(Image.open(p/'t.png').convert('RGBA')); file=d.save_project(p/'t.pte'); d2=Document.load_project(file); self.assertTrue(d2.rotation_safe); self.assertEqual(d2.composite().tobytes(),d.composite().tobytes()); Scene(Material(d)).save(p/'t.ptscene'); self.assertTrue(Scene.load(p/'t.ptscene').material().document.rotation_safe)
    def test_fill_edges(self):
        d=Document(8,8); d.set_rotation_safe(True); d.image.paste((100,100,100,255),(0,0,8,8)); d.image.putpixel((2,0),(0,0,0,255)); d.fill(2,0,(200,100,50,255),False)
        for p in linked_edge_pixels(2,0,8): self.assertEqual(d.image.getpixel(p),(200,100,50,255))
    def test_rectangle_and_preview(self):
        d=Document(8,16)
        with self.assertRaises(ValueError): d.set_rotation_safe(True)
        self.assertFalse(d.rotation_safe); self.assertEqual(len(rotated_tiles(d.image)),1)
        self.assertEqual(tile_turns(5),tile_turns(5)); self.assertEqual(set(tile_turns(5)),{0,1,2,3})
