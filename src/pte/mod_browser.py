from PySide6.QtCore import Qt, QSettings, QSize
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (QDockWidget,QWidget,QVBoxLayout,QHBoxLayout,QPushButton,QLabel,QLineEdit,QComboBox,QListWidget,QListWidgetItem,QFileDialog,QMessageBox,QInputDialog,QMenu)
from PIL import Image
from .minecraft import ModProject
from .block_models import BlockModel
from .document import Document
from .widgets import menu_button

class ModBrowser(QDockWidget):
    def __init__(self,win):
        super().__init__('Texture library',win); self.win=win; self.project=None; self.target=None; self.entries=[]; self.settings=QSettings('PTE','ProceduralTextureEditor')
        widget=QWidget(); self.setWidget(widget); layout=QVBoxLayout(widget)
        row=QHBoxLayout(); layout.addLayout(row)
        b=QPushButton('Open mod…'); b.clicked.connect(self.choose); row.addWidget(b,1)
        row.addWidget(menu_button(widget,'⋯',[('Refresh library',self.scan),('Scan details',self.details)]))
        self.path=QLabel('No mod selected'); self.path.setWordWrap(True); layout.addWidget(self.path)
        self.filter=QLineEdit(); self.filter.setPlaceholderText('Search ID…'); layout.addWidget(self.filter)
        self.mode=QComboBox(); self.mode.addItems(['All textures','Block models','Missing','Existing','Blocks','Items']); layout.addWidget(self.mode)
        self.count=QLabel(); layout.addWidget(self.count)
        self.list=QListWidget(); self.list.setIconSize(QSize(24,24)); self.list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu); self.list.customContextMenuRequested.connect(self.context_menu); layout.addWidget(self.list,1)
        self.active=QLabel('No active texture'); self.active.setWordWrap(True); layout.addWidget(self.active)
        b=QPushButton('Open in new scene'); b.setToolTip('Open the selected texture or complete block as a new workspace'); b.clicked.connect(self.open_selected); layout.addWidget(b)
        layout.addWidget(menu_button(widget,'Use in scene', [('Add adjacent block',lambda:self.reference(False)),('Assign selected face',lambda:self.reference(True))]))
        self.filter.textChanged.connect(self.populate); self.mode.currentTextChanged.connect(self.populate); self.list.itemDoubleClicked.connect(lambda _:self.open_selected())
        last=self.settings.value('mod_root','')
        if last:
            from pathlib import Path
            if Path(last).is_dir(): self.project=ModProject(last); self.scan()
    def choose(self):
        path=QFileDialog.getExistingDirectory(self,'Choose mod project root',str(self.project.root) if self.project else '')
        if path:
            self.project=ModProject(path); self.detach(); self.filter.clear(); self.mode.setCurrentIndex(0); self.settings.setValue('mod_root',path); self.scan()
    def scan(self):
        if not self.project: return
        self.path.setText(self.project.root.name); self.path.setToolTip(str(self.project.root))
        try:
            self.entries=self.project.scan(); self.populate()
        except Exception as e: QMessageBox.warning(self,'Scan failed',str(e))
    def context_menu(self, point):
        item=self.list.itemAt(point)
        if item is None: return
        self.list.setCurrentItem(item); menu=QMenu(self)
        menu.addAction('Open in new workspace',self.open_selected)
        menu.addAction('Add adjacent block',lambda:self.reference(False))
        if not isinstance(item.data(Qt.ItemDataRole.UserRole), BlockModel):
            menu.addAction('Assign selected face',lambda:self.reference(True))
        menu.exec(self.list.viewport().mapToGlobal(point))
    def reference(self,assign=None):
        item=self.list.currentItem()
        if item:
            e=item.data(Qt.ItemDataRole.UserRole)
            if isinstance(e, BlockModel):
                if assign:
                    QMessageBox.information(self,'Block models','Choose an individual texture to assign a face, or add the entire block.')
                else:
                    self.win.scene_panel.block_entry(e)
            else:
                self.win.scene_panel.mod_entry(e,assign)
    def details(self):
        if not self.project: return
        lines = [f'Project: {self.project.root}', 'Resource directories:']
        for r in self.project.roots:
            a=r/'assets'
            lines.append(f'{a} | exists: {a.is_dir()}')
        lines.append(f'Textures found: {len(self.entries)}')
        lines.extend(self.project.diagnostics)
        lines.extend(self.project.warnings)
        QMessageBox.information(self,'Scan details','\n'.join(lines))
    def populate(self):
        self.list.clear(); mode=self.mode.currentText(); query=self.filter.text().lower()
        if mode == 'Block models':
            models = self.project.block_models if self.project else {}
            for model in sorted(models.values(), key=lambda m:m.id):
                if query not in model.id:
                    continue
                textures = [self.project.entries[key] for key in set(model.faces.values())]
                missing = sum(not e.exists for e in textures)
                item = QListWidgetItem(model.name + (' · missing textures' if missing else ''))
                item.setData(Qt.ItemDataRole.UserRole, model)
                item.setToolTip(f'{model.id}\nModel: {model.model}\nVariant: {model.variant or "default"}\n' +
                                '\n'.join(f'{face}: {ns}:{name}' for face,(ns,name) in model.faces.items()))
                front = self.project.entries[model.faces['north']]
                if front.exists:
                    pix=QPixmap(str(front.path))
                    item.setIcon(QIcon(pix.scaled(32,32,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.FastTransformation)))
                self.list.addItem(item)
            self.count.setText(f'{len(models)} cube models | {len(self.project.warnings) if self.project else 0} warnings')
            return
        for e in self.entries:
            ident=f'{e.namespace}:{e.name}'
            if query not in ident or (mode=='Missing' and e.exists) or (mode=='Existing' and not e.exists) or (mode=='Blocks' and not e.name.startswith('block/')) or (mode=='Items' and not e.name.startswith('item/')): continue
            status='PNG' if e.exists else ('INFERRED' if e.inferred else 'MISSING')
            item=QListWidgetItem(f'{e.name.split("/",1)[-1]}' + ('  · missing' if not e.exists else '')); item.setData(Qt.ItemDataRole.UserRole,e); item.setToolTip(f'{ident} [{status}]\n'+str(e.path)+'\n'+'\n'.join(sorted(e.sources)))
            if e.exists:
                pix=QPixmap(str(e.path)); item.setIcon(QIcon(pix.scaled(32,32,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.FastTransformation)))
            self.list.addItem(item)
        self.count.setText(f'{sum(e.exists for e in self.entries)} existing / {sum(not e.exists for e in self.entries)} missing | {len(self.project.warnings) if self.project else 0} warnings')
    def detach(self):
        self.target=None; self.active.setText('No active texture')
    def open_selected(self):
        item=self.list.currentItem()
        if not item: return
        e=item.data(Qt.ItemDataRole.UserRole)
        if not self.win.confirm_replace(): return
        if isinstance(e, BlockModel):
            self.win.scene_panel.block_entry(e,replace=True)
            return
        try:
            if e.path.is_file():
                with Image.open(e.path) as im:
                    d=Document(*im.size); d.layers[0].image=im.convert('RGBA')
            else:
                size,ok=QInputDialog.getInt(self,'New Minecraft texture','Resolution (square)',32,1,1024)
                if not ok: return
                d=Document(size,size)
            self.win.current_project_file=None; self.win.doc=d; self.target=e; self.active.setText(f'Active: {e.namespace}:{e.name}'); self.win.canvas.resize_canvas(); self.win.refresh()
        except Exception as ex: QMessageBox.warning(self,'Open failed',str(ex))
    def save(self):
        if not self.target or not self.project:
            self.win.save(); return
        try:
            if self.target.path.exists() and QMessageBox.question(self,'Overwrite PNG',f'Overwrite {self.target.path}?')!=QMessageBox.StandardButton.Yes: return
            self.project.save(self.target,self.win.doc); self.scan(); self.win.statusBar().showMessage(f'Saved {self.target.path}',5000)
        except Exception as e: QMessageBox.warning(self,'Save failed',str(e))
