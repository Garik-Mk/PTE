"""Resolve the six texture references of a full, unrotated Minecraft cube.

Only the geometry supported by the PTE scene renderer is accepted. This is
not a general Minecraft model renderer: multipart, partial cuboids, rotated
UVs and blockstate rotations are deliberately not approximated.
"""
from dataclasses import dataclass
import json
import re

FACES = ('north', 'south', 'east', 'west', 'up', 'down')
SIDES = FACES[:4]

def all_faces(key):
    return dict.fromkeys(FACES, '#' + key)

def cube_sides(key, up, down, front=None):
    result = dict.fromkeys(SIDES, '#' + key)
    result.update(up='#' + up, down='#' + down)
    if front:
        result['north'] = '#' + front
    return result

# These vanilla template parents need no client JAR. The renderer already
# uses a complete cube with standard face UVs.
TEMPLATES = {
    'block/cube': {face: '#' + face for face in FACES},
    'block/cube_all': all_faces('all'),
    'block/cube_column': cube_sides('side', 'end', 'end'),
    'block/cube_bottom_top': cube_sides('side', 'top', 'bottom'),
    'block/cube_top': cube_sides('side', 'top', 'side'),
    'block/orientable': cube_sides('side', 'top', 'top', 'front'),
    'block/orientable_with_bottom': cube_sides('side', 'top', 'bottom', 'front'),
}

@dataclass(frozen=True)
class BlockModel:
    namespace: str
    name: str
    model: str
    variant: str
    faces: dict  # face -> (texture namespace, texture path)
    source: str

    @property
    def id(self):
        return f'{self.namespace}:{self.name}'

def resource(value):
    """Minecraft unqualified resource locations refer to minecraft, not the mod."""
    if not isinstance(value, str):
        raise ValueError('Expected a resource location string')
    ns, path = value.split(':', 1) if ':' in value else ('minecraft', value)
    if (not re.fullmatch(r'[a-z0-9_.-]+', ns)
            or ns in ('.', '..')
            or not re.fullmatch(r'[a-z0-9_./-]+', path)
            or any(part in ('', '.', '..') for part in path.split('/'))):
        raise ValueError(f'Invalid resource location: {value}')
    return ns, path

class CubeModels:
    def __init__(self, root, roots):
        self.root = root
        self.roots = roots
        self.cache = {}

    def locate(self, ns, directory, name):
        for root in self.roots:
            path = root / 'assets' / ns / directory / (name + '.json')
            if path.is_file():
                if not path.resolve().is_relative_to(self.root):
                    raise ValueError(f'Model outside mod project: {path}')
                return path
        return None

    @staticmethod
    def read(path):
        value = json.loads(path.read_text(encoding='utf-8-sig'))
        if not isinstance(value, dict):
            raise ValueError('Expected a JSON object')
        return value

    def model(self, key, stack=()):
        """Return inherited face variables and texture bindings (resolve last)."""
        if key in stack:
            raise ValueError(f'Cyclic model parent: {":".join(key)}')
        if key in self.cache:
            return self.cache[key]
        if len(stack) >= 64:
            raise ValueError('Model parent chain is too deep')
        ns, name = key
        path = self.locate(ns, 'models', name)
        if path is None:
            if ns == 'minecraft' and name in TEMPLATES:
                return TEMPLATES[name], {}
            if key == ('minecraft', 'block/block'):
                return None, {}
            raise ValueError(f'Unsupported or missing model {ns}:{name}')
        data = self.read(path)
        if 'loader' in data:
            raise ValueError('Custom model loaders are not supported')
        if 'elements' in data:
            # A child with explicit elements replaces its parent's geometry,
            # but still inherits texture bindings.
            faces = self.explicit_cube(data['elements'])
            inherited = {}
            if 'parent' in data:
                _, inherited = self.model(resource(data['parent']), stack + (key,))
        elif 'parent' in data:
            faces, inherited = self.model(resource(data['parent']), stack + (key,))
        else:
            raise ValueError('Model has no supported cube geometry')
        textures = data.get('textures', {})
        if not isinstance(textures, dict):
            raise ValueError('Invalid texture bindings')
        result = faces, {**inherited, **textures}
        self.cache[key] = result
        return result

    @staticmethod
    def explicit_cube(elements):
        if not isinstance(elements, list) or len(elements) != 1 or not isinstance(elements[0], dict):
            raise ValueError('Only a single complete cube is supported')
        cube = elements[0]
        if cube.get('from') != [0, 0, 0] or cube.get('to') != [16, 16, 16] or 'rotation' in cube:
            raise ValueError('Partial or rotated geometry is not supported')
        faces = cube.get('faces')
        if not isinstance(faces, dict) or set(faces) != set(FACES):
            raise ValueError('A cube must have all six faces')
        result = {}
        for face, entry in faces.items():
            if (not isinstance(entry, dict) or entry.get('rotation', 0) != 0
                    or entry.get('uv', [0, 0, 16, 16]) != [0, 0, 16, 16]):
                raise ValueError('Custom or rotated face UVs are not supported')
            result[face] = entry.get('texture')
        return result

    @staticmethod
    def resolve_texture(value, bindings):
        seen = set()
        while isinstance(value, str) and value.startswith('#'):
            key = value[1:]
            if key in seen or key not in bindings:
                raise ValueError(f'Unresolved or cyclic texture variable: {value}')
            seen.add(key)
            value = bindings[key]
        return resource(value)

    def block(self, ns, name):
        resource(f'{ns}:block/{name}')
        state = self.locate(ns, 'blockstates', name)
        direct = self.locate(ns, 'models', 'block/' + name)
        if not state and not direct:
            return None
        variant = ''
        if state:
            data = self.read(state)
            variants = data.get('variants')
            if 'multipart' in data or not isinstance(variants, dict):
                raise ValueError('Multipart or invalid blockstate is not supported')
            model = None
            # Prefer an unrotated north-facing or default variant; other
            # unrotated variants are stable in lexical order.
            for variant in sorted(variants, key=lambda v: (v != 'facing=north', v != '', v)):
                options = variants[variant]
                if isinstance(options, dict):
                    options = [options]
                if not isinstance(options, list):
                    raise ValueError('Invalid model variant')
                model = next((o.get('model') for o in options if isinstance(o, dict)
                              and o.get('x', 0) == 0 and o.get('y', 0) == 0
                              and isinstance(o.get('model'), str)), None)
                if model:
                    break
            if not model:
                raise ValueError('No unrotated model variant for cube preview')
        else:
            model = f'{ns}:block/{name}'
        faces, bindings = self.model(resource(model))
        if faces is None:
            raise ValueError('Model has no supported cube geometry')
        refs = {face: self.resolve_texture(faces[face], bindings) for face in FACES}
        return BlockModel(ns, name, model, variant, refs, str((state or direct).relative_to(self.root)))
