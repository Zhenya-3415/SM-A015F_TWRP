#!/usr/bin/env python3
# Renders patches/icons.py to white PNGs: ic_* (beside the text) and icb_* (above it).
import os, runpy
from playwright.sync_api import sync_playwright

here = os.path.dirname(os.path.abspath(__file__))
icons = runpy.run_path(os.path.join(here, 'icons.py'))['ICONS']
out = os.path.join(here, 'files', 'theme')
os.makedirs(out, exist_ok=True)
with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page()
    for prefix, size in (('ic', 56), ('icb', 88)):
        page.set_viewport_size({'width': size, 'height': size})
        for name, path in icons.items():
            page.set_content(f'<body style="margin:0"><svg width="{size}" height="{size}" viewBox="0 0 24 24" '
                             f'fill="none" stroke="#fff" stroke-width="1.8" stroke-linecap="round" '
                             f'stroke-linejoin="round" style="display:block"><path d="{path}"/></svg>')
            page.screenshot(path=os.path.join(out, f'{prefix}_{name}.png'), omit_background=True)
    browser.close()
