#!/usr/bin/env python3
"""Static cuts of the selectable fonts, from the variable fonts of Google Fonts (SIL OFL 1.1).

usage: make_fonts.py google-fonts-dir out-dir
"""
import sys
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from fontTools import subset

src, out = sys.argv[1], sys.argv[2]
WEIGHTS = {'light': 300, 'regular': 400, 'medium': 500, 'bold': 700}
FAMILIES = {
    'condensed': ('roboto/Roboto[wdth,wght].ttf', {'wdth': 75}),
    'roboto': ('roboto/Roboto[wdth,wght].ttf', {'wdth': 100}),
    'source': ('sourcesans3/SourceSans3[wght].ttf', {}),
}
# Latin, Greek, Cyrillic, punctuation, currency, arrows and the usual signs
RANGES = [(0x20, 0x7e), (0xa0, 0x24f), (0x370, 0x3ff), (0x400, 0x52f), (0x2000, 0x206f),
          (0x20a0, 0x20c0), (0x2100, 0x214f), (0x2190, 0x21ff), (0x2200, 0x22ff), (0x25a0, 0x25ff)]

for family, (path, axes) in FAMILIES.items():
    for weight, value in WEIGHTS.items():
        font = instantiateVariableFont(TTFont(f'{src}/{path}'), dict(axes, wght=value))
        options = subset.Options()
        options.hinting = False
        options.layout_features = ['kern', 'liga']
        cut = subset.Subsetter(options)
        cut.populate(unicodes=[c for a, b in RANGES for c in range(a, b + 1)])
        cut.subset(font)
        font.save(f'{out}/tw_{family}_{weight}.ttf')
