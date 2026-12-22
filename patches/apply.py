#!/usr/bin/env python3
"""Local changes to bootable/recovery: version string, reboot menu, Russian strings."""
import re, sys
from xml.sax.saxutils import escape
R = sys.argv[1]

def edit(path, fn):
    p = f'{R}/{path}'
    old = open(p, encoding='utf8').read()
    new = fn(old)
    assert new != old, f'patch did not apply: {path}'
    open(p, 'w', encoding='utf8').write(new)

# 1. Version
def version(s):
    s = re.sub(r'(#define TW_MAIN_VERSION_STR\s+)"[^"]*"', r'\1"3.7.0_12 by Zhenya3415"', s)
    return re.sub(r'#define TW_VERSION_STR .*', '#define TW_VERSION_STR TW_MAIN_VERSION_STR', s)
edit('variables.h', version)

# 2. Reboot menu: list -> buttons like the main menu
def reboot(s):
    a = s.index('<page name="reboot">')
    i = s.index('<listbox', a)
    j = s.index('</listbox>', i) + len('</listbox>')
    items = dict((m.group(1), m.group(2)) for m in re.finditer(
        r'<listitem name="(\{@\w+=[^}]*\})">(.*?)</listitem>', s[i:j], re.S))
    order = ['rb_system_btn', 'rb_poweroff_btn', 'rb_recovery_btn', 'rb_download_btn',
             'fastboot_button', 'rb_bootloader_btn', 'rb_edl_btn']
    named = {re.match(r'\{@(\w+)', k).group(1): (k, v) for k, v in items.items()}
    assert set(order) == set(named), sorted(named)
    out = []
    for n, key in enumerate(order):
        label, body = named[key]
        x = '%indent%' if n % 2 == 0 else '%center_x%'
        y = ['%row2a_y%', '%row8_y%', '%row13a_y%', '%row18a_y%'][n // 2]
        out.append(f'<button style="main_button">\n<placement x="{x}" y="{y}"/>\n<text>{label}</text>{body}</button>')
    return s[:i] + '\n'.join(out) + s[j:]
edit('gui/theme/common/portrait.xml', reboot)

# 3. Russian
RU = {
 'system_image': 'Образ системы', 'vendor_image': 'Образ Vendor', 'cache': 'Кэш', 'data': 'Данные',
 'adopted_data': 'Данные карты', 'adopted_storage': 'Внутренняя карта', 'autostorage': 'Память',
 'auto_reflashtwrp_chk': 'Заново прошивать TWRP после установки прошивки',
 'repack_overwrite_warning': 'Если устройство было с root, он перезаписан и его нужно установить заново.',
 'reflash_twrp': 'Прошить текущий TWRP', 'reflash_twrp_confirm': 'Прошить текущий TWRP?',
 'reflashing_twrp': 'Прошивка TWRP...', 'reflash_twrp_complete': 'TWRP прошит',
 'copy_logcat': 'Logcat скопирован в {1}', 'include_logcat': 'Добавить Logcat',
 'data_media_fbe_msg': 'TWRP не создаёт /data/media на устройствах с FBE. Загрузите систему, чтобы создать /data/media',
 'unmap_super_devices': 'Отключить разделы Super', 'unmap_super_devices_confirm': 'Отключить все разделы Super?',
 'unmapping_super_devices': 'Отключение разделов Super...', 'unmap_super_devices_complete': 'Все разделы Super отключены',
 'remove_dynamic_groups_confirm': 'Отключить все разделы Super?', 'remove_dynamic_groups': 'Отключение разделов Super...',
 'remove_dynamic_groups_complete': 'Все разделы Super отключены',
 'mount_vab_partitions': 'Разделы в Super могут не монтироваться до перезагрузки recovery.',
 'merges_snapshots': 'Объединить снимки', 'merge_snapshots_confirm': 'Объединить снимки?',
 'merging_snapshots': 'Объединение снимков...', 'merging_snapshots_complete': 'Снимки объединены',
 'restore_pin_password': 'Восстановить при включённом PIN/пароле?', 'restore_pattern': 'Восстановить при включённом графическом ключе?',
 'restore_pin': 'Восстановить при включённом PIN?', 'continue_restore_encrypted': 'Продолжить восстановление?',
 'restore_with_pin_password1': 'Включён PIN/пароль', 'restore_with_pin_password2': 'Отключите PIN/пароль перед восстановлением',
 'restore_with_pin1': 'Включён PIN', 'restore_with_pin2': 'Отключите PIN перед восстановлением',
 'restore_with_pattern1': 'Включён графический ключ', 'restore_with_pattern2': 'Отключите графический ключ перед восстановлением',
 'reboot_after_restore': 'После первой загрузки Android рекомендуется перезагрузить его ещё раз.',
}
def russian(s):
    for k, v in RU.items():
        line = f'<string name="{k}">{escape(v)}</string>'
        s, n = re.subn(rf'<string name="{k}">.*?</string>', lambda m: line, s, flags=re.S)
        if not n:
            s = s.replace('</resources>', f'\t{line}\n\t</resources>')
    return s
edit('gui/theme/common/languages/ru.xml', russian)

# 4. Only English and Russian
import glob, os
removed = 0
for f in glob.glob(f'{R}/gui/theme/**/languages/*.xml', recursive=True):
    if os.path.basename(f) not in ('en.xml', 'ru.xml'):
        os.remove(f)
        removed += 1
assert removed, 'no extra languages found'

# 5. Empty "Addons" button in Advanced; the list below it moves down
def addons(s):
    a = s.index('<page name="advanced">')
    i = s.index('<listbox style="advanced_listbox">', a)
    j = s.index('/>', s.index('<placement', i)) + 2
    button = ('<button style="main_button">\n'
              '\t\t\t\t<placement x="%indent%" y="%row13a_y%"/>\n'
              '\t\t\t\t<text>{@addons_btn=Addons}</text>\n'
              '\t\t\t</button>\n\n\t\t\t')
    lst = s[i:j].replace('%row13a_y%', '%row18a_y%').replace('%listbox_advanced_height%', '380')
    assert lst != s[i:j]
    return s[:i] + button + lst + s[j:]
edit('gui/theme/common/portrait.xml', addons)

for lang, label in (('en', 'Addons'), ('ru', 'Аддоны')):
    edit(f'gui/theme/common/languages/{lang}.xml', lambda s: s.replace(
        '</resources>', f'\t<string name="addons_btn">{label}</string>\n\t</resources>'))
