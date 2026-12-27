import math
from PySide6.QtCore import Qt, QPointF, QRectF, QSettings
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF, QTransform
from PySide6.QtWidgets import QWidget,QVBoxLayout,QHBoxLayout,QPushButton,QLabel,QComboBox,QFileDialog,QMessageBox,QInputDialog,QDialog,QListWidget,QLineEdit,QDialogButtonBox,QMenu
from PIL import Image
from .scene import Scene, Material, FACES
from .document import Document
from .reference import vanilla_entries,load_vanilla,installed_jars,palette
from .ui import qimage
from .widgets import menu_button

class View3D(QWidget):
    def __init__(self,panel):
        super().__init__(); self.panel=panel; self.yaw=.65; self.pitch=.48; self.zoom=1.; self.drag=None; self.drag_distance=0; self.hits=[]; self.setMinimumSize(180,180)
    def paintEvent(self,e):
        p=QPainter(self); p.fillRect(self.rect(),QColor('#20242b')); scene=self.panel.scene
        surfaces=scene.surfaces(self.yaw,self.pitch); self.hits=[]
        points=[xy for s in surfaces for xy in s[4]]
        if not points: return
        xs,ys=zip(*points); cx=(min(xs)+max(xs))/2; cy=(min(ys)+max(ys))/2
        scale=min(max(1,self.width()-40)/max(.1,max(xs)-min(xs)),max(1,self.height()-40)/max(.1,max(ys)-min(ys)))*self.zoom
        cache={}
        for _,pos,face,mat,xy in surfaces:
            pts=[QPointF(self.width()/2+(x-cx)*scale,self.height()/2+(y-cy)*scale) for x,y in xy]
            a,b,c,d=pts; transform=QTransform(b.x()-a.x(),b.y()-a.y(),d.x()-a.x(),d.y()-a.y(),a.x(),a.y())
            if mat not in cache: cache[mat]=mat.document.composite()
            im=cache[mat]; p.save(); p.setTransform(transform); p.fillRect(QRectF(0,0,1,1),QColor('#666a73')); p.drawImage(QRectF(0,0,1,1),qimage(im)); p.restore()
            poly=QPolygonF(pts); selected=pos==scene.selected and face==scene.face
            p.setPen(QPen(QColor('#ffd166' if selected else '#343943'),2 if selected else 1)); p.drawPolygon(poly); self.hits.append((pos,face,mat,poly,transform,im))
    def mousePressEvent(self,e):
        if e.button()==Qt.MouseButton.RightButton: self.drag=e.position(); self.drag_distance=0; return
        if e.button()!=Qt.MouseButton.LeftButton: return
        for pos,face,mat,poly,t,im in reversed(self.hits):
            if poly.containsPoint(e.position(),Qt.FillRule.OddEvenFill):
                if e.modifiers() & Qt.KeyboardModifier.ShiftModifier or mat.readonly:
                    inv,ok=t.inverted()
                    if ok:
                        uv=inv.map(e.position()); x=max(0,min(im.width-1,int(uv.x()*im.width))); y=max(0,min(im.height-1,int(uv.y()*im.height))); self.panel.win.set_color(QColor(*im.getpixel((x,y))))
                    if mat.readonly and not (e.modifiers() & Qt.KeyboardModifier.ShiftModifier): self.panel.select(pos,face)
                else: self.panel.select(pos,face)
                return
    def mouseMoveEvent(self,e):
        if self.drag is not None:
            delta=e.position()-self.drag; self.drag=e.position(); self.drag_distance+=abs(delta.x())+abs(delta.y()); self.yaw+=delta.x()*.012; self.pitch=max(-1.5,min(1.5,self.pitch+delta.y()*.012)); self.update()
    def mouseReleaseEvent(self,e):
        if e.button()==Qt.MouseButton.RightButton:
            self.drag=None
            if self.drag_distance<4:
                for pos,face,mat,poly,t,im in reversed(self.hits):
                    if poly.containsPoint(e.position(),Qt.FillRule.OddEvenFill):
                        self.panel.select(pos,face); self.panel.context_menu(e.globalPosition().toPoint()); break
    def wheelEvent(self,e):
        self.zoom=max(.15,min(6,self.zoom*1.15**(e.angleDelta().y()/120))); self.update()

class ScenePanel(QWidget):
    def __init__(self,win):
        super().__init__(); self.win=win; self.scene=Scene(Material(win.doc)); self.bound=win.doc; self.settings=QSettings('PTE','ProceduralTextureEditor'); self.jar=self.settings.value('reference_jar',''); 
        layout=QVBoxLayout(self); layout.setContentsMargins(0,0,0,0)
        self.title=QLabel('3D · Scene'); layout.addWidget(self.title)
        row=QHBoxLayout(); layout.addLayout(row); row.setSpacing(5)
        self.add_ops=[('Empty block',self.add_blank),('Linked copy of selected texture',self.add_copy),None,('From mod block…',self.choose_block),('From mod texture…',lambda:self.choose_mod(False)),('From Minecraft…',lambda:self.vanilla(False)),('From PNG…',lambda:self.png(False))]
        self.face_ops=[('Make independent copy',self.new_face),('Use on all six faces',self.all_faces),None,('Use mod texture…',lambda:self.choose_mod(True)),('Use Minecraft texture…',lambda:self.vanilla(True)),('Use PNG…',lambda:self.png(True)),None,('Extract colors to palette',self.colors)]
        row.addWidget(menu_button(self,'+ Block',self.add_ops,'Place a block beside the selected face'))
        row.addWidget(menu_button(self,'Texture',self.face_ops,'Change texture assignment of the selected face'))
        row.addWidget(menu_button(self,'Scene', [('Remove selected block',self.remove),('Reset camera',self.reset_camera),('Choose Minecraft JAR…',self.choose_jar)]))
        row.addStretch()
        self.view=View3D(self); layout.addWidget(self.view,1)
        bottom=QHBoxLayout(); layout.addLayout(bottom); bottom.addWidget(QLabel('Face'))
        self.face=QComboBox(); self.face.addItems(FACES); bottom.addWidget(self.face); self.face.currentTextChanged.connect(self.choose_face); bottom.addStretch()
        self.label=QLabel(); self.label.setWordWrap(True); self.label.setProperty('muted',True); layout.addWidget(self.label)
        hint=QLabel('Click: select · Shift+click: sample · Right drag: orbit · Wheel: zoom'); hint.setWordWrap(True); hint.setProperty('muted',True); layout.addWidget(hint)
        self.update_label()
    def update_label(self):
        m=self.scene.material(); self.label.setText(f'{len(self.scene.blocks)} blocks · {self.scene.selected} · {m.name}'+(' · Read-only reference (2D stays on last editable texture)' if m.readonly else ''))
        self.face.blockSignals(True); self.face.setCurrentText(self.scene.face); self.face.blockSignals(False); self.view.update()
    def context_menu(self, global_pos):
        menu=QMenu(self); add=menu.addMenu('Add adjacent block'); texture=menu.addMenu('Selected face texture')
        for target,entries in ((add,self.add_ops),(texture,self.face_ops)):
            for entry in entries:
                if entry is None: target.addSeparator(); continue
                title,fn=entry; action=target.addAction(title); action.triggered.connect(lambda checked=False,f=fn:f())
        menu.addSeparator(); menu.addAction('Remove selected block',self.remove); menu.exec(global_pos)
    def reset_camera(self):
        self.view.yaw=.65; self.view.pitch=.48; self.view.zoom=1.; self.view.update()
    def sync(self):
        if self.win.doc is not self.bound:
            target=self.win.mod_browser.target; name=target.name if target else 'Untitled'
            self.scene=Scene(Material(self.win.doc,name,target,self.win.current_project_file)); self.bound=self.win.doc
        self.update_label()
    def remember(self):
        # Save the file association of the last editable face, even when a reference is selected.
        for faces in self.scene.blocks.values():
            for m in faces.values():
                if m.document is self.bound and not m.readonly: m.project_file=self.win.current_project_file
    def select(self,pos,face):
        self.remember(); self.scene.selected=pos; self.scene.face=face; m=self.scene.material()
        if not m.readonly:
            self.bound=self.win.doc=m.document; self.win.current_project_file=m.project_file; self.win.mod_browser.target=m.target
            self.win.mod_browser.active.setText('Active: '+m.name if m.target else 'No active mod texture'); self.win.refresh()
        self.update_label()
    def choose_face(self,face): self.select(self.scene.selected,face)
    def insert(self,m,assign=False):
        try:
            if assign: self.scene.assign(m); self.select(self.scene.selected,self.scene.face)
            else:
                pos=self.scene.place(m); self.select(pos,self.scene.face)
        except ValueError as e: QMessageBox.warning(self,'Scene',str(e))
    def add_blank(self): self.insert(Material(Document(self.win.doc.width,self.win.doc.height),'New block'))
    def add_copy(self): self.insert(self.scene.material())
    def new_face(self):
        m=self.scene.material(); d=Document.deserialize(m.document.snapshot()); self.insert(Material(d,m.name+' / '+self.scene.face),True)
    def all_faces(self):
        if QMessageBox.question(self,'All faces','Replace all six face assignments of this block?')==QMessageBox.StandardButton.Yes:
            self.scene.assign(self.scene.material(),True); self.update_label()
    def remove(self):
        if len(self.scene.blocks)>1 and QMessageBox.question(self,'Remove block','Remove selected block from the scene?')!=QMessageBox.StandardButton.Yes: return
        try: self.remember(); self.scene.remove(); self.select(self.scene.selected,self.scene.face)
        except ValueError as e: QMessageBox.warning(self,'Scene',str(e))
    def placement(self):
        choice,ok=QInputDialog.getItem(self,'Texture placement','Action',['Add adjacent block','Assign selected face'],0,False); return None if not ok else choice.startswith('Assign')
    def image_material(self,im,name,readonly=False,target=None):
        d=Document(*im.size); d.layers[0].image=im.convert('RGBA'); return Material(d,name,target,readonly=readonly)
    def choose_mod(self, assign):
        entries=self.win.mod_browser.entries
        if not entries:
            QMessageBox.information(self,'Mod textures','Open a mod folder in the library first.'); return
        dlg=QDialog(self); dlg.setWindowTitle('Select mod texture'); layout=QVBoxLayout(dlg)
        search=QLineEdit(); search.setPlaceholderText('Search textures…'); layout.addWidget(search); items=QListWidget(); layout.addWidget(items)
        def populate(text=''):
            items.clear()
            for e in entries:
                name=e.namespace+':'+e.name
                if text.lower() not in name.lower(): continue
                from PySide6.QtWidgets import QListWidgetItem
                item=QListWidgetItem(name+('' if e.exists else '  [missing]')); item.setData(Qt.ItemDataRole.UserRole,e); items.addItem(item)
            items.setCurrentRow(0)
        search.textChanged.connect(populate); populate(); buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel); layout.addWidget(buttons); buttons.accepted.connect(dlg.accept); buttons.rejected.connect(dlg.reject); items.itemDoubleClicked.connect(lambda _:dlg.accept()); dlg.resize(480,500)
        if dlg.exec() and items.currentItem(): self.mod_entry(items.currentItem().data(Qt.ItemDataRole.UserRole),assign)
    def material_for_entry(self, e, existing):
        key = e.path.resolve()
        if key not in existing:
            if e.path.is_file():
                with Image.open(e.path) as im:
                    existing[key] = self.image_material(im, e.namespace+':'+e.name, target=e)
            else:
                existing[key] = Material(Document(self.win.doc.width,self.win.doc.height),e.namespace+':'+e.name,e)
        return existing[key]

    def scene_materials(self):
        return {m.target.path.resolve(): m
                for faces in self.scene.blocks.values() for m in faces.values() if m.target}

    def mod_entry(self,e,assign=None):
        if assign is None: assign=self.placement()
        if assign is None: return
        try:
            self.insert(self.material_for_entry(e, self.scene_materials()), assign)
        except Exception as ex: QMessageBox.warning(self,'Scene',str(ex))

    def block_entry(self, model, replace=False):
        """Open a real cube or place it adjacent using shared model textures."""
        try:
            project = self.win.mod_browser.project
            if not project:
                raise ValueError('Open the mod project first')
            if not replace and self.scene.adjacent() in self.scene.blocks:
                raise ValueError('That grid cell is occupied')
            existing = {} if replace else self.scene_materials()
            faces = {face: self.material_for_entry(project.entries[key], existing)
                     for face, key in model.faces.items()}
            if replace:
                self.scene = Scene.from_faces(faces)
                self.win.current_project_file = None
                # Make the canonical north/front face visible initially.
                self.reset_camera()
                self.view.yaw = math.pi - .65
                self.select((0,0,0), 'north')
                self.win.set_workspace_mode('Split')
            else:
                self.select(self.scene.place_faces(faces), 'north')
            self.win.statusBar().showMessage(f'Loaded {model.id} · {len(set(model.faces.values()))} textures',5000)
        except Exception as ex:
            QMessageBox.warning(self, 'Block model', str(ex))

    def choose_block(self):
        project = self.win.mod_browser.project
        models = project.block_models if project else {}
        if not models:
            QMessageBox.information(self,'Block models','No supported cube models found. Open a mod with generated block models (runData).')
            return
        name, ok = QInputDialog.getItem(self,'Add block','Block model',sorted(models),0,False)
        if ok:
            self.block_entry(models[name])

    def png(self,assign=None):
        path,_=QFileDialog.getOpenFileName(self,'Open texture','','PNG (*.png)')
        if not path: return
        if assign is None: assign=self.placement()
        if assign is None: return
        try:
            with Image.open(path) as im: self.insert(self.image_material(im,path,True),assign)
        except Exception as ex: QMessageBox.warning(self,'Scene',str(ex))
    def vanilla(self,assign=None):
        from pathlib import Path
        jars=installed_jars(); path=self.jar if self.jar and Path(self.jar).is_file() else (str(jars[0]) if jars else '')
        if not path: path,_=QFileDialog.getOpenFileName(self,'Minecraft client JAR','','JAR (*.jar)')
        if not path: return
        try: names=vanilla_entries(path); self.jar=path; self.settings.setValue('reference_jar',path)
        except Exception as ex: QMessageBox.warning(self,'Scene',str(ex)); return
        dlg=QDialog(self); dlg.setWindowTitle('Vanilla textures'); dlg.resize(480,500); layout=QVBoxLayout(dlg); jar_label=QLabel(str(path)); jar_label.setWordWrap(True); layout.addWidget(jar_label); search=QLineEdit(); search.setPlaceholderText('Search texture'); layout.addWidget(search); items=QListWidget(); layout.addWidget(items)
        def populate(text=''): items.clear(); items.addItems([n for n in names if text.lower() in n]); items.setCurrentRow(0)
        search.textChanged.connect(populate); populate(); buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel); layout.addWidget(buttons); buttons.accepted.connect(dlg.accept); buttons.rejected.connect(dlg.reject); items.itemDoubleClicked.connect(lambda _:dlg.accept())
        if not dlg.exec() or not items.currentItem(): return
        name=items.currentItem().text();
        if assign is None: assign=self.placement()
        if assign is None: return
        try: self.insert(self.image_material(load_vanilla(path,name),'minecraft:'+name,True),assign)
        except Exception as ex: QMessageBox.warning(self,'Scene',str(ex))
    def choose_jar(self):
        path,_=QFileDialog.getOpenFileName(self,'Minecraft client JAR',self.jar,'JAR (*.jar)')
        if path:
            try:
                if not vanilla_entries(path): raise ValueError('No vanilla textures in this JAR')
                self.jar=path; self.settings.setValue('reference_jar',path)
            except Exception as ex: QMessageBox.warning(self,'Minecraft JAR',str(ex))
    def colors(self):
        colors=self.win.palettes['Custom']
        for c in palette(self.scene.material().document.composite()):
            h=QColor(*c).name(QColor.NameFormat.HexArgb)
            if h not in colors: colors.append(h)
        self.win.palette_select.setCurrentText('Custom'); self.win.show_palette()

    def save_scene(self):
        path,_=QFileDialog.getSaveFileName(self,'Save 3D workspace','multiblock.ptscene','PTE scene (*.ptscene)')
        if not path: return
        try: self.scene.save(path if path.lower().endswith('.ptscene') else path+'.ptscene')
        except Exception as ex: QMessageBox.warning(self,'Scene',str(ex))
    def open_scene(self):
        path,_=QFileDialog.getOpenFileName(self,'Open 3D workspace','','PTE scene (*.ptscene)')
        if not path or not self.win.confirm_replace(): return
        try:
            scene=Scene.load(path,self.win.mod_browser.entries); self.scene=scene
            selected=scene.selected; face=scene.face
            if scene.material().readonly:
                editable=next(((pos,f) for pos,faces in scene.blocks.items() for f,m in faces.items() if not m.readonly),None)
                if editable: selected,face=editable
                else:
                    self.win.mod_browser.detach(); self.win.current_project_file=None; self.bound=self.win.doc=Document(); self.win.refresh()
            self.select(selected,face)
        except Exception as ex: QMessageBox.warning(self,'Scene',str(ex))
