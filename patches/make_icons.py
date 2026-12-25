#!/usr/bin/env python3
# Renders the pictures of the theme into patches/files/theme/:
#   make_icons.py <path to an upstream TWRP checkout>
# Icons (ic_* beside the text, icb_* above it) and tinted copies of the blue pictures come
# in one variant per palette; the cards behind the buttons are the same for all of them.
import glob, os, runpy, shutil, sys
from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

here = os.path.dirname(os.path.abspath(__file__))
icons = runpy.run_path(os.path.join(here, 'icons.py'))['ICONS']
look = runpy.run_path(os.path.join(here, 'theme.py'))
out = os.path.join(here, 'files', 'theme')
shutil.rmtree(out, ignore_errors=True)
os.makedirs(out)
colors = {key: value[0] for key, value in look['PALETTES'].items()}

def card(name, size, box, border=None, scale=4):
    im = Image.new('RGBA', (size[0] * scale, size[1] * scale))
    ImageDraw.Draw(im).rounded_rectangle([v * scale for v in box], 36 * scale, fill=look['CARD'],
                                         outline=border, width=4 * scale if border else 0)
    im.resize(size, Image.LANCZOS).save(os.path.join(out, name + '.png'))

for suffix, border in (('', None), ('_danger', look['DANGER'])):
    card('main_button' + suffix, (504, 288), (36, 32, 468, 256), border)
    card('main_button_half_height' + suffix, (504, 192), (36, 32, 468, 160), border)
    card('main_button_half_height_full_width' + suffix, (1008, 192), (36, 32, 972, 160), border)
# the state of the phone: three rows, or four with an SD card, thin lines between them
for rows in (3, 4):
    height, scale = 16 + 64 * rows, 4
    im = Image.new('RGBA', (1008 * scale, height * scale))
    draw = ImageDraw.Draw(im)
    draw.rounded_rectangle([36 * scale, 0, 972 * scale, height * scale - 1], 36 * scale, fill=look['CARD'])
    for row in range(1, rows):
        y = (8 + 64 * row) * scale
        draw.rectangle([76 * scale, y - scale, 932 * scale, y + scale - 1], fill=look['DIVIDER'])
    im.resize((1008, height), Image.LANCZOS).save(os.path.join(out, f'status_card{rows}.png'))

images = os.path.join(sys.argv[1], 'gui', 'theme', 'portrait_hdpi', 'images')

def tint(source, target, color):
    accent = tuple(int(color[i:i + 2], 16) for i in (1, 3, 5))
    im = Image.open(source).convert('RGBA')
    px = im.load()
    for y in range(im.height):
        for x in range(im.width):
            r, g, b, a = px[x, y]
            if a and b - r > 40:
                k = min(1.0, b / 202)     # 202: the blue channel of #0090CA
                px[x, y] = tuple(int(c * k) for c in accent) + (a,)
    im.save(target)

frames = sorted(glob.glob(os.path.join(images, look['ANIMATION'] + '[0-9]*.png')))
for key, color in colors.items():
    for name in look['TINTED']:
        tint(os.path.join(images, name + '.png'), os.path.join(out, f'{name}_{key}.png'), color)
    for n, frame in enumerate(frames, 1):
        tint(frame, os.path.join(out, f"{look['ANIMATION']}_{key}{n:03d}.png"), color)

with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page()
    for prefix, size in (('ic', 56), ('icb', 88)):
        page.set_viewport_size({'width': size, 'height': size})
        for name, path in icons.items():
            for key, color in list(colors.items()) + [('red', look['DANGER'])]:
                page.set_content(f'<body style="margin:0"><svg width="{size}" height="{size}" viewBox="0 0 24 24" '
                                 f'fill="none" stroke="{color}" stroke-width="1.8" stroke-linecap="round" '
                                 f'stroke-linejoin="round" style="display:block"><path d="{path}"/></svg>')
                page.screenshot(path=os.path.join(out, f'{prefix}_{name}_{key}.png'), omit_background=True)
    browser.close()
