import tempfile
import unittest
from pathlib import Path
from pte.document import Document

class Tests(unittest.TestCase):
    def test_wrap(self):
        d=Document(8,8); c=(255,0,0,255); d.dab(0,0,c,3)
        self.assertEqual(d.image.getpixel((7,7)),c)
    def test_no_wrap(self):
        d=Document(8,8); d.dab(0,0,(255,0,0,255),3,False)
        self.assertEqual(d.image.getpixel((7,7)),(0,0,0,0))
    def test_history(self):
        d=Document(); d.begin(); d.dab(0,0,(255,0,0,255)); d.end(); d.undo(); self.assertEqual(d.image.getpixel((0,0))[3],0); d.redo(); self.assertEqual(d.image.getpixel((0,0))[3],255)
    def test_line(self):
        d=Document(8,8); d.line(6,0,9,0,(255,0,0,255)); self.assertEqual([d.image.getpixel((i,0))[3] for i in (6,7,0,1)],[255]*4)
    def test_fill_wrap(self):
        c=(255,0,0,255); d=Document(5,3)
        d.image.paste(c,(1,0,4,3)); d.fill(0,0,(0,255,0,255))
        self.assertEqual(d.image.getpixel((4,2)),(0,255,0,255))
    def test_fill_no_wrap(self):
        c=(255,0,0,255); d=Document(5,3)
        d.image.paste(c,(1,0,4,3)); d.fill(0,0,(0,255,0,255),False)
        self.assertEqual(d.image.getpixel((4,2)),(0,0,0,0))
    def test_footprint(self):
        d=Document(8,8); c=(255,0,0,255); d.dab(0,0,c,4)
        self.assertEqual(d.footprint(0,0,4),{(x,y) for y in range(8) for x in range(8) if d.image.getpixel((x,y))==c})
    def test_shapes(self):
        d=Document(8,8); c=(255,0,0,255); d.begin(); d.shape('Rectangle',(6,1),(9,4),c); d.end()
        self.assertEqual(d.image.getpixel((0,1)),c); self.assertEqual(d.image.getpixel((7,2)),(0,0,0,0)); d.undo(); self.assertEqual(d.image.getpixel((0,1)),(0,0,0,0))
    def test_ellipse(self):
        d=Document(8,8); c=(255,0,0,255); d.shape('Ellipse',(1,1),(5,5),c)
        self.assertEqual(d.image.getpixel((3,1)),c); self.assertEqual(d.image.getpixel((3,3)),(0,0,0,0))
    def test_layers_and_composite(self):
        d=Document(4,4)
        d.begin(); d.add_solid_layer((255,0,0,255), 'Red'); d.end()
        d.begin(); d.add_layer('Top'); d.dab(0,0,(0,255,0,255)); d.end()
        self.assertEqual(d.composite().getpixel((0,0)), (0,255,0,255))
        self.assertEqual(d.composite().getpixel((1,1)), (255,0,0,255))
    def test_duplicate_move_remove(self):
        d=Document(4,4)
        d.begin(); d.add_layer('A'); d.end(); self.assertEqual(len(d.layers),2)
        d.begin(); d.duplicate_active(); d.end(); self.assertEqual(len(d.layers),3)
        current = d.active
        d.begin(); d.move_active(-1); d.end(); self.assertEqual(d.active, current-1)
        d.begin(); d.remove_active(); d.end(); self.assertEqual(len(d.layers),2)
    def test_blend_modes(self):
        d=Document(1,1)
        d.layers[0].image.putpixel((0,0),(128,128,128,255))
        d.begin(); d.add_solid_layer((128,128,128,255), 'Top'); d.layer.blend_mode='Multiply'; d.end()
        px = d.composite().getpixel((0,0))
        self.assertTrue(60 <= px[0] <= 70)
    def test_lock_prevents_edit(self):
        d=Document(4,4); d.layer.locked=True
        with self.assertRaises(ValueError):
            d.dab(0,0,(1,2,3,4))
    def test_project_roundtrip(self):
        d=Document(8,8)
        d.begin(); d.add_solid_layer((1,2,3,255), 'Base'); d.end()
        d.begin(); d.add_noise_layer({'algorithm':'White','seed':1,'scale':2,'octaves':1,'persistence':0.5,'contrast':1.0,'low':(0,0,0,0),'high':(255,255,255,255),'levels':0}, 'Noise'); d.end()
        with tempfile.TemporaryDirectory() as tmp:
            path = d.save_project(Path(tmp)/'test.pte')
            d2 = Document.load_project(path)
            self.assertEqual((d2.width, d2.height, len(d2.layers), d2.layers[2].kind), (8,8,3,'noise'))
            self.assertEqual(d2.composite().size, (8,8))

if __name__=='__main__': unittest.main()
