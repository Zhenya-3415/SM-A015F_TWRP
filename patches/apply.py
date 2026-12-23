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
  + '''
<action><condition var1="tw_addon_zip" op="modified"/><actions><action function="addonselect"></action></actions></action>
''' + nav('main') + '</page>\n'

pages += '<page name="addon_view">\n' + head('%tw_addon_title%') + '<template name="console"/>\n' \
  + btn('{@back_btn=Back}', '%indent%', '%row18a_y%', [('page', 'addons')]) \
  + btn('{@addon_install=Install}', '%center_x%', '%row18a_y%', confirm(
        "sh /system/bin/addonctl install '%tw_addon_sel%'", '{@addon_install=Install}',
        '{@addon_warn1=Third-party addon with full access.}',
        '{@addon_warn2=Undeclared changes cannot be undone.}', '{@addon_swipe=Swipe to Install}')) \
  + btn('{@addon_rollback=Roll back}', '%center_x%', '%row21a_y%', confirm(
        "sh /system/bin/addonctl rollback '%tw_addon_sel%'", '{@addon_rollback=Roll back}',
        '{@addon_lost1=Restore the saved partitions?}',
        '{@addon_lost2=Later changes to them will be lost.}', '{@addon_swipe_back=Swipe to Roll back}')) \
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
 'addon_internal': 'Память', 'addon_card': 'Карта',
 'addon_install': 'Установить', 'addon_rollback': 'Откатить',
 'addon_warn1': 'Сторонний аддон с полными правами.', 'addon_warn2': 'Незаявленные изменения не откатить.',
 'addon_swipe': 'Свайп для установки', 'addon_lost1': 'Восстановить сохранённые разделы?',
 'addon_lost2': 'Более поздние изменения пропадут.', 'addon_swipe_back': 'Свайп для отката',
 'addon_erase': 'ВСЕ файлы на карте будут удалены!',
 'addon_stock': 'Использовать для бэкапов (аддоны)',
}
def addon_strings(s):
    add = ''.join(f'\t<string name="{k}">{escape(v)}</string>\n' for k, v in ADDON_RU.items())
    return s.replace('</resources>', add + '\t</resources>')
edit('gui/theme/common/languages/ru.xml', addon_strings)

# 7. Fixes after the first test on the phone
import glob, os
def sub1(old, new):
    def f(s):
        assert s.count(old) >= 1, old
        return s.replace(old, new, 1)
    return f

# addon selection: one synchronous action, no racing threaded chain
edit('gui/objects.hpp', sub1('int setlanguage(std::string arg);', 'int setlanguage(std::string arg);\n\tint addonselect(std::string arg);'))
edit('gui/action.cpp', sub1('ADD_ACTION(set);', 'ADD_ACTION(set);\n\t\tADD_ACTION(addonselect);'))
edit('gui/action.cpp', lambda s: s + r'''
int GUIAction::addonselect(std::string arg __unused)
{
	std::string zip = DataManager::GetStrValue("tw_addon_zip");
	if (zip.empty() || zip.find('\'') != std::string::npos)
		return 0;
	std::string name = zip.substr(zip.find_last_of('/') + 1);
	DataManager::SetValue("tw_addon_sel", zip);
	DataManager::SetValue("tw_addon_title", name.substr(0, name.size() - 4));
	DataManager::SetValue("tw_addon_zip", "");
	FILE* fp = popen(("sh /system/bin/addonctl info '" + zip + "' 2>&1").c_str(), "r");
	if (fp) {
		char line[512];
		while (fgets(line, sizeof(line), fp))
			gui_print("%s", line);
		pclose(fp);
	}
	gui_changePage("addon_view");
	return 0;
}
''')

# language: save the choice before the reload re-reads the settings file
edit('gui/action.cpp', sub1('PageManager::LoadLanguage(DataManager::GetStrValue("tw_language"));',
     'PageManager::LoadLanguage(DataManager::GetStrValue("tw_language"));\n\tDataManager::Flush();'))

# battery without the charging mark
edit('twrp.cpp', sub1('std::to_string(lastVal) + "%" + charging;', 'std::to_string(lastVal) + "%";'))

# status bar: a little lower, clock next to the temperature
edit('gui/theme/portrait_hdpi/ui.xml', sub1('name="row1_header_y" value="{statusicons_align}"', 'name="row1_header_y" value="38"'))

# Moscow has no daylight saving time
edit('gui/theme/common/portrait.xml', sub1('>SAUST-3;SAUDT<', '>MSK-3;<'))

# partition names are never translated
NAMES = {'system': 'System', 'system_image': 'System Image', 'vendor': 'Vendor', 'vendor_image': 'Vendor Image',
         'cache': 'Cache', 'boot': 'Boot', 'recovery': 'Recovery', 'data': 'Data', 'data_backup': 'Data',
         'internal': 'Internal Storage', 'sdcard': 'SDCard', 'microsd': 'MicroSD', 'usbotg': 'USB OTG',
         'sdext': 'SD-EXT', 'android_secure': 'Android Secure'}
def names(s):
    for k, v in NAMES.items():
        s = re.sub(rf'(<string name="{k}">)[^<]*(</string>)', rf'\g<1>{v}\g<2>', s)
    return s
for f in glob.glob(os.path.join(R, 'gui/theme/common/languages/*.xml')):
    edit(os.path.relpath(f, R), names)
edit('partitionmanager.cpp', lambda s: s.replace('"Data (excl. storage)"', '"Data"').replace('"Micro SDCard"', '"MicroSD"'))

# mount list order
edit('partitionmanager.cpp', sub1('\t} else if (ListType == "storage") {', '''		const char* order[] = {"/system_root", "/system", "/vendor", "/product", "/optics", "/prism",
			"/external_sd", "/cache", "/odm", "/efs", "/usb_otg", "/metadata", "/modem", "/firmware",
			"/keydata", "/keyrefuge"};
		auto rank = [&order](const PartitionList& p) {
			size_t n = sizeof(order) / sizeof(order[0]);
			for (size_t i = 0; i < n; i++)
				if (p.Mount_Point == order[i]) return i;
			return n;
		};
		std::stable_sort(Partition_List->begin(), Partition_List->end(),
			[&rank](const PartitionList& a, const PartitionList& b) { return rank(a) < rank(b); });
	} else if (ListType == "storage") {'''))
edit('partitionmanager.cpp', sub1('#include', '#include <algorithm>\n#include'))

# one Super entry (the one from twrp.flags has the real size)
edit('partitionmanager.cpp', lambda s: re.sub(r'if \(Get_Super_Status\(\)\)\s*\n\s*Setup_Super_Partition\(\);',
     'if (Get_Super_Status() && !Find_Partition_By_Path("/super"))\n\t\t\tSetup_Super_Partition();', s, count=1))

# /data backup includes internal storage, except TWRP's own backups
edit('partition.cpp', sub1('ExcludeAll(Mount_Point + "/media");', '''wipe_exclusions.add_absolute_dir(Mount_Point + "/media");
	backup_exclusions.add_absolute_dir(Mount_Point + "/media/TWRP");
	backup_exclusions.add_absolute_dir(Mount_Point + "/media/0/TWRP");'''))
edit('partition.cpp', sub1('backup_exclusions.add_absolute_dir("/data/media/" + (*iter).userId);', ''))

# TWRP App is removed
def noapp(s):
    s, n = re.subn(r'\s*<listitem name="\{@(reboot_install_app_hdr|uninstall_twrp_system_app)=.*?</listitem>', '', s, flags=re.S)
    assert n == 2, n
    i = s.index('<page name="installapp">')
    return s[:i] + s[s.index('</page>', i) + len('</page>'):]
edit('gui/theme/common/portrait.xml', noapp)

# SD card partitioning: the second partition can be reserved for addon backups
def sdpart(s):
    i = s.index('<page name="partsdcard">')
    j = s.index('</page>', i)
    page = s[i:j]
    off = '<condition var1="tw_sd_stock" var2="0"/>'
    for key in ('@part_sd_swap_sz', '%tw_swap_size%', 'tw_swap_size-64', 'tw_swap_size+64', 'tw_sdpart_file_system=ext3'):
        at = page.index(key)
        start = max(page.rfind('<text style', 0, at), page.rfind('<button style', 0, at))
        k = page.index('>', start) + 1
        page = page[:k] + off + page[k:]
    a = page.index('<slider>')
    b = page.index('</slider>', a) + len('</slider>')
    normal = page[a:b].replace('<slider>', '<slider>' + off, 1)
    sets = {'tw_back': 'partsdcard', 'tw_action': 'terminalcommand', 'tw_terminal_location': '/tmp',
            'tw_action_param': 'sh /system/bin/addonctl card %tw_sdext_size%', 'tw_has_action2': '0',
            'tw_action_text1': '{@partitioning_sd=Partitioning SD Card...}', 'tw_action_text2': '',
            'tw_complete_text1': '{@part_sd_complete=Partitioning Complete}'}
    stock = ('<slider><condition var1="tw_sd_stock" var2="1"/><text>{@swipe_part_sd=Swipe to Partition}</text><actions>'
             + ''.join(f'<action function="set">{k}={v}</action>' for k, v in sets.items())
             + '<action function="page">action_page</action></actions></slider>')
    box = ('<checkbox><placement x="%indent%" y="%row17_y%"/><text>{@addon_stock=Use for backups (addons)}</text>'
           '<data variable="tw_sd_stock"/></checkbox>\n'
           '<action><condition var1="tw_sd_stock" var2="1"/><actions>'
           '<action function="set">tw_swap_size=0</action><action function="set">tw_sdpart_file_system=ext4</action>'
           '<action function="set">tw_sdext_size=1024</action></actions></action>\n')
    page = page[:a] + box + normal + stock + page[b:]
    return s[:i] + page + s[j:]
edit('gui/theme/common/portrait.xml', sdpart)

ADDON_EN = {'addon_internal': 'Internal', 'addon_card': 'SD card', 'addon_install': 'Install',
            'addon_rollback': 'Roll back', 'addon_stock': 'Use for backups (addons)',
            'addon_warn1': 'Third-party addon with full access.', 'addon_warn2': 'Undeclared changes cannot be undone.',
            'addon_swipe': 'Swipe to Install', 'addon_lost1': 'Restore the saved partitions?',
            'addon_lost2': 'Later changes to them will be lost.', 'addon_swipe_back': 'Swipe to Roll back'}
edit('gui/theme/common/languages/en.xml', lambda s: s.replace('</resources>',
     ''.join(f'\t<string name="{k}">{escape(v)}</string>\n' for k, v in ADDON_EN.items()) + '\t</resources>'))
