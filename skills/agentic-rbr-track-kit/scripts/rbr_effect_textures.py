"""Textures for rbr_effects.py, drawn here from nothing: feather flag (256 x 1024) and striped hand flag (512 x 256).
Usage: rbr_effect_textures.py flag LOGO.png OUT.png [--cloth 20,20,22] [--print 235,235,232]     LOGO: dark print on light cloth (like banner_*.png) or any shape on transparency
       rbr_effect_textures.py bands OUT.png 233,232,231 212,33,61     horizontal stripes from top to bottom for rbr_effects.hand_flag, the stick at the left edge (this one: flag_poland.png)
Put your own flag at model/textures/flag_NAME.png of the project: rbr_effects.feather_flag('NAME', ...) takes it from there."""
import argparse
import numpy as np
from PIL import Image

rgb = lambda s: np.array([float(x) for x in s.split(',')])


def folds(w, h, sleeve=14):
    u, v = np.meshgrid(np.arange(w)/256, np.arange(h)/1024); f = 1+.05*np.sin(9*u+5*v)+.03*np.sin(23*u-11*v); f[:, :sleeve] *= .8   # soft folds, pole sleeve
    return f[..., None]


def bands(colors, w=512, h=256):
    return Image.fromarray(np.uint8(np.clip(np.array(colors)[np.arange(h)*len(colors)//h][:, None]*folds(w, h), 0, 255)))


def flag(logo, cloth, ink):
    im = Image.open(logo).convert('RGBA'); a = np.asarray(im).astype(float); b = max(2, im.width//34)   # skip the hem and the eyelets of a banner
    m = a[..., 3]/255 if a[..., 3].min() < 128 else np.clip((120-a[..., :3].mean(-1))/60, 0, 1)
    m[:b] = m[-b:] = 0; m[:, :b] = m[:, -b:] = 0; y, x = np.nonzero(m > .5)
    if not len(y): raise SystemExit(f'{logo}: no dark print or transparent background found')
    p = Image.fromarray(np.uint8(255*m[y.min():y.max()+1, x.min():x.max()+1])); W, H = 256, 1024
    p = p.rotate(90, expand=True)   # reads upwards
    k = min(150/p.width, 680/p.height); p = p.resize((round(p.width*k), round(p.height*k)), Image.LANCZOS)
    mask = Image.new('L', (W, H)); mask.paste(p, ((W-p.width)//2+8, 560-p.height//2)); m = np.asarray(mask)[..., None]/255.
    return Image.fromarray(np.uint8(np.clip((cloth*(1-m)+ink*m)*folds(W, H), 0, 255)))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); q = p.add_subparsers(dest='what', required=True)
    f = q.add_parser('flag'); f.add_argument('logo'); f.add_argument('out'); f.add_argument('--cloth', default='20,20,22'); f.add_argument('--print', default='235,235,232')
    b = q.add_parser('bands'); b.add_argument('out'); b.add_argument('colors', nargs='+')
    a = p.parse_args()
    {'flag': lambda: flag(a.logo, rgb(a.cloth), rgb(getattr(a, 'print'))), 'bands': lambda: bands([rgb(c) for c in a.colors])}[a.what]().save(a.out); print(a.out)
