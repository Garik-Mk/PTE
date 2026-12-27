"""Grid-based cube scene and orthographic face geometry (no Qt dependency)."""
from dataclasses import dataclass
from math import sin, cos

# Face normal, top-left corner, texture right vector, texture down vector.
FACES = {
 'north': ((0,0,-1),(1,1,0),(-1,0,0),(0,-1,0)),
 'south': ((0,0,1),(0,1,1),(1,0,0),(0,-1,0)),
 'east': ((1,0,0),(1,1,1),(0,0,-1),(0,-1,0)),
 'west': ((-1,0,0),(0,1,0),(0,0,1),(0,-1,0)),
 'up': ((0,1,0),(0,1,0),(1,0,0),(0,0,1)),
 'down': ((0,-1,0),(0,0,1),(1,0,0),(0,0,-1)),
}
def add(a,b): return tuple(x+y for x,y in zip(a,b))
def dot(a,b): return sum(x*y for x,y in zip(a,b))
@dataclass(eq=False)
class Material:
    document: object
    name: str = 'Untitled'
    target: object = None
    project_file: str | None = None
    readonly: bool = False

class Scene:
    def __init__(self, material):
        self.blocks={(0,0,0):dict.fromkeys(FACES,material)}
        self.selected=(0,0,0); self.face='south'
    @classmethod
    def from_faces(cls, faces):
        if set(faces) != set(FACES): raise ValueError('Expected six cube faces')
        scene = cls(faces['north'])
        scene.blocks[(0,0,0)] = dict(faces)
        scene.face = 'north'
        return scene
    def material(self): return self.blocks[self.selected][self.face]
    def adjacent(self): return add(self.selected,FACES[self.face][0])
    def place(self, material):
        return self.place_faces(dict.fromkeys(FACES, material))
    def place_faces(self, faces):
        if set(faces) != set(FACES): raise ValueError('Expected six cube faces')
        pos=self.adjacent()
        if pos in self.blocks: raise ValueError('That grid cell is occupied')
        self.blocks[pos]=dict(faces)
        return pos
    def assign(self, material, all_faces=False):
        if all_faces: self.blocks[self.selected]=dict.fromkeys(FACES,material)
        else: self.blocks[self.selected][self.face]=material
    def remove(self):
        if len(self.blocks)==1: raise ValueError('Keep at least one block')
        del self.blocks[self.selected]; self.selected=next(iter(self.blocks)); self.face='south'
    def surfaces(self, yaw, pitch):
        right=(cos(yaw),0,-sin(yaw))
        toward=(sin(yaw)*cos(pitch),sin(pitch),cos(yaw)*cos(pitch))
        up=(-sin(yaw)*sin(pitch),cos(pitch),-cos(yaw)*sin(pitch))
        result=[]
        for pos,faces in self.blocks.items():
            for face,mat in faces.items():
                n,o,u,v=FACES[face]
                if dot(n,toward)<=1e-7 or add(pos,n) in self.blocks: continue
                a=add(pos,o); pts=(a,add(a,u),add(add(a,u),v),add(a,v))
                xy=[(dot(p,right),-dot(p,up)) for p in pts]
                depth=sum(dot(p,toward) for p in pts)/4
                result.append((depth,pos,face,mat,xy))
        return sorted(result,key=lambda item:item[0])

    def save(self,path):
        import json, tempfile, zipfile
        from pathlib import Path
        materials=list(dict.fromkeys(m for faces in self.blocks.values() for m in faces.values()))
        ids={m:i for i,m in enumerate(materials)}
        meta={'version':1,'selected':self.selected,'face':self.face,'blocks':[{'pos':pos,'faces':{f:ids[m] for f,m in faces.items()}} for pos,faces in self.blocks.items()], 'materials':[{'name':m.name,'readonly':m.readonly,'resource':[m.target.namespace,m.target.name] if m.target else None} for m in materials]}
        with tempfile.TemporaryDirectory() as tmp, zipfile.ZipFile(path,'w',compression=zipfile.ZIP_DEFLATED) as z:
            for i,m in enumerate(materials):
                file=m.document.save_project(Path(tmp)/f'{i}.pte'); z.write(file,f'materials/{i}.pte')
            z.writestr('scene.json',json.dumps(meta))

    @classmethod
    def load(cls,path,entries=()):
        import json,tempfile,zipfile
        from pathlib import Path
        from .document import Document
        targets={(e.namespace,e.name):e for e in entries}
        with tempfile.TemporaryDirectory() as tmp, zipfile.ZipFile(path) as z:
            meta=json.loads(z.read('scene.json')); materials=[]
            if meta['version']!=1: raise ValueError('Unsupported scene version')
            for i,m in enumerate(meta['materials']):
                f=Path(tmp)/f'{i}.pte'; f.write_bytes(z.read(f'materials/{i}.pte'))
                materials.append(Material(Document.load_project(f),m['name'],targets.get(tuple(m['resource'] or [])),readonly=m['readonly']))
            scene=cls(materials[0]); scene.blocks={tuple(b['pos']):{face:materials[b['faces'][face]] for face in FACES} for b in meta['blocks']}; scene.selected=tuple(meta['selected']); scene.face=meta['face']; scene.material(); return scene
