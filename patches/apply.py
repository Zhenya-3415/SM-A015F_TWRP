#!/usr/bin/env python3
"""Local changes to bootable/recovery: version string, reboot menu, Russian strings, no ADB sideload."""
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

# 5. ADB Sideload is removed; an empty "Addons" button takes its place
def cut(s, start, end, repl=''):
    assert s.count(start) == 1, f'marker not unique: {start!r}'
    i = s.index(start)
    j = s.index(end, i)
    return s[:i] + repl + s[j:]

def theme(s):
    text = s.index('<text>{@adb_sideload_btn=ADB Sideload}</text>')
    i = s.rindex('<button', 0, text)
    j = s.index('</button>', text) + len('</button>')
    button = ('<button style="main_button">\n'
              '\t\t\t\t<placement x="%center_x%" y="%row2a_y%"/>\n'
              '\t\t\t\t<text>{@addons_btn=Addons}</text>\n'
              '\t\t\t</button>')
    s = s[:i] + button + s[j:]
    return cut(s, '<page name="sideload">', '<page name="fixcontexts">')
edit('gui/theme/common/portrait.xml', theme)

def action(s):
    s = cut(s, 'int GUIAction::adbsideload(', 'int GUIAction::openrecoveryscript(')
    s, n = re.subn(r'^.*(ADD_ACTION\(adbsideload|pid_t sideload_child_pid|"fuse_sideload\.h"|adb_install\.h).*\n', '', s, flags=re.M)
    assert n >= 5, n
    return s
edit('gui/action.cpp', action)
edit('gui/objects.hpp', lambda s: re.sub(r'^.*int adbsideload(cancel)?\(std::string arg\);\n', '', s, flags=re.M))

def ors(s):
    s = cut(s, '} else if (strcmp(command, "sideload") == 0) {', '} else if (strcmp(command, "fixperms")')
    s = cut(s, '\tif (sideload)\n', '\treturn ret_val;')
    s = s.replace(', sideload = 0;', ';')
    return re.sub(r'^.*("fuse_sideload\.h"|adb_install\.h").*\n', '', s, flags=re.M)
edit('openrecoveryscript.cpp', ors)
edit('orscmd/orscmd.cpp', lambda s: re.sub(r'^.*printf\("  sideload\\n"\);\n', '', s, flags=re.M))

# minadbd (the sideload daemon) is neither built nor packed
edit('twrpinstall/Android.bp', lambda s: re.sub(r'^\s*"adb_install\.cpp",\n', '', s, flags=re.M))
edit('Android.mk', lambda s: re.sub(r'^\s*minadbd \\\n', '', s.replace(' libminadbd_services', ''), flags=re.M))
edit('prebuilt/Android.mk', lambda s: re.sub(r'^.*(/system/bin/minadbd|/libminadbd\.so)\n', '', s, flags=re.M))

for lang, label in (('en', 'Addons'), ('ru', 'Аддоны')):
    edit(f'gui/theme/common/languages/{lang}.xml', lambda s: s.replace(
        '</resources>', f'\t<string name="addons_btn">{label}</string>\n\t</resources>'))

# 6. Addons menu (engine: /system/bin/addonctl in the device tree)
def btn(label, x, y, acts, style='main_button_half_height'):
    a = ''.join(f'<action function="{f}">{v}</action>' for f, v in acts)
    return f'<button style="{style}"><placement x="{x}" y="{y}"/><text>{label}</text><actions>{a}</actions></button>\n'

def nav(back):
    return ''.join(f'<action><touch key="{k}"/><action function="page">{p}</action></action>\n'
                   for k, p in (('back', back), ('home', 'main')))

def head(title, sub=''):
    return ('<template name="page"/>\n'
            f'<text style="text_l"><placement x="%col1_x_header%" y="%row3_header_y%"/><text>{title}</text></text>\n'
            f'<text style="text_m"><placement x="%col1_x_header%" y="%row4_header_y%"/><text>{sub}</text></text>\n')

def confirm(cmd, title, warn1, warn2, swipe):
    pairs = [('tw_back', 'addon_view'), ('tw_action', 'terminalcommand'), ('tw_action_param', cmd),
             ('tw_text1', title), ('tw_text2', warn1), ('tw_text3', warn2), ('tw_text4', ''),
             ('tw_action_text1', title), ('tw_action_text2', ''), ('tw_complete_text1', title),
             ('tw_has_action2', '0'), ('tw_has_cancel', '0'), ('tw_slider_text', swipe),
             ('tw_terminal_location', '/tmp')]
    return [('set', f'{k}={v}') for k, v in pairs] + [('page', 'confirm_action')]

def folder(label, path, x):
    return btn(label, x, '%row21a_y%', [('set', f'tw_addon_dir={path}'), ('page', 'addons')])

pages = '<page name="addons">\n' + head('{@addons_btn=Addons}', '%tw_addon_dir%') + '''
<fileselector>
<placement x="%indent%" y="%row2_y%" w="%content_width%" h="%fileselector_filemanager_height%"/>
<filter folders="0" files="1" extn=".zip"/>
<path name="tw_addon_dir" default="/sdcard/usr_addons"/>
<data name="tw_addon_zip"/>
<selection name="tw_addon_name"/>
</fileselector>
''' + folder('{@addon_internal=Internal}', '/sdcard/usr_addons', '%indent%') \
  + folder('{@addon_card=SD card}', '/external_sd/usr_addons', '%center_x%') \
  + btn('{@addon_format=Prepare card}', '%center_x%', '%row3_header_y%',
        [('set', 'tw_addon_stock_mb=1024'), ('page', 'addon_card')]) + '''
<action><condition var1="tw_addon_zip" op="modified"/><actions>
<action function="set">tw_terminal_location=/tmp</action>
<action function="terminalcommand">sh /system/bin/addonctl info '%tw_addon_zip%'</action>
<action function="page">addon_view</action>
</actions></action>
''' + nav('main') + '</page>\n'

pages += '<page name="addon_view">\n' + head('%tw_addon_name%') + '<template name="console"/>\n' \
  + btn('{@back_btn=Back}', '%indent%', '%row18a_y%', [('page', 'addons')]) \
  + btn('{@addon_install=Install}', '%center_x%', '%row18a_y%', confirm(
        "sh /system/bin/addonctl install '%tw_addon_zip%'", '{@addon_install=Install}',
        '{@addon_warn1=Third-party addon with full access.}',
        '{@addon_warn2=Undeclared changes cannot be undone.}', '{@addon_swipe=Swipe to Install}')) \
  + btn('{@addon_rollback=Roll back}', '%center_x%', '%row21a_y%', confirm(
        "sh /system/bin/addonctl rollback '%tw_addon_zip%'", '{@addon_rollback=Roll back}',
        '{@addon_lost1=Restore the saved partitions?}',
        '{@addon_lost2=Later changes to them will be lost.}', '{@addon_swipe_back=Swipe to Roll back}')) \
  + nav('addons') + '</page>\n'

pages += '<page name="addon_card">\n' + head('{@addon_format=Prepare card}') + '''
<text style="text_m_accent"><placement x="%center_x%" y="%row2_y%" placement="5"/><text>{@addon_erase=ALL files on the card will be erased!}</text></text>
<slidervalue><placement x="%indent%" y="%row5_y%" w="%content_width%"/><text>{@addon_size=Backup partition, MB:}</text><data variable="tw_addon_stock_mb" min="512" max="4096"/></slidervalue>
''' + btn('{@addon_next=Next}', '%center_x%', '%row18a_y%', confirm(
        'sh /system/bin/addonctl card %tw_addon_stock_mb%', '{@addon_format=Prepare card}',
        '{@addon_erase=ALL files on the card will be erased!}', '', '{@addon_swipe_erase=Swipe to erase}')) \
  + nav('addons') + '</page>\n'

def addons_ui(s):
    a = '<text>{@addons_btn=Addons}</text>\n'
    assert s.count(a) == 1
    s = s.replace(a, a + '<action function="page">addons</action>\n')
    return s.replace('<page name="fixcontexts">', pages + '<page name="fixcontexts">', 1)
edit('gui/theme/common/portrait.xml', addons_ui)

# the terminal action always reported success; use the command's exit status
edit('gui/action.cpp', lambda s: s.replace(
    '\t\t\tfclose(fp);\n\t\t}\n\t\tDataManager::SetValue("tw_operation_status", 0);',
    '\t\t\top_status = pclose(fp) == 0 ? 0 : 1;\n\t\t}\n\t\tDataManager::SetValue("tw_operation_status", op_status);').replace(
    '\t\tif (fp == NULL) {\n\t\t\tLOGERR("Error opening command to run (%s).\\n", strerror(errno));\n\t\t} else {',
    '\t\tif (fp == NULL) {\n\t\t\tLOGERR("Error opening command to run (%s).\\n", strerror(errno));\n\t\t\top_status = 1;\n\t\t} else {'))

ADDON_RU = {
 'addon_internal': 'Память', 'addon_card': 'Карта', 'addon_format': 'Разметка карты',
 'addon_install': 'Установить', 'addon_rollback': 'Откатить',
 'addon_warn1': 'Сторонний аддон с полными правами.', 'addon_warn2': 'Незаявленные изменения не откатить.',
 'addon_swipe': 'Свайп для установки', 'addon_lost1': 'Восстановить сохранённые разделы?',
 'addon_lost2': 'Более поздние изменения пропадут.', 'addon_swipe_back': 'Свайп для отката',
 'addon_erase': 'ВСЕ файлы на карте будут удалены!', 'addon_size': 'Раздел бэкапов, МБ:',
 'addon_next': 'Далее', 'addon_swipe_erase': 'Свайп для стирания',
}
def addon_strings(s):
    add = ''.join(f'\t<string name="{k}">{escape(v)}</string>\n' for k, v in ADDON_RU.items())
    return s.replace('</resources>', add + '\t</resources>')
edit('gui/theme/common/languages/ru.xml', addon_strings)
