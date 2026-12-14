from collections import Counter
from pathlib import Path
from zipfile import ZipFile
from PIL import Image
import io
import os

PREFIX = 'assets/minecraft/textures/'

def vanilla_entries(path):
    with ZipFile(path) as jar:
        return sorted(set(n[len(PREFIX):-4] for n in jar.namelist() if n.startswith((PREFIX+'block/', PREFIX+'item/')) and n.endswith('.png')))

def load_vanilla(path, name):
    with ZipFile(path) as jar:
        with Image.open(io.BytesIO(jar.read(PREFIX+name+'.png'))) as im:
            return im.convert('RGBA')

def palette(image, count=24):
    return [c for c,_ in Counter(c for c in image.convert('RGBA').getdata() if c[3]>0).most_common(count)]

def installed_jars():
    roots = [Path.home()/'.minecraft', Path.home()/'Library/Application Support/minecraft']
    if os.getenv('APPDATA'): roots.insert(0,Path(os.environ['APPDATA'])/'.minecraft')
    return sorted({p for r in roots for p in (r/'versions').glob('*/*.jar') if p.stem == p.parent.name}, reverse=True)
