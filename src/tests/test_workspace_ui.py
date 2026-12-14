"""Optional GUI smoke tests. Run with installed PySide6; no visible display needed."""
import os
import tempfile
import unittest
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
try:
    from PySide6.QtCore import QSettings
    from PySide6.QtWidgets import QApplication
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
