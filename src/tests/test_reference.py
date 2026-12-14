import io, tempfile, unittest
from pathlib import Path
from zipfile import ZipFile
from PIL import Image
from pte.reference import palette, vanilla_entries, load_vanilla

class ReferenceTests(unittest.TestCase):
    def test_palette(self):
        im=Image.new('RGBA',(4,1)); im.putdata([(1,2,3,255),(1,2,3,255),(4,5,6,50),(0,0,0,0)])
        self.assertEqual(palette(im),[(1,2,3,255),(4,5,6,50)])
    def test_jar(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'client.jar'; im=Image.new('RGBA',(16,16),(1,2,3,4)); b=io.BytesIO(); im.save(b,'PNG')
            with ZipFile(p,'w') as z:
                z.writestr('assets/minecraft/textures/block/stone.png',b.getvalue()); z.writestr('assets/minecraft/textures/item/stick.png',b.getvalue()); z.writestr('assets/minecraft/textures/gui/test.png',b.getvalue())
            before=p.read_bytes(); self.assertEqual(vanilla_entries(p),['block/stone','item/stick']); self.assertEqual(load_vanilla(p,'block/stone').tobytes(),im.tobytes()); self.assertEqual(before,p.read_bytes())
