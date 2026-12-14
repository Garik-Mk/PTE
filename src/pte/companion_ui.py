from collections import Counter
from PySide6.QtCore import Qt, QRectF, QSettings
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (QDockWidget, QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QComboBox,
                               QLineEdit, QListWidget, QListWidgetItem, QFileDialog, QMessageBox, QGridLayout)
from PIL import Image
from .reference import vanilla_entries, load_vanilla, palette, installed_jars
from .ui import checker, qimage

SIDES = ('Left', 'Right', 'Top', 'Bottom')

class CompanionsCanvas(QWidget):
    def __init__(self, dock):
        super().__init__(); self.dock = dock; self.setMinimumSize(220, 220); self.setMouseTracking(True); self.rects = []

    def layout_rects(self):
        self.rects = []
        center_im = self.dock.center_image()
        if center_im is None:
            return
        W, H = self.width(), self.height()
        margin = 10
        left = [c for c in self.dock.companions if c['side'] == 'Left']
        right = [c for c in self.dock.companions if c['side'] == 'Right']
        top = [c for c in self.dock.companions if c['side'] == 'Top']
        bottom = [c for c in self.dock.companions if c['side'] == 'Bottom']
        has_left, has_right = bool(left), bool(right)
        has_top, has_bottom = bool(top), bool(bottom)
        cols = 1 + int(has_left) + int(has_right)
        rows = 1 + int(has_top) + int(has_bottom)
        base = min((W - 2*margin) / max(cols, 1), (H - 2*margin) / max(rows, 1))
        cx = margin + (base if has_left else 0)
        cy = margin + (base if has_top else 0)
        center_rect = QRectF(cx, cy, base, base)
        self.rects.append(('center', None, center_rect, center_im))

        if left:
            side_x = margin
            h = base / len(left)
            for i, c in enumerate(left):
                self.rects.append(('companion', c, QRectF(side_x, cy + i*h, base, h), c['image']))
        if right:
            side_x = cx + base
            h = base / len(right)
            for i, c in enumerate(right):
                self.rects.append(('companion', c, QRectF(side_x, cy + i*h, base, h), c['image']))
        if top:
            side_y = margin
            w = base / len(top)
            for i, c in enumerate(top):
                self.rects.append(('companion', c, QRectF(cx + i*w, side_y, w, base), c['image']))
        if bottom:
            side_y = cy + base
            w = base / len(bottom)
            for i, c in enumerate(bottom):
                self.rects.append(('companion', c, QRectF(cx + i*w, side_y, w, base), c['image']))

    def paintEvent(self, event):
        p = QPainter(self); p.fillRect(self.rect(), QColor('#202126'))
        self.layout_rects()
        for kind, meta, rect, im in self.rects:
            checker(p, rect)
            p.drawImage(rect, qimage(im))
            p.setPen(QColor('#d9d9df' if kind == 'center' else '#9fc3ff'))
            p.drawRect(rect)
            label = 'Current' if kind == 'center' else meta['name'].split(':')[-1]
            p.drawText(rect.adjusted(3, 3, -3, -3), Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft, label)

    def sample(self, pos):
        for kind, meta, rect, im in reversed(self.rects):
            if rect.contains(pos):
                x = int((pos.x() - rect.x()) / max(rect.width(), 1e-6) * im.width)
                y = int((pos.y() - rect.y()) / max(rect.height(), 1e-6) * im.height)
                x = max(0, min(im.width - 1, x)); y = max(0, min(im.height - 1, y))
                return kind, meta, im.getpixel((x, y))
        return None

    def mouseMoveEvent(self, event):
        hit = self.sample(event.position())
        if hit:
            kind, meta, c = hit
            src = 'Current texture' if kind == 'center' else meta['name']
            self.dock.pixel.setText(f'{src} | RGBA: {c}')

    def mousePressEvent(self, event):
        hit = self.sample(event.position())
        if hit and event.button() == Qt.MouseButton.LeftButton:
            _, _, c = hit
            self.dock.win.set_color(QColor(*c))


class CompanionsDock(QDockWidget):
    def __init__(self, win):
        super().__init__('Companions / multiblock view', win)
        self.win = win; self.jar = None; self.names = []; self.lookup = {}; self.companions = []; self.settings = QSettings('PTE', 'ProceduralTextureEditor')
        widget = QWidget(); self.setWidget(widget); layout = QVBoxLayout(widget)

        self.source = QComboBox(); self.source.addItems(['Mod textures', 'Vanilla Minecraft']); layout.addWidget(self.source)
        tools = QHBoxLayout(); layout.addLayout(tools)
        for title, fn in [('Open PNG…', self.open_png), ('Minecraft JAR…', self.choose_jar), ('Refresh', self.reload)]:
            b = QPushButton(title); b.clicked.connect(fn); tools.addWidget(b)

        self.filter = QLineEdit(); self.filter.setPlaceholderText('Search block / texture…'); layout.addWidget(self.filter)
        self.source_list = QListWidget(); self.source_list.setMaximumHeight(130); layout.addWidget(self.source_list)

        row = QHBoxLayout(); layout.addLayout(row)
        self.side = QComboBox(); self.side.addItems(SIDES); row.addWidget(self.side)
        add_btn = QPushButton('Add selected'); add_btn.clicked.connect(self.add_selected); row.addWidget(add_btn)
        add_current = QPushButton('Add current PNG'); add_current.clicked.connect(self.add_current); row.addWidget(add_current)

        layout.addWidget(QLabel('Companion blocks'))
        self.list = QListWidget(); self.list.setMaximumHeight(140); layout.addWidget(self.list)
        row2 = QHBoxLayout(); layout.addLayout(row2)
        rem = QPushButton('Remove selected'); rem.clicked.connect(self.remove_selected); row2.addWidget(rem)
        clear = QPushButton('Clear all'); clear.clicked.connect(self.clear_all); row2.addWidget(clear)
        move = QPushButton('Change side'); move.clicked.connect(self.change_side); row2.addWidget(move)

        self.label = QLabel('No companions loaded'); self.label.setWordWrap(True); layout.addWidget(self.label)
        self.canvas = CompanionsCanvas(self); layout.addWidget(self.canvas, 1)
        self.pixel = QLabel('Click any visible block pixel to sample RGBA'); layout.addWidget(self.pixel)
        self.swatches = QGridLayout(); layout.addLayout(self.swatches)
        b = QPushButton('Add visible companion colors to Custom'); b.clicked.connect(self.add_palette); layout.addWidget(b)

        self.source.currentTextChanged.connect(self.reload)
        self.filter.textChanged.connect(self.populate)
        self.source_list.itemDoubleClicked.connect(lambda *_: self.add_selected())
        self.list.currentItemChanged.connect(self.refresh_palette)

        last = self.settings.value('reference_jar', '')
        if last:
            try: self.set_jar(last)
            except Exception: pass
        self.reload()

    def center_image(self):
        try:
            return self.win.doc.composite()
        except Exception:
            return None

    def set_jar(self, path):
        names = vanilla_entries(path)
        if not names:
            raise ValueError('No vanilla block/item textures found in this JAR')
        self.jar = str(path); self.names = names; self.settings.setValue('reference_jar', self.jar)

    def choose_jar(self):
        jars = installed_jars(); start = self.jar or (str(jars[0]) if jars else '')
        path, _ = QFileDialog.getOpenFileName(self, 'Select Minecraft client JAR', start, 'JAR (*.jar)')
        if path:
            try:
                self.set_jar(path); self.source.setCurrentIndex(1); self.reload()
            except Exception as e:
                QMessageBox.warning(self, 'Companion error', str(e))

    def reload(self, *args):
        if self.source.currentIndex() == 1 and self.jar is None:
            for path in installed_jars():
                try: self.set_jar(path); break
                except Exception: continue
        self.populate(); self.canvas.update()

    def populate(self, *args):
        self.source_list.clear(); self.lookup = {}
        query = self.filter.text().lower()
        if self.source.currentIndex() == 0:
            for e in self.win.mod_browser.entries:
                if e.path.is_file():
                    self.lookup[e.namespace + ':' + e.name] = ('path', e.path)
        else:
            self.lookup = {'minecraft:' + n: ('vanilla', n) for n in self.names}
        self.source_list.addItems(sorted(n for n in self.lookup if query in n.lower()))

    def _load_source(self, key):
        kind, value = self.lookup[key]
        if kind == 'path':
            with Image.open(value) as im:
                return im.convert('RGBA')
        return load_vanilla(self.jar, value)

    def add_companion_image(self, im, name, side=None):
        self.companions.append({'name': name, 'image': im.copy(), 'side': side or self.side.currentText()})
        self.refresh_list(); self.canvas.update(); self.show()

    def add_selected(self):
        item = self.source_list.currentItem()
        if not item: return
        key = item.text()
        try:
            self.add_companion_image(self._load_source(key), key)
        except Exception as e:
            QMessageBox.warning(self, 'Companion error', str(e))

    def add_current(self):
        self.add_companion_image(self.win.doc.composite(), 'current_working_texture')

    def add_mod_path(self, path, name, side=None):
        try:
            with Image.open(path) as im:
                self.add_companion_image(im.convert('RGBA'), name, side)
        except Exception as e:
            QMessageBox.warning(self, 'Companion error', str(e))

    def open_png(self):
        path, _ = QFileDialog.getOpenFileName(self, 'Open companion PNG', '', 'PNG (*.png)')
        if path:
            try:
                with Image.open(path) as im:
                    self.add_companion_image(im.convert('RGBA'), path)
            except Exception as e:
                QMessageBox.warning(self, 'Companion error', str(e))

    def refresh_list(self):
        self.list.clear()
        for c in self.companions:
            self.list.addItem(f"[{c['side']}] {c['name']}")
        self.label.setText(f'{len(self.companions)} companions | current center uses active texture')
        self.refresh_palette()

    def remove_selected(self):
        row = self.list.currentRow()
        if row >= 0:
            self.companions.pop(row)
            self.refresh_list(); self.canvas.update()

    def clear_all(self):
        self.companions.clear(); self.refresh_list(); self.canvas.update()

    def change_side(self):
        row = self.list.currentRow()
        if row >= 0:
            self.companions[row]['side'] = self.side.currentText()
            self.refresh_list(); self.canvas.update()

    def current_palette_source(self):
        images = [c['image'] for c in self.companions]
        if not images:
            return []
        all_colors = []
        for im in images:
            all_colors.extend([c for c in im.convert('RGBA').getdata() if c[3] > 0])
        return [c for c, _ in Counter(all_colors).most_common(24)]

    def refresh_palette(self, *args):
        while self.swatches.count():
            w = self.swatches.takeAt(0).widget()
            if w: w.deleteLater()
        for i, c in enumerate(self.current_palette_source()):
            b = QPushButton(); b.setFixedSize(25, 23); b.setToolTip(str(c)); b.setStyleSheet(f'background:rgba({c[0]},{c[1]},{c[2]},{c[3]});')
            b.clicked.connect(lambda checked=False, c=c: self.win.set_color(QColor(*c)))
            self.swatches.addWidget(b, i // 8, i % 8)

    def add_palette(self):
        colors = self.win.palettes['Custom']
        for c in self.current_palette_source():
            h = QColor(*c).name(QColor.NameFormat.HexArgb)
            if h not in colors: colors.append(h)
        self.win.palette_select.setCurrentText('Custom'); self.win.show_palette()
