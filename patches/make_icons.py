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

# rounded controls: the swipe, the progress bar, the handle of the value sliders, Enter
def shapes(name, size, draw_on, scale=4):
    im = Image.new('RGBA', (size[0] * scale, size[1] * scale))
    d = ImageDraw.Draw(im)
    box = lambda b, r, fill: d.rounded_rectangle([v * scale for v in b], r * scale, fill=fill)
    line = lambda pts, fill, w: d.line([(x * scale, y * scale) for x, y in pts], fill=fill, width=w * scale, joint='curve')
    draw_on(box, line)
    im.resize(size, Image.LANCZOS).save(os.path.join(out, name + '.png'))

def card_size(source):
    return Image.open(os.path.join(images, source + '.png')).size

dark = look['BACKGROUND']
# rows that open something end in an arrow, not in the handle of a slider
shapes('list_arrow', (72, 96), lambda box, line: line([(28, 32), (44, 48), (28, 64)], look['MUTED'], 7))
shapes('slider', (936, 192), lambda box, line: box((0, 32, 936, 160), 64, look['CARD']))
shapes('progress_empty', card_size('progress_empty'), lambda box, line: box((0, 8, 1008, 56), 24, look['CARD']))
for name in ('tab_3', 'tab_4'):
    w, h = card_size(name)
    shapes(name, (w, h), lambda box, line, w=w, h=h: box((0, h // 2 - 36, w, h // 2 + 36), 24, look['CARD']))
for key, color in colors.items():
    rgb = tuple(int(color[i:i + 2], 16) for i in (1, 3, 5))
    # the part of the track already passed glows in the accent colour
    shapes(f'slider_used_{key}', (936, 192), lambda box, line: box((0, 32, 936, 160), 64, rgb + (70,)))

    def knob(box, line):
        box((8, 40, 280, 152), 56, color)
        for x in (104, 144):
            line([(x, 72), (x + 24, 96), (x, 120)], dark, 12)
    shapes(f'slider_touch_{key}', (288, 192), knob)
    shapes(f'progress_fill_{key}', (1008, 64), lambda box, line: box((0, 8, 1008, 56), 24, color))
    shapes(f'handle_{key}', (72, 108), lambda box, line: box((8, 18, 64, 90), 24, color))

    def enter(box, line):
        box((13, 13, 149, 148), 36, color)
        line([(56, 82), (74, 100), (108, 64)], dark, 10)
    shapes(f'enter_{key}', (162, 161), enter)

    def fab(box, line):
        box((24, 12, 192, 180), 48, color)
        line([(70, 98), (96, 124), (148, 70)], dark, 14)
    shapes(f'fab_selectfolder_{key}', (216, 192), fab)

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
