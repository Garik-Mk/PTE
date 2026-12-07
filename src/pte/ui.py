import math
from PySide6.QtCore import Qt, QRectF, Signal, QSize
from PySide6.QtGui import QColor, QImage, QPainter, QPen, QAction, QKeySequence
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QSpinBox, QCheckBox, QComboBox,
    QColorDialog, QFileDialog, QDialog, QDialogButtonBox, QFormLayout, QMessageBox, QScrollArea, QSplitter,
    QGridLayout, QDockWidget, QListWidget, QListWidgetItem, QLineEdit, QInputDialog
)
from .document import Document, BLEND_MODES


def qimage(im):
    return QImage(im.tobytes(), im.width, im.height, im.width * 4, QImage.Format.Format_RGBA8888).copy()


def checker(p, r, step=10):
    p.fillRect(r, QColor('#696970'))
    for y in range(0, math.ceil(r.height()), step):
        for x in range(0, math.ceil(r.width()), step):
            if (x // step + y // step) % 2 == 0:
                p.fillRect(QRectF(r.x()+x, r.y()+y, min(step, r.width()-x), min(step, r.height()-y)), QColor('#909097'))


class Canvas(QWidget):
    changed = Signal()
    def __init__(self, window):
        super().__init__()
        self.win = window
        self.last = None
        self.start = None
        self.hover = None
        self.shape_base = None
        self.setMouseTracking(True)

    def geometry_info(self):
        d = self.win.doc
        z = self.win.zoom.value()
        return (max(0, (self.width()-d.width*z)/2), max(0, (self.height()-d.height*z)/2), z)

    def resize_canvas(self):
        d = self.win.doc
        z = self.win.zoom.value()
        self.setMinimumSize(d.width*z + 32, d.height*z + 32)
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor('#202126'))
        d = self.win.doc
        x, y, z = self.geometry_info()
        r = QRectF(x, y, d.width*z, d.height*z)
        checker(p, r)
        p.drawImage(r, qimage(d.composite()))
        if self.win.grid.isChecked() and z >= 5:
            p.setPen(QPen(QColor(0, 0, 0, 60), 1))
            for i in range(d.width+1):
                p.drawLine(int(x+i*z), int(y), int(x+i*z), int(y+d.height*z))
            for i in range(d.height+1):
                p.drawLine(int(x), int(y+i*z), int(x+d.width*z), int(y+i*z))
        p.setPen(QColor('#bcbcc2'))
        p.drawRect(r)
        if self.hover is not None:
            size = self.win.brush.value() if self.win.tool.currentText() not in ('Fill', 'Eyedropper') else 1
            if 0 <= self.hover[0] < d.width and 0 <= self.hover[1] < d.height:
                p.setPen(QPen(QColor('#ffffff'), 1))
                for a, b in d.footprint(*self.hover, size, self.win.wrap.isChecked()):
                    p.fillRect(QRectF(x+a*z, y+b*z, z, z), QColor(255, 255, 255, 55))
                    p.drawRect(QRectF(x+a*z, y+b*z, z, z))

    def leaveEvent(self, event):
        self.hover = None
        self.update()

    def pixel(self, event):
        x, y, z = self.geometry_info()
        pos = event.position()
        return math.floor((pos.x()-x)/z), math.floor((pos.y()-y)/z)

    def draw(self, a, b):
        d = self.win.doc
        b = (max(-32, min(d.width+31, b[0])), max(-32, min(d.height+31, b[1])))
        tool = self.win.tool.currentText()
        c = (0, 0, 0, 0) if tool == 'Eraser' else self.win.color.getRgb()
        try:
            if tool in ('Line', 'Rectangle', 'Ellipse'):
                d.layer.image = self.shape_base.copy()
                d.shape(tool, self.start, b, c, self.win.brush.value(), self.win.wrap.isChecked())
            else:
                d.line(*a, *b, c, self.win.brush.value(), self.win.wrap.isChecked())
            self.changed.emit()
        except ValueError as e:
            self.win.statusBar().showMessage(str(e), 4000)

    def mousePressEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton:
            return
        a = self.pixel(event)
        d = self.win.doc
        if not (0 <= a[0] < d.width and 0 <= a[1] < d.height):
            return
        tool = self.win.tool.currentText()
        if tool == 'Eyedropper':
            self.win.set_color(QColor(*d.composite().getpixel(a)))
            return
        if d.layer.locked:
            self.win.statusBar().showMessage('Active layer is locked', 4000)
            return
        d.begin()
        if tool == 'Fill':
            try:
                d.fill(*a, self.win.color.getRgb(), self.win.wrap.isChecked())
            except ValueError as e:
                self.win.statusBar().showMessage(str(e), 4000)
            d.end(); self.changed.emit(); return
        self.start = self.last = a
        self.shape_base = d.layer.image.copy()
        self.draw(a, a)

    def mouseMoveEvent(self, event):
        a = self.pixel(event)
        self.hover = a
        self.win.statusBar().showMessage(f'Pixel: {a[0]}, {a[1]} | Brush: {self.win.brush.value()} px')
        self.update()
        if self.last is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.draw(self.last, a)
            self.last = (max(-32, min(self.win.doc.width+31, a[0])), max(-32, min(self.win.doc.height+31, a[1])))

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.last is not None:
            self.draw(self.last, self.pixel(event))
            self.win.doc.end()
            self.last = self.start = None
            self.shape_base = None
            self.changed.emit()


class Preview(QWidget):
    def __init__(self, win):
        super().__init__(); self.win = win; self.setMinimumSize(180, 180)
    def paintEvent(self, event):
        p = QPainter(self); p.fillRect(self.rect(), QColor('#202126'))
        d = self.win.doc; n = int(self.win.repeat.currentText())
        scale = min(self.width()/(d.width*n), self.height()/(d.height*n))
        w, h = d.width*scale, d.height*scale; x, y = (self.width()-w*n)/2, (self.height()-h*n)/2
        checker(p, QRectF(x, y, w*n, h*n)); im = qimage(d.composite())
        for j in range(n):
            for i in range(n):
                p.drawImage(QRectF(x+i*w, y+j*h, w, h), im)


class LayersDock(QDockWidget):
    def __init__(self, win):
        super().__init__('Layers', win)
        self.win = win
        widget = QWidget(); self.setWidget(widget); layout = QVBoxLayout(widget)
        self.list = QListWidget(); layout.addWidget(self.list, 1)
        row1 = QHBoxLayout(); layout.addLayout(row1)
        for text, fn in [('+ Raster', self.add_raster), ('+ Solid', self.add_solid), ('+ Noise', self.add_noise)]:
            b = QPushButton(text); b.clicked.connect(fn); row1.addWidget(b)
        row2 = QHBoxLayout(); layout.addLayout(row2)
        for text, fn in [('Dup', self.duplicate), ('Delete', self.delete), ('Up', lambda: self.move(1)), ('Down', lambda: self.move(-1))]:
            b = QPushButton(text); b.clicked.connect(fn); row2.addWidget(b)
        row3 = QHBoxLayout(); layout.addLayout(row3)
        for text, fn in [('Merge ↓', self.merge), ('Rasterize', self.rasterize)]:
            b = QPushButton(text); b.clicked.connect(fn); row3.addWidget(b)
        self.name = QLineEdit(); layout.addWidget(QLabel('Layer name')); layout.addWidget(self.name)
        self.visible = QCheckBox('Visible'); self.locked = QCheckBox('Locked')
        visrow = QHBoxLayout(); visrow.addWidget(self.visible); visrow.addWidget(self.locked); layout.addLayout(visrow)
        self.opacity = QSpinBox(); self.opacity.setRange(0,255); self.opacity.setSuffix(' / 255')
        layout.addWidget(QLabel('Opacity')); layout.addWidget(self.opacity)
        self.blend = QComboBox(); self.blend.addItems(BLEND_MODES)
        layout.addWidget(QLabel('Blend mode')); layout.addWidget(self.blend)
        self.kind = QLabel('-'); layout.addWidget(self.kind)
        self.list.currentRowChanged.connect(self.select_row)
        self.name.editingFinished.connect(self.apply_props)
        self.visible.toggled.connect(self.apply_props)
        self.locked.toggled.connect(self.apply_props)
        self.opacity.valueChanged.connect(self.apply_props)
        self.blend.currentTextChanged.connect(self.apply_props)

    def _display_row_to_index(self, row):
        return len(self.win.doc.layers) - 1 - row

    def _index_to_display_row(self, index):
        return len(self.win.doc.layers) - 1 - index

    def refresh(self):
        self.list.blockSignals(True)
        self.list.clear()
        for idx, layer in enumerate(reversed(self.win.doc.layers)):
            parts = []
            if not layer.visible: parts.append('hidden')
            if layer.locked: parts.append('locked')
            parts.append(layer.kind)
            text = f"{layer.name}  [{', '.join(parts)}]"
            item = QListWidgetItem(text)
            item.setData(Qt.ItemDataRole.UserRole, len(self.win.doc.layers)-1-idx)
            self.list.addItem(item)
        if self.win.doc.layers:
            self.list.setCurrentRow(self._index_to_display_row(self.win.doc.active))
        self.list.blockSignals(False)
        self.refresh_props()

    def refresh_props(self):
        if not self.win.doc.layers:
            return
        layer = self.win.doc.layer
        self.name.blockSignals(True); self.name.setText(layer.name); self.name.blockSignals(False)
        self.visible.blockSignals(True); self.visible.setChecked(layer.visible); self.visible.blockSignals(False)
        self.locked.blockSignals(True); self.locked.setChecked(layer.locked); self.locked.blockSignals(False)
        self.opacity.blockSignals(True); self.opacity.setValue(layer.opacity); self.opacity.blockSignals(False)
        self.blend.blockSignals(True); self.blend.setCurrentText(layer.blend_mode); self.blend.blockSignals(False)
        self.kind.setText(f'Kind: {layer.kind}')

    def select_row(self, row):
        if row < 0:
            return
        self.win.doc.active = self._display_row_to_index(row)
        self.win.refresh()

    def apply_props(self, *args):
        if not self.win.doc.layers:
            return
        self.win.doc.layer.name = self.name.text() or self.win.doc.layer.name
        self.win.doc.set_layer_visible(self.visible.isChecked())
        self.win.doc.set_layer_locked(self.locked.isChecked())
        self.win.doc.set_layer_opacity(self.opacity.value())
        self.win.doc.set_layer_blend(self.blend.currentText())
        self.win.refresh()

    def add_raster(self):
        self.win.doc.begin(); self.win.doc.add_layer(); self.win.doc.end(); self.win.refresh()
    def add_solid(self):
        c = QColorDialog.getColor(self.win.color, self.win, 'Choose RGBA color', QColorDialog.ColorDialogOption.ShowAlphaChannel)
        if c.isValid():
            self.win.doc.begin(); self.win.doc.add_solid_layer(c.getRgb(), 'Solid color'); self.win.doc.end(); self.win.refresh()
    def add_noise(self):
        self.win.noise()
    def duplicate(self):
        self.win.doc.begin(); self.win.doc.duplicate_active(); self.win.doc.end(); self.win.refresh()
    def delete(self):
        self.win.doc.begin(); self.win.doc.remove_active(); self.win.doc.end(); self.win.refresh()
    def move(self, direction):
        self.win.doc.begin(); self.win.doc.move_active(direction); self.win.doc.end(); self.win.refresh()
    def merge(self):
        self.win.doc.begin(); self.win.doc.merge_down(); self.win.doc.end(); self.win.refresh()
    def rasterize(self):
        self.win.doc.begin(); self.win.doc.rasterize_active(); self.win.doc.end(); self.win.refresh()


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.doc = Document(); self.color = QColor('#ad6244'); self.current_project_file = None
        self.resize(1320, 760); self.setWindowTitle('Procedural Texture Editor — v0.5.1')
        root = QWidget(); self.setCentralWidget(root); layout = QHBoxLayout(root); split = QSplitter(); layout.addWidget(split)
        left = QWidget(); lv = QVBoxLayout(left); toolbar = QHBoxLayout(); lv.addLayout(toolbar)
        self.tool = QComboBox(); self.tool.addItems(['Pencil', 'Eraser', 'Fill', 'Eyedropper', 'Line', 'Rectangle', 'Ellipse']); toolbar.addWidget(self.tool)
        self.color_btn = QPushButton('Color'); self.color_btn.clicked.connect(self.pick); toolbar.addWidget(self.color_btn); self.update_color()
        self.alpha = QSpinBox(); self.alpha.setRange(0, 255); self.alpha.setValue(255); self.alpha.valueChanged.connect(self.change_alpha); toolbar.addWidget(QLabel('Alpha')); toolbar.addWidget(self.alpha)
        self.brush = QSpinBox(); self.brush.setRange(1, 32); self.brush.setSuffix(' px'); toolbar.addWidget(QLabel('Brush')); toolbar.addWidget(self.brush)
        self.zoom = QSpinBox(); self.zoom.setRange(1, 40); self.zoom.setValue(16); toolbar.addWidget(QLabel('Zoom')); toolbar.addWidget(self.zoom)
        self.grid = QCheckBox('Grid'); self.grid.setChecked(True); toolbar.addWidget(self.grid)
        self.wrap = QCheckBox('Wrap X/Y'); self.wrap.setChecked(True); toolbar.addWidget(self.wrap)
        scroll = QScrollArea(); scroll.setWidgetResizable(True); self.canvas = Canvas(self); scroll.setWidget(self.canvas); lv.addWidget(scroll); split.addWidget(left)
        right = QWidget(); rv = QVBoxLayout(right); rv.addWidget(QLabel('TILE PREVIEW')); self.repeat = QComboBox(); self.repeat.addItems(['2','3','5','9']); self.repeat.setCurrentText('3'); rv.addWidget(self.repeat); self.preview = Preview(self); rv.addWidget(self.preview, 1)
        self.info = QLabel(); rv.addWidget(self.info)
        noise = QPushButton('Generate seamless noise…'); noise.clicked.connect(self.noise); rv.addWidget(noise)
        rv.addWidget(QLabel('COLOR PALETTE'))
        self.palettes = {'Mars':['#301c20','#522b25','#763a2c','#99503a','#ba6947','#d48d60','#e5b486','#f0d5ac'], 'Stone':['#22252a','#3d4147','#555a60','#73797d','#909598','#b0b5b8','#d0d3d4','#eeeeee'], 'Classic':['#000000','#ffffff','#ff0000','#00aa00','#0000ff','#ffff00','#00ffff','#ff00ff'], 'Custom':[]}
        self.palette_select = QComboBox(); self.palette_select.addItems(self.palettes); rv.addWidget(self.palette_select)
        self.swatches = QGridLayout(); rv.addLayout(self.swatches)
        add = QPushButton('Add current color to Custom'); add.clicked.connect(self.add_color); rv.addWidget(add)
        self.palette_select.currentTextChanged.connect(self.show_palette); self.show_palette()
        split.addWidget(right); split.setSizes([820, 300])
        self.brush.valueChanged.connect(self.canvas.update); self.wrap.toggled.connect(self.canvas.update); self.tool.currentTextChanged.connect(self.canvas.update)
        self.canvas.changed.connect(self.refresh); self.zoom.valueChanged.connect(self.canvas.resize_canvas); self.grid.toggled.connect(self.canvas.update); self.repeat.currentTextChanged.connect(self.preview.update)

        file = self.menuBar().addMenu('File'); edit = self.menuBar().addMenu('Edit')
        self.action(file, 'New', 'Ctrl+N', self.new)
        self.action(file, 'Open project…', 'Ctrl+Alt+O', self.open_project)
        self.action(file, 'Save project', 'Ctrl+Alt+S', self.save_project)
        self.action(file, 'Save project as…', 'Ctrl+Alt+Shift+S', self.save_project_as)
        self.action(file, 'Import PNG', 'Ctrl+O', self.load)
        self.action(file, 'Export PNG', 'Ctrl+Shift+S', self.save)
        self.action(edit, 'Undo', 'Ctrl+Z', self.undo); self.action(edit, 'Redo', 'Ctrl+Y', self.redo); self.action(edit, 'Clear active layer', None, self.clear)

        from .mod_browser import ModBrowser
        self.mod_browser = ModBrowser(self); self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, self.mod_browser)
        self.action(file, 'Save to mod', 'Ctrl+S', self.mod_browser.save)
        self.layers_dock = LayersDock(self); self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.layers_dock)
        view = self.menuBar().addMenu('View'); view.addAction(self.mod_browser.toggleViewAction()); view.addAction(self.layers_dock.toggleViewAction())
        self.canvas.resize_canvas(); self.refresh()

    def action(self, menu, name, shortcut, fn):
        a = QAction(name, self); a.triggered.connect(fn); menu.addAction(a)
        if shortcut: a.setShortcut(QKeySequence(shortcut))

    def update_color(self):
        self.color_btn.setText(f'{self.color.name().upper()} / A={self.color.alpha()}')
        fg = 'black' if self.color.lightness() > 140 else 'white'
        self.color_btn.setStyleSheet(f'background:rgba({self.color.red()},{self.color.green()},{self.color.blue()},{self.color.alpha()}); color:{fg}; padding:5px;')

    def set_color(self, c):
        self.color = c; self.alpha.blockSignals(True); self.alpha.setValue(c.alpha()); self.alpha.blockSignals(False); self.update_color()

    def change_alpha(self, value):
        self.color.setAlpha(value); self.update_color()

    def noise(self):
        from .noise_dialog import NoiseDialog
        NoiseDialog(self).exec()

    def show_palette(self):
        while self.swatches.count():
            item = self.swatches.takeAt(0)
            if item.widget(): item.widget().deleteLater()
        for i, c in enumerate(self.palettes[self.palette_select.currentText()]):
            b = QPushButton(); b.setFixedSize(30, 28); b.setToolTip(c); q = QColor(c)
            b.setStyleSheet(f'background:rgba({q.red()},{q.green()},{q.blue()},{q.alpha()}); border:1px solid #777;')
            b.clicked.connect(lambda checked=False, c=c: self.set_color(QColor(c)))
            self.swatches.addWidget(b, i//6, i%6)

    def add_color(self):
        c = self.color.name(QColor.NameFormat.HexArgb)
        if c not in self.palettes['Custom']:
            self.palettes['Custom'].append(c)
        self.palette_select.setCurrentText('Custom'); self.show_palette()

    def pick(self):
        c = QColorDialog.getColor(self.color, self, 'Choose RGBA color', QColorDialog.ColorDialogOption.ShowAlphaChannel)
        if c.isValid(): self.set_color(c)

    def refresh(self):
        self.canvas.update(); self.preview.update(); self.canvas.resize_canvas(); self.layers_dock.refresh()
        layer = self.doc.layer
        self.info.setText(f'{self.doc.width} × {self.doc.height} px | RGBA | Layers: {len(self.doc.layers)} | Active: {layer.name} ({layer.kind})')

    def confirm_replace(self):
        return QMessageBox.question(self, 'Replace texture', 'Replace current texture/project? Export or save any work you want to keep first.') == QMessageBox.StandardButton.Yes

    def new(self):
        dialog = QDialog(self); dialog.setWindowTitle('New texture'); form = QFormLayout(dialog); w = QSpinBox(); h = QSpinBox()
        for s in (w, h): s.setRange(1, 1024); s.setValue(32)
        form.addRow('Width', w); form.addRow('Height', h)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel); form.addRow(buttons); buttons.accepted.connect(dialog.accept); buttons.rejected.connect(dialog.reject)
        if dialog.exec() and self.confirm_replace():
            self.mod_browser.detach(); self.current_project_file = None; self.doc = Document(w.value(), h.value()); self.refresh()

    def load(self):
        from PIL import Image
        path, _ = QFileDialog.getOpenFileName(self, 'Import PNG', '', 'PNG (*.png)')
        if not path or not self.confirm_replace(): return
        try:
            with Image.open(path) as im:
                d = Document(*im.size); d.layers[0].image = im.convert('RGBA')
            self.mod_browser.detach(); self.current_project_file = None; self.doc = d; self.refresh()
        except Exception as e: QMessageBox.warning(self, 'Import error', str(e))

    def open_project(self):
        path, _ = QFileDialog.getOpenFileName(self, 'Open PTE project', '', 'PTE Project (*.pte)')
        if not path or not self.confirm_replace(): return
        try:
            self.doc = Document.load_project(path); self.current_project_file = path; self.mod_browser.detach(); self.refresh()
            self.statusBar().showMessage(f'Opened project {path}', 5000)
        except Exception as e:
            QMessageBox.warning(self, 'Open project error', str(e))

    def save_project(self):
        if not self.current_project_file:
            return self.save_project_as()
        try:
            self.doc.save_project(self.current_project_file)
            self.statusBar().showMessage(f'Saved project {self.current_project_file}', 5000)
        except Exception as e:
            QMessageBox.warning(self, 'Save project error', str(e))

    def save_project_as(self):
        path, _ = QFileDialog.getSaveFileName(self, 'Save PTE project', 'texture.pte', 'PTE Project (*.pte)')
        if not path: return
        try:
            self.current_project_file = str(self.doc.save_project(path))
            self.statusBar().showMessage(f'Saved project {self.current_project_file}', 5000)
        except Exception as e:
            QMessageBox.warning(self, 'Save project error', str(e))

    def save(self):
        path, _ = QFileDialog.getSaveFileName(self, 'Export PNG', 'texture.png', 'PNG (*.png)')
        if path:
            try: self.doc.export(path if path.lower().endswith('.png') else path+'.png')
            except Exception as e: QMessageBox.warning(self, 'Export error', str(e))

    def undo(self): self.doc.undo(); self.refresh()
    def redo(self): self.doc.redo(); self.refresh()
    def clear(self):
        try:
            self.doc.begin(); self.doc.clear_active(); self.doc.end(); self.refresh()
        except Exception as e:
            QMessageBox.warning(self, 'Clear error', str(e))
