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
if __name__=='__main__': unittest.main()
