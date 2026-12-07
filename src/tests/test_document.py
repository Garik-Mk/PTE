import unittest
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
if __name__=='__main__': unittest.main()
