import json
import tempfile
import unittest
from pathlib import Path
from PIL import Image
from pte.minecraft import ModProject
from pte.scene import Scene, Material
from pte.document import Document

class BlockModelTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.write('src/main/java/Example.java', 'class Example { static final String MODID = "wahacraft"; static final DeferredBlock<Block> TERMINAL = BLOCKS.registerBlock("trade_terminal", factory); static final DeferredBlock<Block> STONE = BLOCKS.registerSimpleBlock("martian_regolith", props); }')
        self.project = ModProject(self.root)

    def write(self, path, data):
        p = self.root / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(data if isinstance(data, str) else json.dumps(data), encoding='utf-8')
        return p

    def asset(self, path, data, generated=True):
        base = 'src/generated/resources' if generated else 'src/main/resources'
        return self.write(f'{base}/assets/wahacraft/{path}.json', data)

    def png(self, name, color):
        path = self.root / f'src/main/resources/assets/wahacraft/textures/block/{name}.png'
        path.parent.mkdir(parents=True, exist_ok=True)
        Image.new('RGBA', (16,16), color).save(path)
        return path

    def terminal(self):
        # Same generated JSON structure as Wahacraft's trade terminal.
        self.asset('blockstates/trade_terminal', {'variants': {
            'facing=east': {'model':'wahacraft:block/trade_terminal', 'y':90},
            'facing=north': {'model':'wahacraft:block/trade_terminal'},
            'facing=south': {'model':'wahacraft:block/trade_terminal', 'y':180},
            'facing=west': {'model':'wahacraft:block/trade_terminal', 'y':270}}})
        self.asset('models/block/trade_terminal', {'parent':'minecraft:block/orientable',
            'textures': {part:'wahacraft:block/trade_terminal_'+part for part in ('side','front','top')}})

    def test_terminal_and_missing_textures(self):
        self.terminal()
        path = self.png('trade_terminal_front', (255,0,0,255))
        entries = self.project.scan()
        model = self.project.block_models['wahacraft:trade_terminal']
        self.assertEqual(model.variant, 'facing=north')
        expected = dict(north='front', south='side', east='side', west='side', up='top', down='top')
        self.assertEqual(model.faces, {f: ('wahacraft','block/trade_terminal_'+part) for f,part in expected.items()})
        self.assertNotIn('block/trade_terminal', {e.name for e in entries})
        front = self.project.entries[model.faces['north']]
        self.assertEqual(front.path, path)
        self.assertTrue(front.exists)
        side = self.project.entries[model.faces['east']]
        self.assertFalse(side.exists)
        self.project.save(side, Document(16,16))
        self.assertTrue(side.path.is_file())
        self.project.scan()
        self.assertTrue(self.project.entries[model.faces['east']].exists)

    def test_rotated_stone_variants(self):
        self.asset('blockstates/martian_regolith', {'variants':{'':[
            {'model':'wahacraft:block/martian_regolith','y':90},
            {'model':'wahacraft:block/martian_regolith'},
            {'model':'wahacraft:block/martian_regolith','y':270}]}})
        self.asset('models/block/martian_regolith', {'parent':'minecraft:block/cube_all',
            'textures':{'all':'wahacraft:block/martian_regolith'}})
        self.project.scan()
        model = self.project.block_models['wahacraft:martian_regolith']
        self.assertEqual(set(model.faces.values()), {('wahacraft','block/martian_regolith')})

    def test_inherited_alias_override_and_resource_priority(self):
        self.asset('models/block/base', {'parent':'minecraft:block/cube_bottom_top',
            'textures':{'side':'#material','top':'#material','bottom':'wahacraft:block/bottom','material':'wahacraft:block/base'}})
        self.asset('models/block/trade_terminal', {'parent':'wahacraft:block/base', 'textures':{'material':'wahacraft:block/generated'}})
        self.asset('models/block/trade_terminal', {'parent':'wahacraft:block/base', 'textures':{'material':'wahacraft:block/authored'}}, generated=False)
        self.project.scan()
        model = self.project.block_models['wahacraft:trade_terminal']
        self.assertEqual(model.faces['north'], ('wahacraft','block/authored'))
        self.assertEqual(model.faces['up'], model.faces['north'])
        self.assertEqual(model.faces['down'], ('wahacraft','block/bottom'))
        self.assertNotIn(('wahacraft','block/generated'),self.project.entries)

    def test_explicit_cube_with_six_independent_textures(self):
        faces = ('north','south','east','west','up','down')
        self.asset('models/block/trade_terminal', {
            'parent': 'minecraft:block/block',
            'elements':[{'from':[0,0,0],'to':[16,16,16],
                         'faces':{f:{'texture':'#'+f,'uv':[0,0,16,16]} for f in faces}}],
            'textures':{f:'wahacraft:block/'+f for f in faces}})
        self.project.scan()
        model = self.project.block_models['wahacraft:trade_terminal']
        self.assertEqual(len(set(model.faces.values())),6)

    def test_unsupported_models_do_not_create_incorrect_cube(self):
        invalid = [
            {'parent':'wahacraft:block/trade_terminal'},
            {'parent':'minecraft:block/cube_all','textures':{'all':'#other','other':'#all'}},
            {'parent':'minecraft:block/cube_all','textures':{'all':'minecraft:block/stone'}},
            {'elements':[{'from':[0,0,0],'to':[16,8,16]}]},
            {'parent':'wahacraft:../../bad'},
            {'parent':'minecraft:block/cube_all','textures':{'all':'wahacraft:block/../bad'}},
        ]
        for model in invalid:
            with self.subTest(model=model):
                self.asset('models/block/trade_terminal', model)
                self.project.scan()
                self.assertNotIn('wahacraft:trade_terminal',self.project.block_models)
                self.assertTrue(any('trade_terminal' in w for w in self.project.warnings))

    def test_multipart_and_rotated_only_rejected(self):
        self.terminal()
        for state in ({'multipart':[]}, {'variants':{'':{'model':'wahacraft:block/trade_terminal','y':90}}}):
            self.asset('blockstates/trade_terminal',state)
            self.project.scan()
            self.assertNotIn('wahacraft:trade_terminal',self.project.block_models)

    def test_scene_preserves_face_links_and_png_targets(self):
        self.terminal()
        self.project.scan()
        model = self.project.block_models['wahacraft:trade_terminal']
        materials = {key:Material(Document(16,16),key[1],self.project.entries[key]) for key in set(model.faces.values())}
        faces = {f:materials[key] for f,key in model.faces.items()}
        scene = Scene.from_faces(faces)
        self.assertIs(scene.material(), faces['north'])
        self.assertIs(faces['east'], faces['west'])
        self.assertIsNot(faces['north'],faces['east'])
        scene.face = 'east'
        pos = scene.place_faces(faces)
        self.assertIs(scene.blocks[pos]['south'],faces['south'])
        faces['east'].document.dab(1,1,(255,0,0,255))
        self.assertEqual(faces['west'].document.image.getpixel((1,1)),(255,0,0,255))
        save = self.root/'test.ptscene'
        scene.save(save)
        restored = Scene.load(save,self.project.entries.values())
        self.assertIs(restored.blocks[(0,0,0)]['west'], restored.blocks[pos]['south'])
        self.assertEqual(restored.blocks[pos]['east'].target.name,'block/trade_terminal_side')
