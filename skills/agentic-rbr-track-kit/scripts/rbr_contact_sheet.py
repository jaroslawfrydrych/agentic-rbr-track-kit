"""Puts several pictures with captions on one sheet, for example a photo beside a render of the same place.
Usage: python scripts/rbr_contact_sheet.py OUT.jpg "FILE|caption[|x0,y0,x1,y1]" ... [--size 800x500] [--columns 2] [--each 15]
A FOLDER in place of FILE means all its pictures by name, FOLDER/PREFIX* only some (in quotes). --each: at most so many on a sheet, then OUT_0, OUT_1 ...
x0,y0,x1,y1: crop in fractions of the picture (0 to 1). Pictures are cut to the panel shape, never stretched."""
import argparse, glob, os, sys
from PIL import Image, ImageDraw, ImageFont, ImageOps

ap = argparse.ArgumentParser(); ap.add_argument('out'); ap.add_argument('panels', nargs='+'); ap.add_argument('--size', default='800x500'); ap.add_argument('--columns', type=int, default=2); ap.add_argument('--each', type=int); a = ap.parse_args()
try: W, H = map(int, a.size.lower().split('x'))
except ValueError: sys.exit('--size: need WIDTHxHEIGHT')
if a.columns < 1 or a.each is not None and a.each < 1: sys.exit('--columns, --each: at least 1')
if 'sources' in os.path.abspath(a.out).split(os.sep): sys.exit('do not write into sources/')
def pictures(p):
    if '|' in p or not (os.path.isdir(p) or '*' in p): return [p]
    f = sorted(x for x in glob.glob(os.path.join(p, '*') if os.path.isdir(p) else p) if x.lower().endswith(('.png', '.jpg', '.jpeg')))
    return f or sys.exit(f'no pictures in {p}')
panels = [x for p in a.panels for x in pictures(p)]; each = a.each or len(panels); stem, ext = os.path.splitext(a.out)
def draw_sheet(out, panels):
    C = min(a.columns, len(panels)); sheet = Image.new('RGB', (C*W, -(-len(panels)//C)*(H+28)), 'black'); font = ImageFont.load_default(18); draw = ImageDraw.Draw(sheet)
    for i, p in enumerate(panels):
        f, t, crop, *_ = p.split('|')+['', '']
        if not os.path.isfile(f): sys.exit(f'picture not found: {f}')
        im = ImageOps.exif_transpose(Image.open(f)).convert('RGB')
        if crop: k = [float(x) for x in crop.split(',')]; im = im.crop([round(v*im.size[j % 2]) for j, v in enumerate(k)])
        x, y = i % C*W, i//C*(H+28); draw.text((x+8, y+3), t or os.path.basename(f), fill='white', font=font); sheet.paste(ImageOps.fit(im, (W, H)), (x, y+28))
    sheet.save(out, quality=88) if out.lower().endswith(('.jpg', '.jpeg')) else sheet.save(out); print(out, sheet.size)
for i in range(0, len(panels), each): draw_sheet(a.out if each >= len(panels) else f'{stem}_{i//each}{ext}', panels[i:i+each])
