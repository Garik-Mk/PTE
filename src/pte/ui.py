import math
from PySide6.QtCore import Qt, QRectF, Signal, QSize
from PySide6.QtGui import QColor, QImage, QPainter, QPen, QAction, QKeySequence
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QSpinBox, QCheckBox, QComboBox,
    QColorDialog, QFileDialog, QDialog, QDialogButtonBox, QFormLayout, QMessageBox, QScrollArea, QSplitter,
    QGridLayout, QDockWidget, QListWidget, QListWidgetItem, QLineEdit, QInputDialog,
    QTabWidget, QToolButton, QButtonGroup, QMenu, QSizePolicy
)
from .document import Document, BLEND_MODES
from .rotation import rotated_tiles, tile_turns
from .widgets import menu_button, tool_icon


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
                d.image.paste(self.shape_base)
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
            self.win.set_color(QColor(*([d.image.getpixel(a)]*3+[255] if d.mask_edit and d.layer.mask is not None else d.composite().getpixel(a))))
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
        self.shape_base = d.image.copy()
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
        checker(p, QRectF(x, y, w*n, h*n)); image = d.composite()
        rotated = self.win.random_rotation.isChecked() and d.width == d.height
        images = [qimage(im) for im in (rotated_tiles(image) if rotated else (image,))]
        turns = tile_turns(n) if rotated else [0]*(n*n)
        for j in range(n):
            for i in range(n):
                p.drawImage(QRectF(x+i*w, y+j*h, w, h), images[turns[j*n+i]])


class LayersDock(QWidget):
    def __init__(self, win):
        super().__init__(win)
        self.win = win
        widget = self; layout = QVBoxLayout(self)
        self.list = QListWidget(); layout.addWidget(self.list, 1)
        self.list.setMinimumHeight(100)
        actions = QHBoxLayout(); layout.addLayout(actions)
        actions.addWidget(menu_button(widget,'+ Layer', [('Raster layer',self.add_raster),('Solid color',self.add_solid),('Procedural noise…',self.add_noise)]))
        self.layer_ops = [('Duplicate',self.duplicate),('Move up',lambda: self.move(1)),('Move down',lambda: self.move(-1)),None,('Merge down',self.merge),('Rasterize',self.rasterize),('Delete layer',self.delete)]
        actions.addWidget(menu_button(widget,'Layer actions', self.layer_ops)); actions.addStretch()
        self.list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.list.customContextMenuRequested.connect(self.layer_context)
        form=QFormLayout(); layout.addLayout(form)
        self.name=QLineEdit(); form.addRow('Name',self.name)
        self.blend=QComboBox(); self.blend.addItems(BLEND_MODES); form.addRow('Blend',self.blend)
        self.opacity=QSpinBox(); self.opacity.setRange(0,255); self.opacity.setSuffix(' / 255'); form.addRow('Opacity',self.opacity)
        self.visible=QCheckBox('Visible'); self.locked=QCheckBox('Locked')
        visrow=QHBoxLayout(); visrow.addWidget(self.visible); visrow.addWidget(self.locked); layout.addLayout(visrow)
        self.kind=QLabel('-'); self.kind.setProperty('muted',True); layout.addWidget(self.kind)
        self.edit_noise=QPushButton('Edit noise settings…'); layout.addWidget(self.edit_noise); self.edit_noise.clicked.connect(lambda: self.win.noise(True))
        self.mask_mode=QCheckBox('Paint mask'); self.mask_mode.setToolTip('Black hides; white reveals.'); layout.addWidget(self.mask_mode); self.mask_mode.toggled.connect(self.toggle_mask)
        layout.addWidget(menu_button(widget,'Mask actions',[('Add white mask',self.add_mask),('Invert mask',self.invert_mask),('Remove mask',self.remove_mask)]))

        self.list.currentRowChanged.connect(self.select_row)
        self.name.editingFinished.connect(self.apply_props)
        self.visible.toggled.connect(self.apply_props)
        self.locked.toggled.connect(self.apply_props)
        self.opacity.valueChanged.connect(self.apply_props)
        self.blend.currentTextChanged.connect(self.apply_props)

    def layer_context(self, point):
        item=self.list.itemAt(point)
        if item is None: return
        self.list.setCurrentItem(item)
        menu=QMenu(self)
        for entry in self.layer_ops:
            if entry is None: menu.addSeparator(); continue
            name,fn=entry; menu.addAction(name,fn)
        menu.exec(self.list.viewport().mapToGlobal(point))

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
        self.kind.setText(f'Kind: {layer.kind}' + (' | mask' if layer.mask is not None else ''))
        self.edit_noise.setVisible(layer.kind=='noise'); self.edit_noise.setEnabled(not layer.locked)
        self.mask_mode.blockSignals(True); self.mask_mode.setVisible(layer.mask is not None); self.mask_mode.setEnabled(layer.mask is not None and not layer.locked); self.mask_mode.setChecked(self.win.doc.mask_edit and layer.mask is not None); self.mask_mode.blockSignals(False)


    def select_row(self, row):
        if row < 0:
            return
        self.win.doc.mask_edit = False
        self.win.doc.active = self._display_row_to_index(row)
        self.win.refresh()

    def apply_props(self, *args):
        if not self.win.doc.layers:
            return
        self.win.doc.begin()
        self.win.doc.layer.name = self.name.text() or self.win.doc.layer.name
        self.win.doc.set_layer_visible(self.visible.isChecked())
        self.win.doc.set_layer_locked(self.locked.isChecked())
        self.win.doc.set_layer_opacity(self.opacity.value())
        self.win.doc.set_layer_blend(self.blend.currentText())
        self.win.doc.end()
        self.win.refresh()

    def toggle_mask(self, enabled):
        self.win.doc.mask_edit = enabled and self.win.doc.layer.mask is not None
        self.win.refresh()
    def add_mask(self):
        from PIL import Image
        d=self.win.doc
        if d.layer.locked or d.layer.mask is not None: return
        d.begin(); d.layer.mask=Image.new('L',(d.width,d.height),255); d.mask_edit=True; d.end(); self.win.refresh()
    def remove_mask(self):
        d=self.win.doc
        if d.layer.locked: return
        d.begin(); d.layer.mask=None; d.mask_edit=False; d.end(); self.win.refresh()
    def invert_mask(self):
        from PIL import ImageChops
        d=self.win.doc
        if d.layer.locked or d.layer.mask is None: return
        d.begin(); d.layer.mask=ImageChops.invert(d.layer.mask); d.end(); self.win.refresh()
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
        self.resize(1440, 850); self.setWindowTitle('Procedural Texture Editor — v0.7.3')
        root=QWidget(); self.setCentralWidget(root); layout=QVBoxLayout(root); layout.setContentsMargins(8,6,8,6)
        layout.setSpacing(6)
        top=QHBoxLayout(); layout.addLayout(top)
        self.mode_group=QButtonGroup(self); self.mode_group.setExclusive(True)
        for mode in ('Split','3D','2D'):
            b=QPushButton(mode); b.setCheckable(True); self.mode_group.addButton(b); top.addWidget(b)
            b.setChecked(mode=='Split'); b.clicked.connect(lambda checked=False,m=mode:self.set_workspace_mode(m))
        top.addStretch()
        self.info=QLabel(); self.info.setProperty('muted',True); top.addWidget(self.info)
        body=QHBoxLayout(); body.setSpacing(6); layout.addLayout(body,1)
        self.tool_rail=QWidget(); body.addWidget(self.tool_rail); rail=QVBoxLayout(self.tool_rail); rail.setContentsMargins(0,0,0,0); rail.setSpacing(5)
        self.tool=QComboBox(self); self.tool.addItems(['Pencil','Eraser','Fill','Eyedropper','Line','Rectangle','Ellipse']); self.tool.hide()
        self.tool_buttons=QButtonGroup(self); self.tool_buttons.setExclusive(True)
        for index,(name,key) in enumerate(zip(['Pencil','Eraser','Fill','Eyedropper','Line','Rectangle','Ellipse'],['B','E','G','I','L','R','O'])):
            b=QToolButton(); b.setIcon(tool_icon(name)); b.setIconSize(QSize(25,25)); b.setFixedSize(42,42); b.setCheckable(True); b.setToolTip(f'{name} ({key})'); b.setAccessibleName(name)
            self.tool_buttons.addButton(b,index); rail.addWidget(b); b.setChecked(index==0)
            b.clicked.connect(lambda checked=False,i=index:self.tool.setCurrentIndex(i))
            action=QAction(name,self); action.setShortcut(QKeySequence(key)); action.triggered.connect(lambda checked=False,i=index:self.tool.setCurrentIndex(i)); self.addAction(action)
        self.tool.currentIndexChanged.connect(lambda i:self.tool_buttons.button(i).setChecked(True))
        rail.addStretch()
        self.workspace=QSplitter(Qt.Orientation.Horizontal); body.addWidget(self.workspace,1); self.workspace.setChildrenCollapsible(False)
        self.editor=QWidget(); ev=QVBoxLayout(self.editor); ev.setContentsMargins(0,0,0,0); ev.setSpacing(6)
        self.editor_title=QLabel('2D · Texture'); ev.addWidget(self.editor_title)
        toolbar=QHBoxLayout(); ev.addLayout(toolbar); toolbar.setSpacing(5)
        self.tool_name=QLabel('Pencil'); toolbar.addWidget(self.tool_name); self.tool.currentTextChanged.connect(self.tool_name.setText)
        self.color_btn=QPushButton('Color'); self.color_btn.clicked.connect(self.pick); toolbar.addWidget(self.color_btn); self.update_color(); toolbar.addStretch()
        brushbar=QHBoxLayout(); ev.addLayout(brushbar); brushbar.setSpacing(5)
        self.alpha=QSpinBox(); self.alpha.setRange(0,255); self.alpha.setValue(255); self.alpha.setToolTip('Brush alpha (0–255)'); self.alpha.valueChanged.connect(self.change_alpha); brushbar.addWidget(QLabel('Alpha')); brushbar.addWidget(self.alpha)
        self.brush=QSpinBox(); self.brush.setRange(1,32); self.brush.setSuffix(' px'); self.brush.setToolTip('Brush size'); brushbar.addWidget(QLabel('Size')); brushbar.addWidget(self.brush); brushbar.addStretch()
        scroll=QScrollArea(); scroll.setWidgetResizable(True); self.canvas=Canvas(self); scroll.setWidget(self.canvas); ev.addWidget(scroll,1)
        bottom=QHBoxLayout(); ev.addLayout(bottom)
        self.zoom=QSpinBox(); self.zoom.setRange(1,40); self.zoom.setValue(8); self.zoom.setSuffix('×'); bottom.addWidget(QLabel('Zoom')); bottom.addWidget(self.zoom)
        self.grid=QCheckBox('Grid'); self.grid.setChecked(True); bottom.addWidget(self.grid)
        self.wrap=QCheckBox('Seamless'); self.wrap.setChecked(True); self.wrap.setToolTip('Wrap brush strokes across opposite edges'); bottom.addWidget(self.wrap); bottom.addStretch()
        self.workspace.addWidget(self.editor)
        self.palettes={'Mars':['#301c20','#522b25','#763a2c','#99503a','#ba6947','#d48d60','#e5b486','#f0d5ac'], 'Stone':['#22252a','#3d4147','#555a60','#73797d','#909598','#b0b5b8','#d0d3d4','#eeeeee'], 'Classic':['#000000','#ffffff','#ff0000','#00aa00','#0000ff','#ffff00','#00ffff','#ff00ff'], 'Custom':[]}
        self.inspector=QDockWidget('Texture properties',self); tabs=QTabWidget(); self.inspector.setWidget(tabs)
        self.layers_dock=LayersDock(self); tabs.addTab(self.layers_dock,'Layers')
        colors=QWidget(); cv=QVBoxLayout(colors); self.palette_select=QComboBox(); self.palette_select.addItems(self.palettes); cv.addWidget(self.palette_select)
        palette_scroll=QScrollArea(); palette_scroll.setWidgetResizable(True); swatch_widget=QWidget(); self.swatches=QGridLayout(swatch_widget); self.swatches.setAlignment(Qt.AlignmentFlag.AlignTop|Qt.AlignmentFlag.AlignLeft); palette_scroll.setWidget(swatch_widget); cv.addWidget(palette_scroll,1)
        add=QPushButton('Add active color'); add.clicked.connect(self.add_color); cv.addWidget(add); tabs.addTab(colors,'Colors')
        preview_page=QWidget(); pv=QVBoxLayout(preview_page); self.repeat=QComboBox(); self.repeat.addItems(['2','3','5','9']); self.repeat.setCurrentText('3'); pv.addWidget(QLabel('Repeat tiles')); pv.addWidget(self.repeat); self.random_rotation=QCheckBox('Random 90° rotations'); self.random_rotation.setToolTip('Preview independently rotated tiles; does not modify textures'); pv.addWidget(self.random_rotation); self.rotation_safe=QCheckBox('Match edges for 90° rotations'); self.rotation_safe.setToolTip('Link edge pixels and equalize the outer pixel ring of the final texture. Square textures only.'); pv.addWidget(self.rotation_safe); self.preview=Preview(self); pv.addWidget(self.preview,1); tabs.addTab(preview_page,'Tile')
        self.palette_select.currentTextChanged.connect(self.show_palette); self.show_palette()
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea,self.inspector)
        self.brush.valueChanged.connect(self.canvas.update); self.wrap.toggled.connect(self.canvas.update); self.tool.currentTextChanged.connect(self.canvas.update)
        self.canvas.changed.connect(self.refresh); self.zoom.valueChanged.connect(self.canvas.resize_canvas); self.grid.toggled.connect(self.canvas.update); self.repeat.currentTextChanged.connect(self.preview.update); self.random_rotation.toggled.connect(self.preview.update); self.rotation_safe.toggled.connect(self.change_rotation_safe)
        from .mod_browser import ModBrowser
        self.mod_browser=ModBrowser(self); self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea,self.mod_browser)
        from .scene_ui import ScenePanel
        self.scene_panel=ScenePanel(self); self.workspace.insertWidget(0,self.scene_panel); self.workspace.setSizes([470,470])
        save_button=QPushButton('Save texture'); save_button.setToolTip('Export active texture to mod (Ctrl+S)'); save_button.clicked.connect(self.mod_browser.save); top.addWidget(save_button)
        top.addWidget(menu_button(root,'Save…',[('Save 3D scene…',self.scene_panel.save_scene),('Save layered texture (.pte)',self.save_project),('Export PNG…',self.save)]))
        self.resizeDocks([self.mod_browser,self.inspector],[235,285],Qt.Orientation.Horizontal)
        file=self.menuBar().addMenu('File'); edit=self.menuBar().addMenu('Edit'); scene=self.menuBar().addMenu('Scene'); view=self.menuBar().addMenu('View')
        self.action(file,'New texture / workspace','Ctrl+N',self.new)
        self.action(file,'Open scene…','Ctrl+Shift+O',self.scene_panel.open_scene); self.action(file,'Save scene…','Ctrl+Shift+Alt+S',self.scene_panel.save_scene); file.addSeparator()
        self.action(file,'Open texture project…','Ctrl+Alt+O',self.open_project); self.action(file,'Save texture project','Ctrl+Alt+S',self.save_project); self.action(file,'Save texture project as…',None,self.save_project_as); file.addSeparator()
        self.action(file,'Import PNG','Ctrl+O',self.load); self.action(file,'Export PNG','Ctrl+Shift+S',self.save); self.action(file,'Save texture to mod','Ctrl+S',self.mod_browser.save)
        self.action(edit,'Undo','Ctrl+Z',self.undo); self.action(edit,'Redo','Ctrl+Y',self.redo); self.action(edit,'Clear active layer',None,self.clear); self.action(edit,'Generate noise…',None,self.noise)
        for title,fn in [('Add empty block',self.scene_panel.add_blank),('Add linked block',self.scene_panel.add_copy),('Add mod block…',self.scene_panel.choose_block),('Add mod texture…',lambda:self.scene_panel.choose_mod(False)),('Import vanilla texture…',self.scene_panel.vanilla),('Import reference PNG…',self.scene_panel.png),('Remove selected block',self.scene_panel.remove),('Reset camera',self.scene_panel.reset_camera)]: self.action(scene,title,None,fn)
        view.addAction(self.mod_browser.toggleViewAction()); view.addAction(self.inspector.toggleViewAction())
        for mode,shortcut in [('Split','Ctrl+1'),('2D','Ctrl+2'),('3D','Ctrl+3')]: self.action(view,mode+' workspace',shortcut,lambda m=mode:self.set_workspace_mode(m))
        self.canvas.resize_canvas(); self.refresh()

    def set_workspace_mode(self, mode):
        self.scene_panel.setVisible(mode!='2D'); self.editor.setVisible(mode!='3D'); self.tool_rail.setVisible(mode!='3D')
        for b in self.mode_group.buttons(): b.setChecked(b.text()==mode)
        if mode=='Split': self.workspace.setSizes([max(1,self.workspace.width()//2)]*2)

    def action(self, menu, name, shortcut, fn):
        a = QAction(name, self); a.triggered.connect(lambda checked=False: fn()); menu.addAction(a)
        if shortcut: a.setShortcut(QKeySequence(shortcut))

    def update_color(self):
        self.color_btn.setText(self.color.name().upper()); self.color_btn.setToolTip(f'Choose RGBA color · alpha {self.color.alpha()}')
        fg = 'black' if self.color.lightness() > 140 else 'white'
        self.color_btn.setStyleSheet(f'background:rgba({self.color.red()},{self.color.green()},{self.color.blue()},{self.color.alpha()}); color:{fg}; padding:5px;')

    def set_color(self, c):
        self.color = c; self.alpha.blockSignals(True); self.alpha.setValue(c.alpha()); self.alpha.blockSignals(False); self.update_color()

    def change_alpha(self, value):
        self.color.setAlpha(value); self.update_color()

    def noise(self, edit=False):
        from .noise_dialog import NoiseDialog
        NoiseDialog(self, edit).exec()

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

    def change_rotation_safe(self, checked):
        d=self.doc
        if d.width != d.height: return
        d.begin(); d.set_rotation_safe(checked); d.end()
        if checked: self.random_rotation.setChecked(True)
        self.refresh()

    def refresh(self):
        self.rotation_safe.blockSignals(True); self.rotation_safe.setChecked(self.doc.rotation_safe); self.rotation_safe.setEnabled(self.doc.width==self.doc.height); self.rotation_safe.blockSignals(False)
        self.random_rotation.setEnabled(self.doc.width==self.doc.height)
        self.canvas.update(); self.preview.update(); self.canvas.resize_canvas(); self.layers_dock.refresh();
        if hasattr(self, 'scene_panel'): self.scene_panel.sync()
        layer = self.doc.layer
        self.info.setText(f'{self.doc.width} × {self.doc.height} px · RGBA · {len(self.doc.layers)} layers'); self.editor_title.setText('2D · '+layer.name+(' · Mask' if self.doc.mask_edit else '')); self.editor_title.setToolTip('Active texture: '+(self.mod_browser.target.name if self.mod_browser.target else 'Untitled'))

    def confirm_replace(self):
        return QMessageBox.question(self, 'Replace texture', 'Replace current texture and 3D workspace? Save any work you want to keep first.') == QMessageBox.StandardButton.Yes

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
