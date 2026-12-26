# The "Night shift" look: rounded cards on an almost black ground and a choice of accent colours.
PALETTES = {                  # key: (accent, ru, en); the first one is the default
    'amber': ('#FFB020', 'Янтарная', 'Amber'),
    'blue': ('#3DADF2', 'Синяя', 'Blue'),
    'green': ('#3DD68C', 'Зелёная', 'Green'),
    'violet': ('#A78BFA', 'Фиолетовая', 'Violet'),
}
BACKGROUND = '#0E0F11'
CARD = '#191B1F'
DANGER = '#E5484D'
DIVIDER = '#2E3138'
# buttons that destroy data get a red icon
DANGEROUS = ('wipe_btn', 'advanced_wipe_btn', 'format_data_btn', 'wipe_enc_btn', 'del_backup_btn', 'fmx_delete')
# theme pictures that carry the old blue and follow the palette instead
TINTED = ['checkbox_true', 'radio_true']
# pictures of the theme that are drawn anew, rounded, once per palette
DRAWN = ['enter', 'fab_selectfolder', 'handle', 'progress_fill', 'slider_touch', 'slider_used']
MUTED = '#A7A59F'            # secondary text and file pictures
ANIMATION = 'indeterminate'   # frames indeterminate001..012
