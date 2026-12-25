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

card('main_button', (504, 288), (36, 32, 468, 256))
card('main_button_half_height', (504, 192), (36, 32, 468, 160))
card('main_button_half_height_full_width', (1008, 192), (36, 32, 972, 160))
# the state of the phone: two rows of blocks, the lower one split only when there is an SD card
for name, split in (('status_card1', False), ('status_card2', True)):
    scale = 4
    im = Image.new('RGBA', (1008 * scale, 272 * scale))
    draw = ImageDraw.Draw(im)
    draw.rounded_rectangle([36 * scale, 0, 972 * scale, 272 * scale - 1], 36 * scale, fill=look['CARD'])
    lines = [(76, 135, 932, 137), (503, 24, 505, 112)] + ([(503, 160, 505, 248)] if split else [])
    for x1, y1, x2, y2 in lines:
        draw.rectangle([x1 * scale, y1 * scale, x2 * scale - 1, y2 * scale - 1], fill=look['DIVIDER'])
    im.resize((1008, 272), Image.LANCZOS).save(os.path.join(out, name + '.png'))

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

# the sort buttons of the file lists become cards, folders take the accent, files are grey
def paint(source, target, color):
    im = Image.open(os.path.join(images, source + '.png')).convert('RGBA')
    flat = Image.new('RGBA', im.size, color)
    flat.putalpha(im.getchannel('A'))
    flat.save(os.path.join(out, target + '.png'))

paint('tab_3', 'tab_3', look['CARD'])
paint('file', 'file', look['MUTED'])
for key, color in colors.items():
    paint('folder', f'folder_{key}', color)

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
