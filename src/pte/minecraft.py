from dataclasses import dataclass, field
from pathlib import Path
import re
from .block_models import CubeModels

ID = re.compile(r'[a-z0-9_.-]+')
RESOURCE = re.compile(r'[a-z0-9_./-]+')

@dataclass
class Texture:
    namespace: str
    name: str
    path: Path
    exists: bool
    sources: set = field(default_factory=set)
    inferred: bool = False

def clean(code):
    return re.sub(r'"(?:\\.|[^"\\])*"|/\*.*?\*/|//[^\n]*', lambda m: m[0] if m[0].startswith('"') else ' ', code, flags=re.S)

class ModProject:
    def __init__(self, root):
        selected = Path(root).resolve()
        self.root = next((p for p in (selected,*selected.parents) if (p/'src/main/java').is_dir()), selected)
        self.roots = [self.root/'src/main/resources', self.root/'src/generated/resources']
        self.entries = {}; self.block_models = {}; self.warnings = []; self.diagnostics = []

    def scan(self):
        self.entries.clear(); self.block_models.clear(); self.warnings.clear(); self.diagnostics.clear()
        files = {}
        for p in sorted((self.root/'src/main/java').rglob('*.java')):
            try: files[p] = clean(p.read_text(encoding='utf-8-sig'))
            except (OSError, UnicodeError) as e: self.warnings.append(str(e))
        ids = {m[1] for code in files.values() for m in re.finditer(r'\b(?:MODID|MOD_ID)\s*=\s*"([a-z0-9_.-]+)"',code)}
        if not ids:
            prop = self.root/'gradle.properties'
            if prop.is_file():
                ids = set(re.findall(r'^\s*mod_id\s*=\s*([a-z0-9_.-]+)\s*$',prop.read_text(encoding='utf-8-sig'),re.M))
        if not ids:
            # Wahacraft-style package name, only when there is a unique registry package.
            ids = {m[1] for p,c in files.items() if p.stem in ('ModBlocks','ModItems') for m in re.finditer(r'\bpackage\s+com\.([a-z0-9_-]+)\.registry\s*;',c)}
            if ids: self.warnings.append('Mod ID inferred from Java package; verify namespace.')
        self.diagnostics.append(f'Java files: {len(files)} | namespaces: {", ".join(sorted(ids))}')
        if len(ids)!=1:
            self.warnings.append('Expected one mod ID in Java or gradle.properties.'); return []
        ns = next(iter(ids)); blocks={}; items={}; used=set(); providers=[]
        for p,c in files.items():
            source=str(p.relative_to(self.root))
            for m in re.finditer(r'\b(\w+)\s*=\s*(\w+)\s*\.\s*(registerSimpleBlock|registerBlock|registerSimpleItem|registerItem|registerSimpleBlockItem|register)\s*\(\s*"([a-z0-9_./-]+)"',c):
                symbol,obj,method,name=m.groups()
                if method=='registerSimpleBlockItem': continue
                kind = 'block' if method in ('registerSimpleBlock','registerBlock') or (method=='register' and 'block' in obj.lower()) else 'item' if method in ('registerSimpleItem','registerItem') or (method=='register' and 'item' in obj.lower()) else None
                if kind:
                    if kind=='item' and re.match(r'\s*,\s*(?:\([^)]*\)\s*->\s*)?new\s+BlockItem\b',c[m.end():]): continue
                    (blocks if kind=='block' else items)[(p.stem,symbol)]=(name,source)
            if re.search(r'extends\s+(?:BlockStateProvider|ItemModelProvider)\b',c) or p.stem in ('ModBlockStateProvider','ModItemModelProvider'): providers.append((p,c))
        for p,c in providers:
            source=str(p.relative_to(self.root))
            # Resolve the helper used by Wahacraft: cubeBlock(DeferredBlock...) -> cubeAll(name, modLoc("block/" + name)).
            helpers=set(re.findall(r'\bvoid\s+(\w+)\s*\(\s*DeferredBlock[^\n]*?\)\s*\{\s*String\s+(\w+)\s*=\s*\w+\.getId\(\)\.getPath\(\)\s*;\s*simpleBlockWithItem\s*\(.*?modLoc\s*\(\s*"block/"\s*\+\s*\2\s*\)',c,re.S))
            for helper,_ in helpers:
                for m in re.finditer(r'\b'+re.escape(helper)+r'\s*\(\s*(\w+)\.(\w+)\s*\)',c):
                    key=m.groups()
                    if key in blocks:
                        name,_=blocks[key]; self.add(ns,'block/'+name,source); used.add(key)
                    else: self.warnings.append(f'{p.name}: unresolved block {m[1]}.{m[2]}')
            for m in re.finditer(r'\bmodLoc\s*\(\s*"((?:block|item)/[a-z0-9_./-]+)"\s*\)',c):
                self.add(ns,m[1],source)
        # Resolve the registered blocks against real generated/authored JSON.
        # Do not invent a <block>.png when its six faces reference other files.
        resolver = CubeModels(self.root, self.roots)
        for name, _ in sorted(set(blocks.values())):
            try:
                model = resolver.block(ns, name)
                if model is None:
                    continue
                if any(texture_ns != ns for texture_ns, _ in model.faces.values()):
                    raise ValueError('External texture namespaces are not supported by block import')
                self.block_models[model.id] = model
                for texture_ns, texture_path in set(model.faces.values()):
                    self.add(texture_ns, texture_path, model.source)
            except (ValueError, OSError, UnicodeError) as ex:
                self.warnings.append(f'{ns}:{name}: {ex}')
        self.diagnostics.append(f'Importable cube models: {len(self.block_models)}')
        # Registration-only candidates remain explicitly inferred, not confirmed model references.
        for key,(name,source) in blocks.items():
            if key not in used and f'{ns}:{name}' not in self.block_models and (ns,'block/'+name) not in self.entries: self.add(ns,'block/'+name,source,inferred=True)
        for key,(name,source) in items.items():
            if (ns,'item/'+name) not in self.entries: self.add(ns,'item/'+name,source,inferred=True)
        self.diagnostics.append(f'Block registrations: {len(blocks)} | item registrations: {len(items)} | datagen providers: {len(providers)} | helper-resolved blocks: {len(used)}')
        # Resolve texture paths discovered from Java or registered cube models.
        for e in self.entries.values():
            for root in self.roots:
                path=root/'assets'/e.namespace/'textures'/f'{e.name}.png'
                if path.is_file(): e.path=path; e.exists=True; break
        return sorted(self.entries.values(),key=lambda e:(e.exists,e.namespace,e.name))

    def add(self,ns,name,source,existing=None,inferred=False):
        if not ID.fullmatch(ns) or not RESOURCE.fullmatch(name) or any(x in ('','.','..') for x in name.split('/')): return
        key=(ns,name)
        if key not in self.entries:
            self.entries[key]=Texture(ns,name,self.roots[0]/'assets'/ns/'textures'/f'{name}.png',False,inferred=inferred)
        e=self.entries[key]; e.sources.add(source)
        if not inferred: e.inferred=False

    def save(self,entry,document):
        path=entry.path.resolve()
        if not path.is_relative_to(self.root): raise ValueError('Texture path is outside project')
        path.parent.mkdir(parents=True,exist_ok=True); document.export(path); entry.exists=True
