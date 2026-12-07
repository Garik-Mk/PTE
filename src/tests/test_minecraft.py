import tempfile, unittest
from pathlib import Path
from pte.minecraft import ModProject
from pte.document import Document

NAMES='martian_regolith martian_dust martian_stone martian_deepstone martian_basalt oxidized_ironstone martian_sand solidified_lava'.split()
class MinecraftTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.root=Path(self.tmp.name)
        self.write('src/main/java/com/wahacraft/Wahacraft.java','class Wahacraft { static final String MODID = "wahacraft"; }')
        self.write('src/main/java/com/wahacraft/registry/ModBlocks.java','package com.wahacraft.registry;\n'+'\n'.join(f'public static final DeferredBlock<Block> {n.upper()} = BLOCKS.registerSimpleBlock("{n}", BlockBehaviour.Properties.of());' for n in NAMES))
        self.write('src/main/java/com/wahacraft/registry/ModItems.java','package com.wahacraft.registry;\n'+'\n'.join(f'public static final DeferredItem<BlockItem> {n.upper()} = ITEMS.registerSimpleBlockItem("{n}", ModBlocks.{n.upper()});' for n in NAMES))
        self.write('src/main/java/com/wahacraft/datagen/ModBlockStateProvider.java','class ModBlockStateProvider extends BlockStateProvider { protected void registerStatesAndModels() {\n'+'\n'.join(f'cubeBlock(ModBlocks.{n.upper()});' for n in NAMES)+'\n} private void cubeBlock(DeferredBlock<? extends Block> block) { String name = block.getId().getPath(); simpleBlockWithItem(block.get(), models().cubeAll(name, modLoc("block/" + name))); }}')
    def tearDown(self): self.tmp.cleanup()
    def write(self,path,data):
        p=self.root/path; p.parent.mkdir(parents=True,exist_ok=True); p.write_text(data,encoding='utf-8'); return p
    def test_wahacraft(self):
        for root in (self.root,self.root/'src',self.root/'src/main/java'):
            entries=ModProject(root).scan(); self.assertEqual({e.name for e in entries},{'block/'+n for n in NAMES}); self.assertTrue(all(not e.inferred and not e.exists for e in entries))
    def test_ignore_resources(self):
        self.write('src/generated/resources/assets/wahacraft/models/block/ghost.json','{"textures":{"all":"wahacraft:block/ghost"}}')
        p=self.root/'src/main/resources/assets/wahacraft/textures/block/ghost.png'; p.parent.mkdir(parents=True); Document().export(p)
        self.assertEqual(len(ModProject(self.root).scan()),8)
    def test_save(self):
        project=ModProject(self.root); entry=project.scan()[0]; project.save(entry,Document(16,16)); self.assertTrue(entry.path.is_file()); self.assertEqual(sum(e.exists for e in project.scan()),1)
    def test_generated(self):
        p=self.root/'src/generated/resources/assets/wahacraft/textures/block/martian_basalt.png'; p.parent.mkdir(parents=True); Document().export(p)
        self.assertEqual(next(e.path for e in ModProject(self.root).scan() if e.exists),p)
    def test_item(self):
        self.write('src/main/java/Other.java','static final DeferredItem<Item> TOOL = ITEMS.registerSimpleItem("tool", props);')
        self.assertIn('item/tool',{e.name for e in ModProject(self.root).scan()})
    def test_invalid_path(self):
        p=ModProject(self.root); p.add('wahacraft','../escape','test'); self.assertFalse(p.entries)
