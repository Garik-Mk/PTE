"""Optional GUI smoke tests. Run with installed PySide6; no visible display needed."""
import os
import tempfile
import unittest
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
try:
    from PySide6.QtCore import QSettings
    from PySide6.QtWidgets import QApplication, QMessageBox
    from pte.ui import MainWindow
    from pte.widgets import apply_theme
    HAS_QT=True
except ImportError:
    HAS_QT=False

@unittest.skipUnless(HAS_QT,'PySide6 is not installed')
class WorkspaceUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory()
        QSettings.setDefaultFormat(QSettings.Format.IniFormat)
        QSettings.setPath(QSettings.Format.IniFormat,QSettings.Scope.UserScope,cls.temp.name)
        cls.app=QApplication.instance() or QApplication([])
        cls.app.setStyle('Fusion'); apply_theme(cls.app)
    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()
    def setUp(self):
        self.w=MainWindow(); self.w.show(); self.app.processEvents()
    def tearDown(self):
        self.w.close(); self.w.deleteLater(); self.app.processEvents()
    def test_modes_and_tools(self):
        w=self.w
        w.set_workspace_mode('3D'); self.assertTrue(w.scene_panel.isVisible()); self.assertFalse(w.editor.isVisible())
        w.set_workspace_mode('2D'); self.assertTrue(w.editor.isVisible()); self.assertFalse(w.scene_panel.isVisible())
        w.set_workspace_mode('Split'); self.assertTrue(w.editor.isVisible()); self.assertTrue(w.scene_panel.isVisible())
        w.tool_buttons.button(1).click(); self.assertEqual(w.tool.currentText(),'Eraser')
    def test_scene_and_layer_actions(self):
        w=self.w; w.scene_panel.add_blank(); self.assertEqual(len(w.scene_panel.scene.blocks),2)
        w.scene_panel.new_face(); self.assertIs(w.doc,w.scene_panel.scene.material().document)
        w.layers_dock.add_raster(); self.assertEqual(len(w.doc.layers),2)
        w.undo(); self.assertEqual(len(w.doc.layers),1)

    def test_import_cube_model(self):
        import json
        from pathlib import Path
        from unittest.mock import patch
        from PIL import Image
        from pte.minecraft import ModProject
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            java=root/'src/main/java/Example.java'; java.parent.mkdir(parents=True)
            java.write_text('class Example { static final String MODID = "test"; static final DeferredBlock<Block> TERMINAL = BLOCKS.registerBlock("terminal", factory); }')
            assets=root/'src/generated/resources/assets/test'
            model=assets/'models/block/terminal.json'; model.parent.mkdir(parents=True)
            model.write_text(json.dumps({'parent':'minecraft:block/orientable','textures':{key:'test:block/'+key for key in ('front','side','top')}}))
            for name,color in [('front',(255,0,0,255)),('side',(0,255,0,255)),('top',(0,0,255,255))]:
                target=root/f'src/main/resources/assets/test/textures/block/{name}.png'
                target.parent.mkdir(parents=True,exist_ok=True)
                Image.new('RGBA',(16,16),color).save(target)
            browser=self.w.mod_browser; browser.project=ModProject(root); browser.scan()
            browser.mode.setCurrentText('Block models'); self.assertEqual(browser.list.count(),1)
            browser.list.setCurrentRow(0)
            with patch.object(self.w,'confirm_replace',return_value=True):
                browser.open_selected()
            panel=self.w.scene_panel
            faces=panel.scene.blocks[(0,0,0)]
            self.assertEqual(self.w.doc.image.getpixel((0,0)),(255,0,0,255))
            self.assertIs(faces['east'],faces['west'])
            panel.choose_face('east'); self.assertEqual(browser.target.name,'block/side')
            self.w.doc.dab(1,1,(11,22,33,255))
            self.assertEqual(faces['west'].document.image.getpixel((1,1)),(11,22,33,255))
            with patch.object(QMessageBox,'question',return_value=QMessageBox.StandardButton.Yes):
                browser.save()
            with Image.open(browser.target.path) as im:
                self.assertEqual(im.getpixel((1,1)),(11,22,33,255))
            browser.list.setCurrentRow(0); browser.reference(False)
            self.assertIs(panel.scene.blocks[(1,0,0)]['west'],faces['west'])
