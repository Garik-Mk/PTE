import unittest,math
from pte.scene import Scene,Material,FACES
from pte.document import Document
class SceneTests(unittest.TestCase):
    def test_grid_and_culling(self):
        m=Material(Document(16,16)); s=Scene(m); s.face='east'; self.assertEqual(s.place(m),(1,0,0)); self.assertEqual(len(s.blocks),2)
        surfaces=s.surfaces(.6,.5); self.assertEqual(len(surfaces),5)
        self.assertNotIn(((0,0,0),'east'),[(p,f) for _,p,f,_,_ in surfaces]); self.assertRaises(ValueError,s.place,m)
    def test_faces(self):
        a,b=Material(Document()),Material(Document()); s=Scene(a); s.face='up'; s.assign(b); self.assertIs(s.material(),b); self.assertIs(s.blocks[(0,0,0)]['south'],a)
        s.assign(b,True); self.assertTrue(all(x is b for x in s.blocks[(0,0,0)].values()))
    def test_depth_order(self):
        m=Material(Document()); s=Scene(m); s.place(m); ss=s.surfaces(.7,.4); self.assertEqual([x[0] for x in ss],sorted(x[0] for x in ss)); self.assertTrue(all(len(x[4])==4 for x in ss))
    def test_delete(self):
        s=Scene(Material(Document())); p=s.place(s.material()); s.selected=p; s.remove(); self.assertEqual(s.selected,(0,0,0)); self.assertRaises(ValueError,s.remove)

    def test_roundtrip(self):
        import tempfile
        from pathlib import Path
        a=Material(Document(4,4),'base'); a.document.dab(1,1,(12,34,56,255)); s=Scene(a); s.place(a); s.face='up'; s.assign(Material(Document(8,8),'top',readonly=True))
        with tempfile.TemporaryDirectory() as t:
            path=Path(t)/'scene.ptscene'; s.save(path); r=Scene.load(path)
            self.assertEqual(len(r.blocks),2); self.assertTrue(r.material().readonly); self.assertIs(r.blocks[(0,0,0)]['south'],r.blocks[(0,0,1)]['north']); self.assertEqual(r.blocks[(0,0,0)]['south'].document.image.getpixel((1,1)),(12,34,56,255))
