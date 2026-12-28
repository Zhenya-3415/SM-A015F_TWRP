#!/usr/bin/env python3
"""Local changes to bootable/recovery: version string, reboot menu, Russian strings and more."""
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
    s = re.sub(r'(#define TW_MAIN_VERSION_STR\s+)"[^"]*"', r'\1"3.7.1_12 by Zhenya3415"', s)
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

# 5. "Addons" takes the second place on the Advanced page; ADB Sideload becomes
# a wide button under the four, and the list below moves down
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
              '\t\t\t</button>\n'
              '\t\t\t<button style="main_button_half_height_full_width">\n'
              '\t\t\t\t<condition var1="tw_has_data_media" var2="1"/>\n'
              '\t\t\t\t<placement x="%indent%" y="%row13a_y%"/>\n'
              '\t\t\t\t<text>{@adb_sideload_btn=ADB Sideload}</text>\n'
              '\t\t\t\t<action function="page">sideload</action>\n'
              '\t\t\t</button>')
    s = s[:i] + button + s[j:]
    old = '<placement x="%indent%" y="%row13a_y%" w="%content_width%" h="%listbox_advanced_height%"/>'
    assert s.count(old) == 1
    return s.replace(old, '<placement x="%indent%" y="%row17_y%" w="%content_width%" h="476"/>')
edit('gui/theme/common/portrait.xml', theme)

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
<path name="tw_addon_dir" default="/external_sd/usr_addons"/>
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
 'addon_internal': 'Внутреннее хранилище', 'addon_card': 'SD-карта',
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
edit('gui/theme/portrait_hdpi/ui.xml', sub1('name="row1_header_y" value="{statusicons_align}"', 'name="row1_header_y" value="20"'))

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

ADDON_EN = {'addon_internal': 'Internal storage', 'addon_card': 'SD card', 'addon_install': 'Install',
            'addon_rollback': 'Roll back', 'addon_stock': 'Use for backups (addons)',
            'addon_warn1': 'Third-party addon with full access.', 'addon_warn2': 'Undeclared changes cannot be undone.',
            'addon_swipe': 'Swipe to Install', 'addon_lost1': 'Restore the saved partitions?',
            'addon_lost2': 'Later changes to them will be lost.', 'addon_swipe_back': 'Swipe to Roll back'}
edit('gui/theme/common/languages/en.xml', lambda s: s.replace('</resources>',
     ''.join(f'\t<string name="{k}">{escape(v)}</string>\n' for k, v in ADDON_EN.items()) + '\t</resources>'))

# 8. Time zones: current DST rules for every region (POSIX signs are inverted)
US, EU = ',M3.2.0,M11.1.0', ',M3.5.0,M10.5.0/3'
ZONES = [  # value "standard;dst", English, Russian
 ('SST11;', 'UTC-11 Pago Pago', 'UTC-11 Паго-Паго'),
 ('HST10;', 'UTC-10 Hawaii', 'UTC-10 Гавайи'),
 ('AKST9;AKDT' + US, 'UTC-9 Alaska', 'UTC-9 Аляска'),
 ('PST8;PDT' + US, 'UTC-8 Los Angeles', 'UTC-8 Лос-Анджелес'),
 ('MST7;MDT' + US, 'UTC-7 Denver', 'UTC-7 Денвер'),
 ('MST7;', 'UTC-7 Phoenix', 'UTC-7 Финикс'),
 ('CST6;CDT' + US, 'UTC-6 Chicago', 'UTC-6 Чикаго'),
 ('CST6;', 'UTC-6 Mexico City', 'UTC-6 Мехико'),
 ('EST5;EDT' + US, 'UTC-5 New York', 'UTC-5 Нью-Йорк'),
 ('PET5;', 'UTC-5 Bogota, Lima', 'UTC-5 Богота, Лима'),
 ('AST4;ADT' + US, 'UTC-4 Halifax', 'UTC-4 Галифакс'),
 ('CLT4;CLST,M9.1.6/24,M4.1.6/24', 'UTC-4 Santiago', 'UTC-4 Сантьяго'),
 ('VET4;', 'UTC-4 Caracas', 'UTC-4 Каракас'),
 ('NST3:30;NDT' + US, 'UTC-3:30 Newfoundland', 'UTC-3:30 Ньюфаундленд'),
 ('BRT3;', 'UTC-3 Brazil, Argentina', 'UTC-3 Бразилия, Аргентина'),
 ('FNT2;', 'UTC-2 South Georgia', 'UTC-2 Южная Георгия'),
 ('AZOT1;AZOST,M3.5.0/0,M10.5.0/1', 'UTC-1 Azores', 'UTC-1 Азоры'),
 ('CVT1;', 'UTC-1 Cape Verde', 'UTC-1 Кабо-Верде'),
 ('GMT0;BST,M3.5.0/1,M10.5.0', 'UTC+0 London, Lisbon', 'UTC+0 Лондон, Лиссабон'),
 ('UTC0;', 'UTC+0 Reykjavik', 'UTC+0 Рейкьявик'),
 ('CET-1;CEST' + EU, 'UTC+1 Amsterdam, Berlin, Paris', 'UTC+1 Амстердам, Берлин, Париж'),
 ('WAT-1;', 'UTC+1 Lagos', 'UTC+1 Лагос'),
 ('EET-2;EEST,M3.5.0/3,M10.5.0/4', 'UTC+2 Athens, Kyiv', 'UTC+2 Афины, Киев'),
 ('EET-2;EEST,M4.5.5/0,M10.5.4/24', 'UTC+2 Cairo', 'UTC+2 Каир'),
 ('IST-2;IDT,M3.4.4/26,M10.5.0', 'UTC+2 Jerusalem', 'UTC+2 Иерусалим'),
 ('SAST-2;', 'UTC+2 Kaliningrad, South Africa', 'UTC+2 Калининград, ЮАР'),
 ('MSK-3;', 'UTC+3 Moscow, Minsk, Istanbul', 'UTC+3 Москва, Минск, Стамбул'),
 ('IRST-3:30;', 'UTC+3:30 Tehran', 'UTC+3:30 Тегеран'),
 ('GST-4;', 'UTC+4 Samara, Dubai, Tbilisi', 'UTC+4 Самара, Дубай, Тбилиси'),
 ('AFT-4:30;', 'UTC+4:30 Kabul', 'UTC+4:30 Кабул'),
 ('PKT-5;', 'UTC+5 Yekaterinburg, Astana', 'UTC+5 Екатеринбург, Астана'),
 ('IST-5:30;', 'UTC+5:30 India', 'UTC+5:30 Индия'),
 ('NPT-5:45;', 'UTC+5:45 Nepal', 'UTC+5:45 Непал'),
 ('OMST-6;', 'UTC+6 Omsk, Bishkek, Dhaka', 'UTC+6 Омск, Бишкек, Дакка'),
 ('MMT-6:30;', 'UTC+6:30 Yangon', 'UTC+6:30 Янгон'),
 ('ICT-7;', 'UTC+7 Krasnoyarsk, Bangkok', 'UTC+7 Красноярск, Бангкок'),
 ('HKT-8;', 'UTC+8 Irkutsk, Beijing', 'UTC+8 Иркутск, Пекин'),
 ('JST-9;', 'UTC+9 Yakutsk, Tokyo, Seoul', 'UTC+9 Якутск, Токио, Сеул'),
 ('ACST-9:30;', 'UTC+9:30 Darwin', 'UTC+9:30 Дарвин'),
 ('ACST-9:30;ACDT,M10.1.0,M4.1.0/3', 'UTC+9:30 Adelaide', 'UTC+9:30 Аделаида'),
 ('AEST-10;', 'UTC+10 Vladivostok, Brisbane', 'UTC+10 Владивосток, Брисбен'),
 ('AEST-10;AEDT,M10.1.0,M4.1.0/3', 'UTC+10 Sydney', 'UTC+10 Сидней'),
 ('SBT-11;', 'UTC+11 Magadan, Solomons', 'UTC+11 Магадан, Соломоновы о-ва'),
 ('NZST-12;NZDT,M9.5.0,M4.1.0/3', 'UTC+12 Auckland', 'UTC+12 Окленд'),
 ('FJT-12;', 'UTC+12 Kamchatka, Fiji', 'UTC+12 Камчатка, Фиджи'),
 ('WSST-13;', 'UTC+13 Samoa', 'UTC+13 Самоа'),
]
def zones(s):
    i = s.index('<data name="tw_time_zone_guisel"/>')
    i = s.index('<listitem', i)
    j = s.index('</listbox>', i)
    items = ''.join(f'<listitem name="{{@tz{n}={escape(en)}}}">{v}</listitem>\n' for n, (v, en, ru) in enumerate(ZONES))
    return s[:i] + items + s[j:]
edit('gui/theme/common/portrait.xml', zones)
for lang, col in (('en', 1), ('ru', 2)):
    edit(f'gui/theme/common/languages/{lang}.xml', lambda s: s.replace('</resources>',
         ''.join(f'\t<string name="tz{n}">{escape(z[col])}</string>\n' for n, z in enumerate(ZONES)) + '\t</resources>'))

# 9. Addon description on its own screen instead of the console
ROWS = 18
edit('gui/action.cpp', sub1('''		char line[512];
		while (fgets(line, sizeof(line), fp))
			gui_print("%s", line);
		pclose(fp);
	}''', '''		char line[2048];
		while (fgets(line, sizeof(line), fp)) {
			std::string text(line);
			while (!text.empty() && text[text.size() - 1] == '\\n')
				text.erase(text.size() - 1);
			if (text.compare(0, 3, "---") == 0)
				continue;
			// wrap to 38 characters, counting UTF-8 characters rather than bytes
			do {
				size_t pos = 0, chars = 0, space = 0;
				while (pos < text.size() && chars < 38) {
					if (text[pos] == ' ') space = pos;
					pos++;
					while (pos < text.size() && (text[pos] & 0xC0) == 0x80) pos++;
					chars++;
				}
				size_t cut = pos < text.size() && space ? space : pos;
				if (row < 18)
					DataManager::SetValue("tw_addon_d" + std::to_string(row++), text.substr(0, cut));
				text.erase(0, cut < text.size() && text[cut] == ' ' ? cut + 1 : cut);
			} while (!text.empty());
		}
		pclose(fp);
	}
	while (row < 18)
		DataManager::SetValue("tw_addon_d" + std::to_string(row++), "");'''))
edit('gui/action.cpp', sub1('FILE* fp = popen(("sh /system/bin/addonctl info', 'int row = 0;\n\tFILE* fp = popen(("sh /system/bin/addonctl info'))
def description(s):
    i = s.index('<page name="addon_view">')
    k = s.index('<template name="console"/>', i)
    rows = ''.join(f'<text style="text_m"><placement x="%indent%" y="{330 + n * 52}"/><text>%tw_addon_d{n}%</text></text>\n'
                   for n in range(ROWS))
    return s[:k] + rows + s[k + len('<template name="console"/>'):]
edit('gui/theme/common/portrait.xml', description)

# 10. Card: choose the file system of the first partition
def sdpart2(s):
    i = s.index('<page name="partsdcard">')
    j = s.index('</page>', i)
    page = s[i:j]
    page = page.replace('tw_action_param=sh /system/bin/addonctl card %tw_sdext_size%',
                        'tw_action_param=sh /system/bin/addonctl card %tw_sdext_size% %tw_sd_p1_fs%')
    at = page.index('{@part_sd_ext_sz=')
    a = page.rfind('<text style', 0, at)
    b = page.index('</text>', page.index('</text>', at) + 1) + 7
    label = page[a:b]
    k = label.index('>') + 1
    other = label[:k].replace('text_m_accent', 'text_m_accent') + '<condition var1="tw_sd_stock" var2="1"/>' \
        + re.sub(r'<text>\{@part_sd_ext_sz=[^}]*\}</text>', '<text>{@addon_size=Backup partition size, MB:}</text>', label[k:])
    page = page[:a] + label[:k] + '<condition var1="tw_sd_stock" var2="0"/>' + label[k:] + other + page[b:]
    ui = ('<text style="text_m_accent"><placement x="%indent%" y="%row2_y%"/><text>{@addon_p1=Files partition:} %tw_sd_p1_fs%</text></text>\n'
          + btn('FAT32', '%indent%', '%row3_y%', [('set', 'tw_sd_p1_fs=vfat')], 'button_quarter_width')
          + btn('exFAT', '%btn4_col4_x%', '%row3_y%', [('set', 'tw_sd_p1_fs=exfat')], 'button_quarter_width')
          )
    for key in ('@part_sd_lose', '@part_sd_undo'):
        at = page.index(key)
        st = page.rfind('<text style', 0, at)
        en = page.index('</text>', page.index('</text>', at) + 1) + 7
        warn = page[st:en].replace('%row2_y%', '%row18_y%').replace('%row3_y%', '%row19_y%')
        page = page[:st] + page[en:] + warn
    return s[:i] + page + ui + s[j:]
edit('gui/theme/common/portrait.xml', sdpart2)
edit('partitionmanager.cpp', sub1('Command = "mkfs.fat " + format_device + "1";',
     'Command = (DataManager::GetStrValue("tw_sd_p1_fs") == "exfat" ? "mkexfatfs " : "mkfs.fat ") + format_device + "1";'))

# 11. Change file system: ext4, FAT32, exFAT, F2FS only
def fsonly(s):
    for name in ('EXT2', 'EXT3'):
        pat = re.compile(r'\s*<button style="main_button_half_height">(?:(?!</button>).)*?<text>%s</text>(?:(?!</button>).)*?tw_action=changefilesystem(?:(?!</button>).)*?</button>' % name, re.S)
        s, n = pat.subn('', s)
        assert n == 1, (name, n)
    return s.replace('<text>FAT</text>', '<text>FAT32</text>')
edit('gui/theme/common/portrait.xml', fsonly)

# 12. Safety options are fixed: digests and free space checks always on, never reboot by itself
def fixed(s):
    for v in ('TW_DISABLE_FREE_SPACE_VAR', 'TW_SKIP_DIGEST_CHECK_VAR', 'TW_SKIP_DIGEST_GENERATE_VAR'):
        s, n = re.subn(r'mPersist\.SetValue\(%s, "0"\);' % v, 'mConst.SetValue(%s, "0");' % v, s)
        assert n == 1, v
    return s.replace('mConst.SetValue(TW_DISABLE_FREE_SPACE_VAR, "0");',
                     'mConst.SetValue(TW_DISABLE_FREE_SPACE_VAR, "0");\n\tmConst.SetValue(TW_INSTALL_REBOOT_VAR, "0");')
edit('data.cpp', fixed)
def nooptions(s):
    total = 0
    for tag in ('checkbox', 'listitem'):
        pat = re.compile(r'[ \t]*<%s\b[^>]*>(?:(?!</%s>).)*?<data variable="(?:tw_install_reboot|tw_disable_free_space|tw_skip_digest_generate|tw_skip_digest_check)"/>(?:(?!</%s>).)*?</%s>\n' % ((tag,) * 4), re.S)
        s, n = pat.subn('', s)
        total += n
    assert total >= 7, total
    return s
edit('gui/theme/common/portrait.xml', nooptions)

# 13. Reload theme asks first
def reload_confirm(s):
    a = '<action function="reload"/>\n\t\t\t\t</listitem>'
    assert s.count(a) == 1
    s = s.replace(a, '<action function="page">reload_confirm</action>\n\t\t\t\t</listitem>')
    notes = ''.join(f'<text style="text_m"><placement x="%indent%" y="%row{r}_y%"/><text>{{@reload_note{n}}}</text></text>\n'
                    for n, r in ((1, 5), (2, 7), (3, 8), (4, 10)))
    page = ('<page name="reload_confirm">\n' + head('{@reload_theme_btn=Reload Theme}') + notes
            + '<slider><text>{@swipe_to_confirm=Swipe to Confirm}</text><action function="reload"/></slider>\n'
            + nav('advanced') + '</page>\n')
    return s.replace('<page name="fixcontexts">', page + '<page name="fixcontexts">', 1)
edit('gui/theme/common/portrait.xml', reload_confirm)

# 14. File manager: two columns of actions. Done in C++, so file names never pass through a shell
FM_CPP = r'''
static int fm_run(const std::vector<std::string>& args)
{
	std::vector<char*> argv;
	for (size_t i = 0; i < args.size(); i++)
		argv.push_back(const_cast<char*>(args[i].c_str()));
	argv.push_back(NULL);
	pid_t pid = fork();
	if (pid == 0) {
		execvp(argv[0], argv.data());
		_exit(127);
	}
	int status = 0;
	if (pid < 0 || waitpid(pid, &status, 0) < 0)
		return 1;
	return (WIFEXITED(status) && WEXITSTATUS(status) == 0) ? 0 : 1;
}

static bool fm_isdir(const std::string& p)
{
	struct stat st;
	return lstat(p.c_str(), &st) == 0 && S_ISDIR(st.st_mode);
}

static int fm_chmod(const std::string& path, mode_t mode, bool dirs, bool files, bool top)
{
	struct stat st;
	if (lstat(path.c_str(), &st) != 0 || S_ISLNK(st.st_mode))
		return top ? 1 : 0;
	int err = 0;
	if (S_ISDIR(st.st_mode) && (dirs || files)) {
		DIR* d = opendir(path.c_str());
		if (!d)
			return 1;
		while (dirent* e = readdir(d)) {
			std::string n = e->d_name;
			if (n != "." && n != "..")
				err |= fm_chmod(path + "/" + n, mode, dirs, files, false);
		}
		closedir(d);
	}
	if (top || (S_ISDIR(st.st_mode) ? dirs : files))
		err |= chmod(path.c_str(), mode) != 0;
	return err;
}

static void fm_search(const std::string& dir, const std::string& query, int depth, int& found,
		std::vector<std::pair<std::string, std::string>>& trail, size_t& shown)
{
	DIR* d = opendir(dir.c_str());
	if (!d)
		return;
	while (dirent* e = readdir(d)) {
		std::string n = e->d_name;
		if (n == "." || n == ".." || found >= 200)
			continue;
		std::string full = (dir == "/" ? "" : dir) + "/" + n;
		if (full == "/proc" || full == "/sys" || full == "/dev")
			continue;
		bool isdir = fm_isdir(full);
		std::string low = n;
		for (size_t i = 0; i < low.size(); i++)
			low[i] = tolower(low[i]);
		bool match = low.find(query) != std::string::npos;
		if (match) {
			for (; shown < trail.size(); shown++)
				FmTree_Add(shown, trail[shown].first, trail[shown].second, true);
			struct stat info;
			unsigned long long size = !isdir && lstat(full.c_str(), &info) == 0 ? info.st_size : 0;
			FmTree_Add(trail.size(), n, full, isdir, size);
			found++;
		}
		if (isdir && depth < 12) {
			trail.push_back({n, full});
			if (match)
				shown = trail.size();
			fm_search(full, query, depth + 1, found, trail, shown);
			trail.pop_back();
			if (shown > trail.size())
				shown = trail.size();
		}
	}
	closedir(d);
}

int GUIAction::fmperms(std::string arg __unused)
{
	std::string path = DataManager::GetStrValue("tw_filename1");
	struct stat st;
	if (stat(path.c_str(), &st) != 0)
		return 0;
	const char* names[9] = {"ur", "uw", "ux", "gr", "gw", "gx", "or", "ow", "ox"};
	for (int i = 0; i < 9; i++)
		DataManager::SetValue(std::string("tw_perm_") + names[i], (st.st_mode & (0400 >> i)) ? 1 : 0);
	char now[8];
	snprintf(now, sizeof(now), "%o", st.st_mode & 07777);
	DataManager::SetValue("tw_perm_now", now);
	DataManager::SetValue("tw_perm_oct", "");
	DataManager::SetValue("tw_perm_dirs", 0);
	DataManager::SetValue("tw_perm_files", 0);
	gui_changePage("fm_perms");
	return 0;
}

int GUIAction::fm(std::string arg)
{
	operation_start("File manager");
	std::string path = DataManager::GetStrValue("tw_filename1");
	std::string dir = DataManager::GetStrValue("tw_file_location1");
	std::string target = fm_isdir(path) ? path : dir;
	std::string name = DataManager::GetStrValue("tw_fm_name");
	bool badname = name.empty() || name == "." || name == ".." || name.find('/') != std::string::npos;
	// "/" and the folders directly in it are mount points: never removed or changed as a whole
	bool root = path.empty() || path.find_last_of('/') == 0;
	int status = 1;
	struct stat st;

	if (arg == "delete") {
		if (root)
			gui_print("Корневые папки удалять нельзя\n");
		else
			status = fm_run({"rm", "-rf", "--", path});
	} else if (arg == "paste") {
		std::string from = DataManager::GetStrValue("tw_fm_clip");
		std::string to = (target == "/" ? "" : target) + "/" + from.substr(from.find_last_of('/') + 1);
		if (from.empty() || lstat(from.c_str(), &st) != 0)
			gui_print("Сначала нажмите Копировать\n");
		else if (lstat(to.c_str(), &st) == 0)
			gui_print("Уже существует, ничего не перезаписано: %s\n", to.c_str());
		else if ((target + "/").compare(0, from.size() + 1, from + "/") == 0)
			gui_print("Нельзя вставить папку в саму себя\n");
		else
			status = fm_run({"cp", "-a", "--", from, to});
	} else if (arg == "rename") {
		std::string to = path.substr(0, path.find_last_of('/') + 1) + name;
		if (badname || root)
			gui_print("Такое имя или объект переименовать нельзя\n");
		else if (lstat(to.c_str(), &st) == 0)
			gui_print("Уже существует: %s\n", to.c_str());
		else
			status = rename(path.c_str(), to.c_str()) != 0;
	} else if (arg == "mkfile" || arg == "mkdir") {
		std::string to = (target == "/" ? "" : target) + "/" + name;
		if (badname)
			gui_print("Недопустимое имя\n");
		else if (arg == "mkdir")
			status = mkdir(to.c_str(), 0755) != 0;
		else {
			int fd = open(to.c_str(), O_CREAT | O_EXCL | O_WRONLY, 0644);
			status = fd < 0;
			if (fd >= 0)
				close(fd);
		}
	} else if (arg == "chmod") {
		std::string oct = DataManager::GetStrValue("tw_perm_oct");
		const char* names[9] = {"ur", "uw", "ux", "gr", "gw", "gx", "or", "ow", "ox"};
		mode_t mode = 0;
		if (oct.empty()) {
			for (int i = 0; i < 9; i++)
				if (DataManager::GetIntValue(std::string("tw_perm_") + names[i]))
					mode |= 0400 >> i;
		} else {
			mode = strtol(oct.c_str(), NULL, 8);
		}
		bool dirs = DataManager::GetIntValue("tw_perm_dirs"), files = DataManager::GetIntValue("tw_perm_files");
		if (!oct.empty() && (oct.size() < 3 || oct.size() > 4 || oct.find_first_not_of("01234567") != std::string::npos))
			gui_print("Нужно 3 или 4 цифры от 0 до 7\n");
		else if (path == "/" || (root && (dirs || files)))
			gui_print("Для корневых папок это запрещено\n");
		else
			status = fm_chmod(path, mode, dirs, files, true);
	} else if (arg == "search") {
		std::string query = name;
		for (size_t i = 0; i < query.size(); i++)
			query[i] = tolower(query[i]);
		if (!query.empty()) {
			int found = 0;
			size_t shown = 0;
			std::vector<std::pair<std::string, std::string>> trail;
			FmTree_Clear();
			fm_search(target, query, 0, found, trail, shown);
			FmTree_Sort();
			int dirs = 0, files = 0;
			FmTree_Count(dirs, files);
			DataManager::SetValue("tw_fm_root", target);
			DataManager::SetValue("tw_fm_dirs", dirs);
			DataManager::SetValue("tw_fm_files", files);
			gui_print("Найдено: %i%s\n", found, found >= 200 ? " (показаны первые)" : "");
			status = 0;
		}
	}
	if (status == 0 && arg != "search")
		gui_print("Готово\n");
	operation_end(status);
	if (arg == "search" && status == 0)
		gui_changePage("fm_results");
	return 0;
}
'''
edit('gui/objects.hpp', sub1('int addonselect(std::string arg);', 'int addonselect(std::string arg);\n\tint fm(std::string arg);\n\tint fmperms(std::string arg);'))
edit('gui/action.cpp', sub1('ADD_ACTION(addonselect);', 'ADD_ACTION(addonselect);\n\t\tADD_ACTION(fmperms);'))
edit('gui/action.cpp', sub1('ADD_ACTION(terminalcommand);', 'ADD_ACTION(terminalcommand);\n\tADD_ACTION(fm);'))
edit('gui/action.cpp', lambda s: '#include <ctype.h>\n#include <dirent.h>\n#include <fcntl.h>\n#include <sys/stat.h>\n#include <sys/wait.h>\n#include <fstream>\n#include <vector>\n' + s + FM_CPP)

def confirm_fm(op, title, warn):
    pairs = [('tw_back', 'filemanagerlist'), ('tw_action', 'fm'), ('tw_action_param', op), ('tw_text1', title),
             ('tw_text2', '%tw_filename1%'), ('tw_text3', warn), ('tw_text4', ''), ('tw_action_text1', title),
             ('tw_action_text2', ''), ('tw_complete_text1', title), ('tw_has_action2', '0'), ('tw_has_cancel', '0'),
             ('tw_slider_text', '{@swipe_to_confirm=Swipe to Confirm}')]
    return [('set', f'{k}={v}') for k, v in pairs] + [('page', 'confirm_action')]

def show_fm(op, title):
    pairs = [('tw_back', 'filemanageroptions'), ('tw_action', 'fm'), ('tw_action_param', op),
             ('tw_action_text1', title), ('tw_action_text2', ''), ('tw_complete_text1', title), ('tw_has_action2', '0')]
    return [('set', f'{k}={v}') for k, v in pairs] + [('page', 'action_page')]

def caption(text, y='%row2_y%'):
    return f'<text style="text_m"><placement x="%indent%" y="{y}"/><text>{text}</text></text>\n'

def inp(var, maxlen, acts='', allow=''):
    r = f' allow="{allow}"' if allow else ''
    return (f'<input style="input"><placement x="%indent%" y="%row2_input_y%" w="%content_width%" h="%input_height%"/><text>%{var}%</text>'
            f'<data name="{var}"/><restrict minlen="0" maxlen="{maxlen}"{r}/><actions>{acts}</actions></input>\n'
            '<fill color="%accent_color%"><placement x="%indent%" y="451" w="%content_width%" h="%input_line_width%"/></fill>\n')

FM = '{@fm_hdr=File Manager}'
def options_page():
    L, R_, y = '%indent%', '%center_x%', ['%row5_y%', '%row8_y%', '%row11_y%', '%row14_y%', '%row17_y%']
    b = lambda label, x, row, acts: btn(label, x, y[row], acts)
    return ('<page name="filemanageroptions">\n' + head(FM, '%tw_fm_type%')
            + '<text style="text_m"><placement x="%indent%" y="%row2_y%"/><text>%tw_filename1%</text></text>\n'
            + b('{@fmx_perms=Permissions}', L, 0, [('fmperms', '')])
            + b('{@fmx_copy=Copy}', L, 1, [('set', 'tw_fm_clip=%tw_filename1%'), ('page', 'filemanagerlist')])
            + b('{@fmx_paste=Paste}', L, 2, confirm_fm('paste', '{@fmx_paste=Paste}', '%tw_fm_clip%'))
            + b('{@fmx_delete=Delete}', L, 3, confirm_fm('delete', '{@fmx_delete=Delete}', '{@fmx_forever=This cannot be undone!}'))
            + b('{@fmx_create=Create}', R_, 0, [('set', 'tw_fm_name='), ('page', 'fm_create')])
            + b('{@fmx_rename=Rename}', R_, 1, [('fmtext', 'rename')])
            + '<button style="main_button_half_height"><condition var1="tw_fm_isfolder" var2="1"/><placement x="%center_x%" y="%row11_y%"/><text>{@fm_open_terminal_btn=Open Terminal Here}</text><action function="changeterminal">%tw_filename1%</action></button>\n'
            + '<button style="main_button_half_height"><condition var1="tw_fm_isfolder" var2="0"/><placement x="%center_x%" y="%row11_y%"/><text>{@fm_open_terminal_btn=Open Terminal Here}</text><action function="changeterminal">%tw_file_location1%</action></button>\n'
            + b('{@fmx_search=Search}', R_, 3, [('set', 'tw_fm_name='), ('page', 'fm_search')])
            + '<button style="main_button_half_height"><condition var1="tw_fm_isfolder" var2="0"/><placement x="%center_x%" y="%row17_y%"/><text>{@fmx_open=Open}</text><actions>'
            + '<action function="fmtext">open</action></actions></button>\n'
            + nav('filemanagerlist') + '</page>')

def fm_pages():
    out = '<page name="fm_perms">\n' + head(FM, '{@fmx_perms=Permissions}: %tw_perm_now%')
    for col, (x, t) in enumerate((('%indent%', 'R'), ('%btn4_col2_x%', 'W'), ('%btn4_col3_x%', 'X'))):
        out += f'<text style="text_m_accent"><placement x="{x}" y="%row2_y%"/><text>{t}</text></text>\n'
    for row, (who, label) in enumerate((('u', '{@fmx_owner=Owner}'), ('g', '{@fmx_group=Group}'), ('o', '{@fmx_other=Others}'))):
        yy = 420 + row * 150
        for x, bit in (('%indent%', 'r'), ('%btn4_col2_x%', 'w'), ('%btn4_col3_x%', 'x')):
            out += f'<checkbox><placement x="{x}" y="{yy}"/><text></text><data variable="tw_perm_{who}{bit}"/></checkbox>\n'
        out += f'<text style="text_m"><placement x="%btn4_col4_x%" y="{yy}"/><text>{label}</text></text>\n'
    out += ('<text style="text_m"><placement x="%indent%" y="880"/><text>{@fmx_digits=Or digits:} %tw_perm_oct%</text></text>\n'
            + btn('{@fmx_type=Enter digits}', '%indent%', '950', [('page', 'fm_digits')])
            + '<checkbox><condition var1="tw_fm_isfolder" var2="1"/><placement x="%indent%" y="1130"/><text>{@fmx_dirs=Apply to all subfolders}</text><data variable="tw_perm_dirs"/></checkbox>\n'
            + '<checkbox><condition var1="tw_fm_isfolder" var2="1"/><placement x="%indent%" y="1240"/><text>{@fmx_files=Apply to all files inside}</text><data variable="tw_perm_files"/></checkbox>\n'
            + btn('{@fmx_apply=Apply}', '%center_x%', '%row21a_y%', confirm_fm('chmod', '{@fmx_perms=Permissions}', ''))
            + nav('filemanageroptions') + '</page>\n')
    out += ('<page name="fm_digits">\n' + head(FM, '{@fmx_perms=Permissions}: %tw_perm_now%')
            + caption('{@fmx_enter_perms=Enter permissions as digits, e.g. 755:}')
            + inp('tw_perm_oct', 4, '', '01234567')
            + '<checkbox><condition var1="tw_fm_isfolder" var2="1"/><placement x="%indent%" y="520"/><text>{@fmx_dirs=Apply to all subfolders}</text><data variable="tw_perm_dirs"/></checkbox>\n'
            + '<checkbox><condition var1="tw_fm_isfolder" var2="1"/><placement x="%indent%" y="640"/><text>{@fmx_files=Apply to all files inside}</text><data variable="tw_perm_files"/></checkbox>\n'
            + btn('{@fmx_apply=Apply}', '%center_x%', '780', confirm_fm('chmod', '{@fmx_perms=Permissions}', ''))
            + '<template name="keyboardtemplate"/>\n' + nav('fm_perms') + '</page>\n')
    for page, title, buttons in (
            ('fm_create', '{@fmx_create=Create}', [('{@fmx_file=File}', '%indent%', show_fm('mkfile', '{@fmx_create=Create}')),
                                                   ('{@fmx_folder=Folder}', '%center_x%', show_fm('mkdir', '{@fmx_create=Create}'))]),
            ('fm_rename', '{@fmx_rename=Rename}', [('{@fmx_rename=Rename}', '%center_x%', confirm_fm('rename', '{@fmx_rename=Rename}', '%tw_fm_name%'))]),
            ('fm_search', '{@fmx_search=Search}', [('{@fmx_search=Search}', '%center_x%', show_fm('search', '{@fmx_search=Search}'))])):
        prompt = {'fm_create': '{@fmx_enter_new=Enter a name for the new file or folder:}',
                  'fm_rename': '{@fmx_enter_rename=Enter a new name:}',
                  'fm_search': '{@fmx_enter_search=Enter a part of the name:}'}[page]
        out += ('<page name="%s">\n' % page + head(FM, title) + caption(prompt) + inp('tw_fm_name', 128)
                + ''.join(btn(l, x, '%row10_y%', a) for l, x, a in buttons)
                + '<template name="keyboardtemplate"/>\n' + nav('filemanageroptions') + '</page>\n')
    return out

def fm_ui(s):
    i = s.index('<page name="filemanageroptions">')
    j = s.index('</page>', i) + len('</page>')
    return s[:i] + options_page() + '\n' + fm_pages() + s[j:]
edit('gui/theme/common/portrait.xml', fm_ui)

FM_STR = {'addon_p1': ('Files partition:', 'Раздел для файлов:'), 'addon_size': ('Backup partition size, MB:', 'Раздел бэкапов, МБ:'),
          'fmx_perms': ('Permissions', 'Права'), 'fmx_copy': ('Copy', 'Копировать'), 'fmx_paste': ('Paste', 'Вставить'),
          'fmx_delete': ('Delete', 'Удалить'), 'fmx_forever': ('This cannot be undone!', 'Это нельзя отменить!'),
          'fmx_create': ('Create', 'Создать'), 'fmx_rename': ('Rename', 'Переименовать'), 'fmx_search': ('Search', 'Поиск'),
          'fmx_open': ('Open', 'Открыть'), 'fmx_owner': ('Owner', 'Владелец'), 'fmx_group': ('Group', 'Группа'),
          'fmx_other': ('Others', 'Остальные'), 'fmx_digits': ('Or digits:', 'Или цифрами:'), 'fmx_type': ('Enter digits', 'Ввести цифры'),
          'fmx_dirs': ('Apply to all subfolders', 'Ко всем вложенным папкам'), 'fmx_files': ('Apply to all files inside', 'Ко всем вложенным файлам'),
          'fmx_apply': ('Apply', 'Применить'), 'fmx_file': ('File', 'Файл'), 'fmx_folder': ('Folder', 'Папку')}
for lang, col in (('en', 0), ('ru', 1)):
    edit(f'gui/theme/common/languages/{lang}.xml', lambda s: s.replace('</resources>',
         ''.join(f'\t<string name="{k}">{escape(v[col])}</string>\n' for k, v in FM_STR.items()) + '\t</resources>'))

# 15. Paste over an existing item: compare both, confirm with a swipe, then replace
FMR_CPP = r'''
static void fm_count(const std::string& p, long long& files, long long& bytes)
{
	struct stat st;
	if (lstat(p.c_str(), &st) != 0)
		return;
	if (!S_ISDIR(st.st_mode)) {
		files++;
		if (S_ISREG(st.st_mode))
			bytes += st.st_size;
		return;
	}
	DIR* d = opendir(p.c_str());
	if (!d)
		return;
	while (dirent* e = readdir(d)) {
		std::string n = e->d_name;
		if (n != "." && n != "..")
			fm_count(p + "/" + n, files, bytes);
	}
	closedir(d);
}

static void fm_stat_vars(const std::string& path, const std::string& prefix)
{
	long long files = 0, bytes = 0;
	fm_count(path, files, bytes);
	char size[32];
	if (bytes >= 1048576)
		snprintf(size, sizeof(size), "%.1f", bytes / 1048576.0);
	else
		snprintf(size, sizeof(size), "%.1f", bytes / 1024.0);
	std::string unit = bytes >= 1048576 ? gui_lookup("fmx_mb", "MB") : gui_lookup("fmx_kb", "KB");
	DataManager::SetValue(prefix + "_n", std::to_string(files));
	DataManager::SetValue(prefix + "_size", std::string(size) + " " + unit);
}

static bool fm_inside(const std::string& path, const std::string& folder)
{
	return (path + "/").compare(0, folder.size() + 1, folder + "/") == 0;
}

static std::string fm_destination(const std::string& from)
{
	std::string path = DataManager::GetStrValue("tw_filename1");
	std::string target = fm_isdir(path) ? path : DataManager::GetStrValue("tw_file_location1");
	return (target == "/" ? "" : target) + "/" + from.substr(from.find_last_of('/') + 1);
}

int GUIAction::fmpaste(std::string arg __unused)
{
	std::string from = DataManager::GetStrValue("tw_fm_clip");
	struct stat st;
	if (from.empty() || lstat(from.c_str(), &st) != 0) {
		gui_changePage("fm_paste");
		return 0;
	}
	std::string to = fm_destination(from);
	DataManager::SetValue("tw_fm_to", to);
	fm_stat_vars(from, "tw_fm_new");
	// Nothing to replace, or replacing is impossible: the plain paste reports why
	if (lstat(to.c_str(), &st) != 0 || fm_inside(from, to) || fm_inside(to, from)) {
		gui_changePage("fm_paste");
		return 0;
	}
	fm_stat_vars(to, "tw_fm_old");
	gui_changePage("fm_replace");
	return 0;
}

// The new copy is made first; the old item is removed only after it succeeded
static int fm_replace()
{
	std::string from = DataManager::GetStrValue("tw_fm_clip");
	std::string to = DataManager::GetStrValue("tw_fm_to");
	struct stat st;
	if (from.empty() || lstat(from.c_str(), &st) != 0 || lstat(to.c_str(), &st) != 0) {
		gui_print("Источник или цель не найдены\n");
		return 1;
	}
	if (to.find_last_of('/') == 0 || fm_inside(from, to) || fm_inside(to, from)) {
		gui_print("Нельзя заменить: корневая папка или одно лежит внутри другого\n");
		return 1;
	}
	std::string tmp = to + ".twrp_new", old = to + ".twrp_old";
	if (lstat(tmp.c_str(), &st) == 0 || lstat(old.c_str(), &st) == 0) {
		gui_print("Сначала уберите остатки прошлой замены: %s\n", to.c_str());
		return 1;
	}
	if (fm_run({"cp", "-a", "--", from, tmp}) != 0) {
		fm_run({"rm", "-rf", "--", tmp});
		gui_print("Копирование не удалось (мало места?). Старое не тронуто\n");
		return 1;
	}
	if (rename(to.c_str(), old.c_str()) != 0 || rename(tmp.c_str(), to.c_str()) != 0) {
		rename(old.c_str(), to.c_str());
		gui_print("Замена не удалась. Проверьте %s\n", to.c_str());
		return 1;
	}
	if (fm_run({"rm", "-rf", "--", old}) != 0)
		gui_print("Заменено, но старую копию удалить не удалось: %s\n", old.c_str());
	return 0;
}
'''
edit('gui/objects.hpp', sub1('int fmperms(std::string arg);', 'int fmperms(std::string arg);\n\tint fmpaste(std::string arg);'))
edit('gui/action.cpp', sub1('ADD_ACTION(fmperms);', 'ADD_ACTION(fmperms);\n\t\tADD_ACTION(fmpaste);'))
edit('gui/action.cpp', sub1('int GUIAction::fmperms(', FMR_CPP.lstrip('\n') + '\nint GUIAction::fmperms('))
edit('gui/action.cpp', sub1('if (arg == "delete") {', 'if (arg == "replace") {\n\t\tstatus = fm_replace();\n\t} else if (arg == "delete") {'))

def swipe_fm(op, title):
    acts = ''.join(f'<action function="set">{k}={v}</action>' for k, v in (
        ('tw_back', 'filemanagerlist'), ('tw_action', 'fm'), ('tw_action_param', op), ('tw_action_text1', title),
        ('tw_action_text2', ''), ('tw_complete_text1', title), ('tw_has_action2', '0')))
    return (f'<slider><text>{{@swipe_to_confirm=Swipe to Confirm}}</text><actions>{acts}'
            '<action function="page">action_page</action></actions></slider>\n')

def line(y, text, style='text_m'):
    return f'<text style="{style}"><placement x="%indent%" y="{y}"/><text>{text}</text></text>\n'

def paste_ui(s):
    i = s.index('<page name="filemanageroptions">')
    j = s.index('</page>', i)
    page = s[i:j]
    k = page.index('<text>{@fmx_paste=Paste}</text>')
    a = page.index('<actions>', k)
    b = page.index('</actions>', a) + len('</actions>')
    page = page[:a] + '<action function="fmpaste"></action>' + page[b:]
    name = '{@fmx_files_word=files}'
    pages = ('<page name="fm_paste">\n' + head(FM, '{@fmx_paste=Paste}')
             + line('%row2_y%', '%tw_fm_clip%') + line('%row5_y%', '%tw_fm_new_n% ' + name + ', %tw_fm_new_size%')
             + swipe_fm('paste', '{@fmx_paste=Paste}') + nav('filemanageroptions') + '</page>\n'
             + '<page name="fm_replace">\n' + head(FM, '{@fmx_replace=Replace?}')
             + line('%row2_y%', '%tw_fm_to%')
             + line('%row5_y%', '{@fmx_old=Existing:}', 'text_m_accent')
             + line('%row6_y%', '%tw_fm_old_n% ' + name + ', %tw_fm_old_size%')
             + line('%row8_y%', '{@fmx_new=Replace with:}', 'text_m_accent')
             + line('%row9_y%', '%tw_fm_new_n% ' + name + ', %tw_fm_new_size%')
             + line('%row11_y%', '{@fmx_gone=The existing item will be removed entirely.}', 'text_m_fail')
             + swipe_fm('replace', '{@fmx_replace=Replace?}') + nav('filemanageroptions') + '</page>\n')
    return s[:i] + page + '</page>\n' + pages + s[j + len('</page>'):]
edit('gui/theme/common/portrait.xml', paste_ui)

FMR_STR = {'fmx_mb': ('MB', 'МБ'), 'fmx_kb': ('KB', 'КБ'), 'fmx_files_word': ('files', 'файлов'), 'fmx_replace': ('Replace?', 'Заменить?'),
           'fmx_old': ('Existing:', 'Исходная (сейчас здесь):'), 'fmx_new': ('Replace with:', 'Заменить на:'),
           'fmx_gone': ('The existing item will be removed entirely.', 'Старое будет удалено полностью.')}
for lang, col in (('en', 0), ('ru', 1)):
    edit(f'gui/theme/common/languages/{lang}.xml', lambda s: s.replace('</resources>',
         ''.join(f'\t<string name="{k}">{escape(v[col])}</string>\n' for k, v in FMR_STR.items()) + '\t</resources>'))

# 16. Optional /data backup without exclusions. TW_BACKUP_FULL is set only while such a
#     backup runs; it holds the mount points under /data (":a:b:"), which stay skipped.
edit('exclude.hpp', sub1('void add_absolute_dir(const string& Path);', 'void add_absolute_dir(const string& Path);\n\tvoid add_optional_dir(const string& Path); // skipped unless a full backup runs'))
edit('exclude.hpp', sub1('vector<string> absolutedir;', 'vector<string> absolutedir;\n\tvector<string> optionaldir;'))
edit('exclude.cpp', sub1('void TWExclude::add_absolute_dir(', '''void TWExclude::add_optional_dir(const string& dir) {
	optionaldir.push_back(TWFunc::Remove_Trailing_Slashes(dir));
}

void TWExclude::add_absolute_dir('''))
edit('exclude.cpp', sub1('return check_absolute_skip_dirs(normalized);', '''if (check_absolute_skip_dirs(normalized))
		return true;
	const char* full = getenv("TW_BACKUP_FULL");
	if (full != NULL)
		return string(full).find(":" + normalized + ":") != string::npos;
	return std::find(optionaldir.begin(), optionaldir.end(), normalized) != optionaldir.end();'''))

def optional_exclusions(s):
    for p in ('data/com.google.android.music/files', 'per_boot', 'vendor/dumpsys', 'cache',
              'misc/apexdata/com.android.art', 'extm', 'gsi'):
        a = f'backup_exclusions.add_absolute_dir("/data/{p}");'
        assert s.count(a) == 1, a
        s = s.replace(a, a.replace('add_absolute_dir', 'add_optional_dir'))
    # disabled and hidden apps are always backed up
    s = sub1('backup_exclusions.add_absolute_dir("/data/system/users/0/package-restrictions.xml");', '')(s)
    s = sub1('ExcludeAll(Mount_Point + "/system/storage.xml");', '''wipe_exclusions.add_absolute_dir(Mount_Point + "/system/storage.xml");
		backup_exclusions.add_optional_dir(Mount_Point + "/system/storage.xml");''')(s)
    return sub1('backup_exclusions.add_absolute_dir(s1);', 'backup_exclusions.add_optional_dir(s1);')(s)
edit('partition.cpp', optional_exclusions)

FULL_CPP = r'''
#define TW_SKIPPED_LOG "/tmp/tw_skipped.log"

// Lives for the whole Run_Backup: every exit path reports the skipped files and ends the mode
struct FullDataBackup {
	std::string folder;
	bool on;
	FullDataBackup() : on(DataManager::GetIntValue("tw_backup_full") != 0) {
		unlink(TW_SKIPPED_LOG);
		unsetenv("TW_BACKUP_FULL");
		if (!on)
			return;
		std::string mounts = ":", dev, point, rest;
		std::ifstream in("/proc/mounts");
		while (in >> dev >> point && std::getline(in, rest))
			if (point.compare(0, 6, "/data/") == 0)
				mounts += point + ":";
		setenv("TW_BACKUP_FULL", mounts.c_str(), 1);
		gui_print("Бэкап /data без исключений\n");
	}
	~FullDataBackup() {
		if (!on)
			return;
		unsetenv("TW_BACKUP_FULL");
		std::ifstream in(TW_SKIPPED_LOG);
		std::string line;
		int count = 0;
		while (std::getline(in, line))
			count++;
		if (count == 0)
			return;
		gui_print_color("warning", "Не прочитано и НЕ попало в бэкап: %i\n", count);
		std::string copy = folder + "/skipped.txt";
		if (!folder.empty() && TWFunc::copy_file(TW_SKIPPED_LOG, copy, 0644) == 0)
			gui_print("Список: %s\n", copy.c_str());
		else
			gui_print("Список: %s\n", TW_SKIPPED_LOG);
	}
};
'''
edit('partitionmanager.cpp', sub1('int TWPartitionManager::Run_Backup(bool adbbackup) {',
     FULL_CPP.lstrip('\n') + '\nint TWPartitionManager::Run_Backup(bool adbbackup) {\n\tFullDataBackup full_data;'))
edit('partitionmanager.cpp', sub1('#include <algorithm>\n', '#include <algorithm>\n#include <fstream>\n#include <string>\n'))
edit('partitionmanager.cpp', sub1('LOGINFO("Backup_Folder is: \'%s\'\\n", part_settings.Backup_Folder.c_str());',
     'LOGINFO("Backup_Folder is: \'%s\'\\n", part_settings.Backup_Folder.c_str());\n\tfull_data.folder = part_settings.Backup_Folder;'))

# An unreadable file is listed and skipped instead of failing the whole backup
APPEND_C = r'''	if (getenv("TW_BACKUP_FULL") != NULL)
	{
		int err = 0;
		if (lstat(realname, &s) != 0)
			err = errno;
		else if (S_ISREG(s.st_mode))
		{
			char byte;
			int fd = open(realname, O_RDONLY);
			if (fd < 0 || (s.st_size > 0 && read(fd, &byte, 1) != 1))
				err = errno ? errno : EIO;
			if (fd >= 0)
				close(fd);
		}
		if (err != 0)
		{
			FILE *skipped = fopen("/tmp/tw_skipped.log", "a");
			if (skipped != NULL)
			{
				fprintf(skipped, "%s: %s\n", realname, strerror(err));
				fclose(skipped);
			}
			return 0;
		}
	}

'''
edit('libtar/append.c', sub1('\tif (lstat(realname, &s) != 0)\n', APPEND_C + '\tif (lstat(realname, &s) != 0)\n'))

def skip_dirs(s):
    i = s.index('int twrpTar::Generate_TarList(')
    j = s.index('closedir(d);\n\t\treturn -1;', i)
    s = s[:j] + '''if (getenv("TW_BACKUP_FULL") != NULL) {
			FILE* skipped = fopen("/tmp/tw_skipped.log", "a");
			if (skipped != NULL) {
				fprintf(skipped, "%s/ (folder contents)\\n", Path.c_str());
				fclose(skipped);
			}
			return 0;
		}
		return -1;''' + s[j + len('closedir(d);\n\t\treturn -1;'):]
    return s
edit('twrpTar.cpp', skip_dirs)

edit('gui/theme/common/portrait.xml', sub1('''<data variable="tw_use_compression"/>
			</checkbox>''', '''<data variable="tw_use_compression"/>
			</checkbox>

			<checkbox>
				<placement x="%indent%" y="%row5_y%"/>
				<text>{@fmx_full_data=Allow /data backup without exclusions}</text>
				<data variable="tw_backup_full"/>
			</checkbox>'''))
for lang, text in (('en', 'Allow /data backup without exclusions'), ('ru', 'Разрешить бэкапить /data без исключений')):
    edit(f'gui/theme/common/languages/{lang}.xml', sub1('</resources>', f'\t<string name="fmx_full_data">{text}</string>\n</resources>'))

# 17. KernelSU modules.img is backed up unless its declared size is absurd (known 1-2 TB bug).
#     Also upstream counted excluded *files* in the backup size, so free-space checks failed.
def ksu_img(s):
    s = sub1('backup_exclusions.add_absolute_dir("/data/adb/ksu/modules.img");', '')(s)
    return sub1('tar.part_settings = part_settings;', '''struct stat ksu;
	if (Mount_Point == "/data" && stat("/data/adb/ksu/modules.img", &ksu) == 0 && (unsigned long long)ksu.st_size > (4ULL << 30))
		gui_print_color("warning", "KernelSU modules.img раздут (%llu ГБ) и НЕ попадёт в бэкап\\n", (unsigned long long)ksu.st_size >> 30);
	tar.part_settings = part_settings;''')(s)
edit('partition.cpp', ksu_img)
edit('exclude.cpp', sub1('if (check_absolute_skip_dirs(normalized))', '''struct stat ksu;
	if (normalized == "/data/adb/ksu/modules.img" && stat(normalized.c_str(), &ksu) == 0 && (unsigned long long)ksu.st_size > (4ULL << 30))
		return true;
	if (check_absolute_skip_dirs(normalized))'''))
edit('exclude.cpp', sub1('} else if (st.st_mode & S_IFREG || st.st_mode & S_IFLNK) {',
     '} else if ((st.st_mode & S_IFREG || st.st_mode & S_IFLNK) && !check_skip_dirs(FullPath)) {'))

# 18. Huge (sparse, 1 TB) KernelSU modules.img: back up a shrunk COPY, regrow it after restore.
#     The original is never modified.
KSU_CPP = r'''
#define KSU_IMG "/data/adb/ksu/modules.img"
#define KSU_SMALL KSU_IMG ".twrp_small"
#define KSU_SIZE KSU_IMG ".twrp_size"
#define KSU_LIMIT (4ULL << 30)
#ifndef SEEK_DATA
#define SEEK_DATA 3
#define SEEK_HOLE 4
#endif

static bool ksu_run(const std::string& cmd)
{
	return TWFunc::Exec_Cmd(cmd + " >>/tmp/recovery.log 2>&1", false) == 0;
}

// Copies only the data, holes and zero blocks stay unallocated
static bool ksu_sparse_copy(const char* from, const char* to)
{
	int in = open(from, O_RDONLY);
	int out = open(to, O_WRONLY | O_CREAT | O_TRUNC, 0600);
	struct stat st;
	bool ok = in >= 0 && out >= 0 && fstat(in, &st) == 0;
	std::vector<char> buf(1 << 20), zero(1 << 20, 0);
	off64_t pos = 0;
	while (ok && pos < st.st_size) {
		off64_t data = lseek64(in, pos, SEEK_DATA);
		if (data < 0) {
			ok = errno == ENXIO;
			break;
		}
		off64_t hole = lseek64(in, data, SEEK_HOLE);
		ok = hole > data;
		for (pos = data; ok && pos < hole;) {
			size_t want = (size_t)std::min<off64_t>(buf.size(), hole - pos);
			ssize_t n = pread64(in, buf.data(), want, pos);
			ok = n > 0;
			if (ok && memcmp(buf.data(), zero.data(), n) != 0)
				ok = pwrite64(out, buf.data(), n, pos) == n;
			if (ok)
				pos += n;
		}
	}
	if (ok) {
		ok = ftruncate64(out, st.st_size) == 0 && fchmod(out, st.st_mode & 07777) == 0;
		char ctx[256];
		ssize_t len = fgetxattr(in, "security.selinux", ctx, sizeof(ctx));
		if (len > 0)
			fsetxattr(out, "security.selinux", ctx, len, 0);
	}
	if (in >= 0)
		close(in);
	if (out >= 0 && close(out) != 0)
		ok = false;
	return ok;
}

static void ksu_cleanup()
{
	unlink(KSU_SMALL);
	unlink(KSU_SIZE);
}

// Lives for the whole Run_Backup, the copy is removed on every exit path
struct KsuImage {
	bool made;
	KsuImage(bool wanted) : made(false) {
		if (!wanted)
			return;
		ksu_cleanup();
		struct stat st, small;
		if (stat(KSU_IMG, &st) != 0 || (unsigned long long)st.st_size <= KSU_LIMIT)
			return;
		gui_print("KernelSU: делаю сжатую копию modules.img...\n");
		made = ksu_sparse_copy(KSU_IMG, KSU_SMALL)
			&& ksu_run("e2fsck -fy " KSU_SMALL "; [ $? -le 1 ]")
			&& ksu_run("resize2fs -M " KSU_SMALL)
			&& stat(KSU_SMALL, &small) == 0 && (unsigned long long)small.st_size <= KSU_LIMIT;
		if (made) {
			std::ofstream out(KSU_SIZE);
			out << (unsigned long long)st.st_size << "\n";
			out.close();
			made = !out.fail();
		}
		if (!made) {
			ksu_cleanup();
			gui_print_color("warning", "KernelSU: сжать не удалось, модули НЕ попадут в бэкап. Оригинал не изменён\n");
		}
	}
	~KsuImage() {
		if (made)
			ksu_cleanup();
	}
};

// After a restore: turn the small copy back into modules.img of the original size
static void ksu_expand()
{
	struct stat st;
	if (stat(KSU_SMALL, &st) != 0)
		return;
	unsigned long long size = 0;
	std::ifstream in(KSU_SIZE);
	in >> size;
	bool ok = ksu_run("e2fsck -fy " KSU_SMALL "; [ $? -le 1 ]");
	if (ok && size > (unsigned long long)st.st_size) {
		int fd = open(KSU_SMALL, O_WRONLY);
		ok = fd >= 0 && ftruncate64(fd, size) == 0;
		if (fd >= 0)
			close(fd);
		ok = ok && ksu_run("resize2fs " KSU_SMALL);
	}
	if (rename(KSU_SMALL, KSU_IMG) != 0) {
		gui_print_color("error", "KernelSU: не удалось вернуть modules.img, копия: %s\n", KSU_SMALL);
		return;
	}
	unlink(KSU_SIZE);
	if (ok)
		gui_print("KernelSU: модули восстановлены\n");
	else
		gui_print_color("warning", "KernelSU: модули на месте, но образ не расширен\n");
}
'''
edit('partitionmanager.cpp', sub1('int TWPartitionManager::Run_Backup(bool adbbackup) {', KSU_CPP.lstrip('\n') + '\nint TWPartitionManager::Run_Backup(bool adbbackup) {'))
# FullDataBackup is defined before the KSU code; both live until Run_Backup returns
edit('partitionmanager.cpp', sub1('FullDataBackup full_data;', '''FullDataBackup full_data;
	bool with_data = DataManager::GetStrValue("tw_backup_list").find("/data;") != string::npos;
	if (with_data)
		Mount_By_Path("/data", false);
	KsuImage ksu_image(with_data);'''))
edit('partitionmanager.cpp', sub1('int TWPartitionManager::Run_Restore(const string& Restore_Name) {', '''int TWPartitionManager::Run_Restore(const string& Restore_Name) {
	if (Find_Partition_By_Path("/data") && Mount_By_Path("/data", false))
		ksu_cleanup(); // leftovers of an interrupted backup'''))
edit('partitionmanager.cpp', sub1('gui_msg(Msg(msg::kHighlight, "restore_completed=', '''if (Find_Partition_By_Path("/data") && Mount_By_Path("/data", false))
		ksu_expand();
	gui_msg(Msg(msg::kHighlight, "restore_completed='''))
edit('partitionmanager.cpp', sub1('#include <fstream>\n', '#include <fstream>\n#include <sys/xattr.h>\n#include <fcntl.h>\n#include <sys/stat.h>\n'))

# 20. Change file system: two columns, FAT32/exFAT left, F2FS/EXT4 right
def fs_columns(s):
    i = s.index('<page name="selectfilesystem">')
    j = s.index('</page>', i)
    page = s[i:j]
    for label, x, y in (('FAT32', 'indent', 'row18a_y'), ('exFAT', 'indent', 'row21a_y'),
                        ('F2FS', 'center_x', 'row18a_y'), ('EXT4', 'center_x', 'row21a_y')):
        page, n = re.subn(r'<placement x="%\w+%" y="%\w+%"/>(\s*<text>' + label + '</text>)',
                          f'<placement x="%{x}%" y="%{y}%"/>\\1', page)
        assert n == 1, label
    return s[:i] + page + s[j:]
edit('gui/theme/common/portrait.xml', fs_columns)

# The file system of the card's first partition has a value before any tap
edit('data.cpp', sub1('mPersist.SetValue(TW_USE_COMPRESSION_VAR, "0");', 'mPersist.SetValue(TW_USE_COMPRESSION_VAR, "0");\n\tmData.SetValue("tw_sd_p1_fs", "vfat");'))
edit('gui/action.cpp', lambda s: '#include <algorithm>\n' + s)

# 19b. Magisk / KernelSU modules
MODS_CPP = r"""
static void mod_show(size_t index)
{
	const Module& m = Mods_List()[index];
	DataManager::SetValue("tw_mod_index", (int)index);
	DataManager::SetValue("tw_mod_name", m.name);
	DataManager::SetValue("tw_mod_info", m.version + (m.author.empty() ? "" : "  -  " + m.author));
	DataManager::SetValue("tw_mod_desc", m.description);
	std::string state = m.enabled ? "Включён" : "Выключен";
	if (m.removing)
		state = "Будет удалён при следующей загрузке";
	else if (m.update)
		state = "Обновится при следующей загрузке";
	DataManager::SetValue("tw_mod_state", state);
	DataManager::SetValue("tw_mod_enabled", m.enabled ? 1 : 0);
	DataManager::SetValue("tw_mod_removing", m.removing ? 1 : 0);
}

static void mod_count(int count)
{
	std::string msg = "Раздел /data не читается: зашифрован или не подключён";
	if (count == 0)
		msg = "Модулей нет";
	else if (count > 0)
		msg = "Отметка слева включает и выключает модуль";
	DataManager::SetValue("tw_mod_msg", msg);
}

void Fm_Module_Tap(size_t index, bool box)
{
	if (index >= Mods_List().size())
		return;
	if (box) {
		if (!Mods_Set_Enabled(index, !Mods_List()[index].enabled))
			DataManager::SetValue("tw_mod_msg", "Не удалось изменить модуль");
		FmList_Changed();
	} else {
		mod_show(index);
		gui_changePage("mod_view");
	}
}

int GUIAction::fmmod(std::string arg)
{
	size_t index = DataManager::GetIntValue("tw_mod_index");
	if (arg == "open") {
		PartitionManager.Mount_By_Path("/data", false);
		mod_count(Mods_Load());
		FmList_Changed(true);
		gui_changePage("mods");
		return 0;
	}
	bool ok = true;
	if (arg == "alloff") {
		for (size_t i = 0; i < Mods_List().size(); i++)
			ok = Mods_Set_Enabled(i, false) && ok;
		if (!ok)
			DataManager::SetValue("tw_mod_msg", "Не удалось изменить модуль");
	} else if (index < Mods_List().size()) {
		if (arg == "toggle")
			Mods_Set_Enabled(index, !Mods_List()[index].enabled);
		else if (arg == "remove")
			Mods_Set_Remove(index, !Mods_List()[index].removing);
		mod_show(index);
	}
	FmList_Changed();
	return 0;
}
"""
edit('gui/action.cpp', lambda s: '#include "twmods.hpp"\n' + s + MODS_CPP)
edit('gui/objects.hpp', sub1('int fmperms(std::string arg);', 'int fmperms(std::string arg);\n\tint fmmod(std::string arg);'))
edit('gui/action.cpp', sub1('ADD_ACTION(fmperms);', 'ADD_ACTION(fmperms);\n\t\tADD_ACTION(fmmod);'))

def mod_pages():
    button = lambda label, x, y, arg, cond='': (f'<button style="main_button_half_height">{cond}<placement x="{x}" y="{y}"/>'
                                               f'<text>{label}</text><action function="fmmod">{arg}</action></button>\n')
    when = lambda var, val: f'<condition var1="{var}" var2="{val}"/>'
    out = ('<page name="mods">\n' + head('{@fmx_mods=Modules}', '%tw_mod_msg%')
           + '<fmlist style="listbox"><placement x="%indent%" y="%row1_y%" w="%content_width%" h="1150"/>'
           + '<icon folder="folder" file="file"/><check on="checkbox_true" off="checkbox_false"/>'
           + '<tree dir="%accent_color%" line="#A7A59F"/><data mode="modules"/></fmlist>\n'
           + button('{@fmx_mods_off=All off}', '%center_x%', '%row21a_y%', 'alloff')
           + nav('advanced') + '</page>\n')
    pairs = [('tw_back', 'mods'), ('tw_action', 'fm'), ('tw_action_param', 'moddelete'), ('tw_text1', '{@fmx_mod_delete=Delete now}'),
             ('tw_text2', '%tw_mod_name%'), ('tw_text3', '{@fmx_mod_warn=Its uninstall script will not run}'), ('tw_text4', ''),
             ('tw_action_text1', '{@fmx_mod_delete=Delete now}'), ('tw_action_text2', ''),
             ('tw_complete_text1', '{@fmx_mod_delete=Delete now}'), ('tw_has_action2', '0'), ('tw_has_cancel', '0'),
             ('tw_slider_text', '{@swipe_to_confirm=Swipe to Confirm}')]
    text = lambda y, value: f'<text style="text_m"><placement x="%indent%" y="{y}"/><text>{value}</text></text>\n'
    out += ('<page name="mod_view">\n' + head('%tw_mod_name%', '%tw_mod_info%')
            + text('%row1_y%', '%tw_mod_state%') + text('%row2_y%', '%tw_mod_desc%')
            + button('{@fmx_mod_disable=Disable}', '%indent%', '%row8_y%', 'toggle', when('tw_mod_enabled', 1))
            + button('{@fmx_mod_enable=Enable}', '%indent%', '%row8_y%', 'toggle', when('tw_mod_enabled', 0))
            + button('{@fmx_mod_remove=Remove at boot}', '%center_x%', '%row8_y%', 'remove', when('tw_mod_removing', 0))
            + button('{@fmx_mod_keep=Do not remove}', '%center_x%', '%row8_y%', 'remove', when('tw_mod_removing', 1))
            + btn('{@fmx_mod_delete=Delete now}', '%indent%', '%row11_y%',
                  [('set', f'{k}={v}') for k, v in pairs] + [('page', 'confirm_action')])
            + nav('mods') + '</page>\n')
    return out
edit('gui/theme/common/portrait.xml', sub1('<page name="filemanageroptions">', mod_pages() + '<page name="filemanageroptions">'))
def mods_button(s):
    i = s.index('<page name="advanced">')
    j = s.index('</page>', i)
    button = ('<button style="main_button_half_height"><placement x="%center_x%" y="%row13a_y%"/><text>{@fmx_mods=Modules}</text>'
              '<action function="fmmod">open</action></button>\n')
    # ADB Sideload was full width: it now shares its row
    page = s[i:j]
    k = page.index('{@adb_sideload_btn=ADB Sideload}')
    b = page.rindex('<button style="main_button_half_height_full_width">', 0, k)
    page = page[:b] + '<button style="main_button_half_height">' + page[b + len('<button style="main_button_half_height_full_width">'):]
    return s[:i] + page + button + s[j:]
edit('gui/theme/common/portrait.xml', mods_button)

# 19c. Russian keyboard in the terminal
def cyrillic_keys(s):
    s = sub1('MAX_KEYBOARD_LAYOUTS = 5,', 'MAX_KEYBOARD_LAYOUTS = 7,')(s)
    return s
edit('gui/objects.hpp', cyrillic_keys)
def cyrillic_labels(s):
    s = sub1("""	if (keychar > 32 && keychar < 127) {
		// TODO: this will eventually need UTF-8 support
		labelText = (char) keychar;""", """	if ((keychar > 32 && keychar < 127) || (keychar >= 0x400 && keychar < 0x500)) {
		labelText = KeyText(keychar);""")(s)
    s = sub1("""	if (keychar > 32 && keychar < 127 && mLongpressFont""", """	if (((keychar > 32 && keychar < 127) || (keychar >= 0x400 && keychar < 0x500)) && mLongpressFont""")(s)
    s = sub1('		string text(1, keychar);', '		string text = KeyText(keychar);')(s)
    return sub1('int GUIKeyboard::ParseKey(', """// a key of the Latin or Cyrillic alphabet as UTF-8
static std::string KeyText(int c)
{
	if (c < 0x80)
		return std::string(1, (char)c);
	std::string s(1, (char)(0xc0 | (c >> 6)));
	s += (char)(0x80 | (c & 0x3f));
	return s;
}

int GUIKeyboard::ParseKey(""")(s)
edit('gui/keyboard.cpp', cyrillic_labels)

def terminal_keyboard(s):
    i = s.index('<template name="keyboardtemplate">')
    j = s.index('</template>', i) + len('</template>')
    board = s[i:j].replace('"keyboardtemplate"', '"keyboardtermtemplate"')
    bottom = '<row4 key01="162:layout3" key02="/" key03="540: " key04="." key05="162:action"/>'
    assert board.count(bottom) == 2      # the English layouts, small and capital
    board = board.replace(bottom, '<row4 key01="162:layout3" key02="162:layout5" key03="108:/" key04="378: " key05="108:." key06="162:action"/>'
                          '\n					<keylabel key="0:layout5" text="РУ"/>')
    def layout(number, upper):
        code = lambda ch: ord(ch.upper() if upper else ch)
        def row(n, letters, width, long={}, first='', last=''):
            keys = ([first] if first else []) + [f'{width}:c:{code(ch)}' for ch in letters] + ([last] if last else [])
            out = ''
            for k, value in enumerate(keys, 1):
                out += f' key{k:02d}="{value}"'
                ch = letters[k - 1 - bool(first)] if 0 <= k - 1 - bool(first) < len(letters) else None
                if ch in long:
                    extra = long[ch]
                    out += f' long{k:02d}=":c:{code(extra) if extra.isalpha() else ord(extra)}"'
            return f'					<row{n}{out}/>\n'
        other = 5 if upper else 6
        caps = ' capslock="0" revert_layout="5"' if upper else ''
        return (f'				<layout{number}>\n					<keysize height="161" width="98"{caps}/>\n'
                + row(1, 'йцукенгшщзх', 98, {'е': 'ё'})
                + row(2, 'фывапролджэ', 98)
                + row(3, 'ячсмитьбю', 94, {'ь': 'ъ'}, f'117:layout{other}', '117:c:8')
                + '					<row4 key01="162:layout3" key02="162:layout1" key03="108:," key04="378: " key05="108:." key06="162:action"/>\n'
                + f'					<keylabel key="0:layout{other}" text="Shift" resource="{"shift_fill" if upper else "shift"}"/>\n'
                + '					<keylabel key="0:layout3" text="?123"/>\n					<keylabel key="0:layout1" text="EN"/>\n'
                + f'				</layout{number}>\n')
    # the picture of the space bar is wider than this narrower key
    space = '<keylabel key=" " text="Space" resource="space"/>'
    assert space in board
    board = board.replace(space, '<keylabel key=" " text="Space"/>')
    k = board.index('</keyboard>')
    board = board[:k] + layout(5, False) + layout(6, True) + '			' + board[k:]
    return s[:j] + '\n\n		' + board + s[j:]
edit('gui/theme/portrait_hdpi/ui.xml', terminal_keyboard)
def use_keyboard(s):
    i = s.index('<page name="terminalcommand">')
    j = s.index('</page>', i)
    page = s[i:j]
    assert '<template name="keyboardtemplate"/>' in page
    return s[:i] + page.replace('<template name="keyboardtemplate"/>', '<template name="keyboardtermtemplate"/>') + s[j:]
edit('gui/theme/common/portrait.xml', use_keyboard)

# 19a. The terminal learns what nano needs: a screen that scrolls, inserted and deleted
# lines, and a way to know whether the shell is free before typing a command into it
def terminal_vt(s):
    s = sub1('#include <sys/wait.h>', '#include <sys/wait.h>\n#include <dirent.h>')(s)
    # UTF-8: whole ranges, and bytes above 127 are not control characters where char is signed
    for was, now in (('if (cp < 0x7f) {', 'if (cp < 0x80) {'), ('else if (cp < 0x7ff) {', 'else if (cp < 0x800) {'),
                     ('else if (cp < 0xffff) {', 'else if (cp < 0x10000) {'), ('if (ch < 32) {', 'if ((unsigned char)ch < 32) {')):
        s = sub1(was, now)(s)
    s = sub1('		execl("/system/bin/sh"', '		setenv("TERM", "bg1.25", 0);\n		execl("/system/bin/sh"')(s)
    s = sub1('	void resize(int xChars, int yChars, int w, int h)', r"""	// is the shell waiting for a command: no child of it is in the foreground
	bool idle() const
	{
		if (!started())
			return true;
		pid_t front = tcgetpgrp(fdMaster);
		DIR* proc = opendir("/proc");
		if (proc == NULL)
			return true;
		bool free = true;
		for (struct dirent* e = readdir(proc); e != NULL && free; e = readdir(proc)) {
			char name[64], line[512];
			snprintf(name, sizeof(name), "/proc/%d/stat", atoi(e->d_name));
			FILE* f = fopen(name, "r");
			if (f == NULL)
				continue;
			size_t n = fread(line, 1, sizeof(line) - 1, f);
			fclose(f);
			line[n] = 0;
			const char* rest = strrchr(line, ')');
			char state;
			int parent, group;
			if (rest && sscanf(rest + 1, " %c %d %d", &state, &parent, &group) == 3)
				free = !(parent == pid && state != 'Z' && group == front);
		}
		closedir(proc);
		return free;
	}

	void resize(int xChars, int yChars, int w, int h)""")(s)
    s = sub1("""		width = xChars;
		height = yChars;
""", """		width = xChars;
		height = max(yChars, 1);
		// the screen is the last rows of the buffer and always holds the cursor
		top = min(top, max((int)lines.size() - height, 0));
		if (cursorY >= top + height)
			top = cursorY - height + 1;
		++updateCounter;
""")(s)
    s = sub1("""		cursorX = cursorY = 0;
		lines.clear();""", """		cursorX = cursorY = top = 0;
		lines.clear();""")(s)
    s = sub1("""			lines.push_back(Line());
		++updateCounter;""", """			lines.push_back(Line());
		if (cursorY >= top + height)
			top = cursorY - height + 1;
		++updateCounter;""")(s)
    s = sub1('void up(int n = 1) { setY(cursorY - n); }', 'void up(int n = 1) { setY(max(cursorY - n, top)); }')(s)
    s = sub1("""				// TODO: consider scrollback area
				setY(parseArg(ctlseq, 1)-1);
				setX(parseArg(ctlseq, 1)-1);
				break;""", """			{
				int row = min(max(parseArg(ctlseq, 1), 1), height);
				setY(top + row - 1);
				setX(parseArg(ctlseq, 1)-1);
				break;
			}
			case 'd': // VPA - line position absolute
				setY(top + min(max(parseArg(ctlseq, 1), 1), height) - 1);
				break;
			case 'L': // IL - insert lines
				shiftLines(min(max(parseArg(ctlseq, 1), 1), height), true);
				break;
			case 'M': // DL - delete lines
				shiftLines(min(max(parseArg(ctlseq, 1), 1), height), false);
				break;""")(s)
    s = sub1('	void packLine()', """	// lines at and below the cursor move within the screen
	void shiftLines(int n, bool insert)
	{
		packLine();
		size_t end = top + height;
		while (n--) {
			if (insert) {
				lines.insert(lines.begin() + cursorY, Line());
				if (lines.size() > end)
					lines.erase(lines.begin() + end);
			} else {
				bool full = lines.size() >= end;
				lines.erase(lines.begin() + cursorY);
				if (full)
					lines.insert(lines.begin() + end - 1, Line());
				if (lines.size() <= (size_t)cursorY)
					lines.push_back(Line());
			}
		}
		unpackLine(cursorY);
		++updateCounter;
	}

	void packLine()""")(s)
    s = sub1('	bool inputKey(int key)', """	// types a command; false if a program is running and would get the text instead
	bool run(const std::string& command)
	{
		initPty();
		if (!pty.idle())
			return false;
		std::string line = "\\x15" + command + "\\r";   // Ctrl+U drops a half-typed command
		pty.write(line.data(), line.size());
		return true;
	}

	int getTop() const { return top; }

	bool inputKey(int key)""")(s)
    s = sub1('int width, height; // window size in chars', 'int width, height; // window size in chars\n	int top; // buffer line shown in the first row of the window')(s)
    s = sub1('		SetVisibleListLocation(engine->getCursorY());', """		firstDisplayedItem = engine->getTop();
		y_offset = 0;
		scrollingSpeed = 0;
		mUpdate = 1;""")(s)
    return sub1('bool GUITerminal::status()', """bool GUITerminal::Run(const std::string& command)
{
	return engine->run(command);
}

bool GUITerminal::status()""")(s)
edit('gui/terminal.cpp', terminal_vt)
edit('gui/objects.hpp', sub1('	bool status();\n	void stop();', '	bool status();\n	void stop();\n	bool Run(const std::string& command);'))

# commands typed by TWRP itself must not land inside a running program
def change_terminal(s):
    i = s.index('int GUIAction::changeterminal(std::string arg) {')
    j = s.index('gui_changePage("terminalcommand");', i)
    body = s[i:j]
    for loop in ("""		cmd = "cd /";
		for (uint8_t iter = 0; iter < cmd.size(); iter++)
			term->NotifyCharInput(cmd.at(iter));
		term->NotifyCharInput(13);
""",):
        assert loop in body
        body = body.replace(loop, '		if (term != NULL)\n			term->Run("cd /");\n')
    loop = """			for (uint8_t iter = 0; iter < cmd.size(); iter++)
				term->NotifyCharInput(cmd.at(iter));
			term->NotifyCharInput(13);
"""
    assert loop in body
    body = body.replace(loop, '			term->Run(cmd);\n')
    return s[:i] + body + s[j:]
edit('gui/action.cpp', change_terminal)

# the terminal's back button returns to where it was opened from
def terminal_page(s):
    i = s.index('<page name="terminalcommand">')
    j = s.index('</page>', i)
    page = s[i:j]
    old = '<action function="page">advanced</action>'
    assert old in page
    page = page.replace(old, '<action function="page">%tw_term_back%</action>\n					<action function="set">tw_term_back=advanced</action>')
    home = '<action function="page">main</action>'
    assert home in page
    page = page.replace(home, '<action function="set">tw_term_back=advanced</action>\n					' + home)
    return s[:i] + page + s[j:]
edit('gui/theme/common/portrait.xml', terminal_page)
edit('data.cpp', sub1('mData.SetValue("tw_sd_p1_fs", "vfat");', 'mData.SetValue("tw_sd_p1_fs", "vfat");\n	mData.SetValue("tw_term_back", "advanced");'))

# 19. Search tree as a native TWRP list; files are edited with nano
import shutil
for name in ('fmlist.cpp', 'fmlist.hpp', 'twmods.cpp', 'twmods.hpp'):
    shutil.copy(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'files', 'gui', name), os.path.join(R, 'gui', name))
edit('gui/Android.bp', sub1('"listbox.cpp",', '"listbox.cpp",\n        "fmlist.cpp",\n        "twmods.cpp",'))
edit('gui/objects.hpp', sub1('class GUIScrollList : public', 'class GUIFmList;\nclass GUIScrollList : public'))
edit('gui/objects.hpp', sub1('class GUIListBox : public GUIScrollList', """class GUIFmList : public GUIScrollList
{
public:
	GUIFmList(xml_node<>* node);
	virtual int Update(void);
	virtual size_t GetItemCount();
	virtual void RenderItem(size_t itemindex, int yPos, bool selected);
	virtual void NotifySelect(size_t item_selected);
protected:
	ImageResource* mFolderIcon;
	ImageResource* mFileIcon;
	int mGeneration, mRevision;
	COLOR mDirColor, mLineColor;
public:
	virtual int NotifyTouch(TOUCH_STATE state, int x, int y);
protected:
	size_t UpRows() const;
	void RenderEntry(size_t index, int yPos, bool selected);
	void SelectEntry(size_t index);
	void RenderModule(size_t index, int yPos, bool selected);
	bool mModules;
	ImageResource* mChecked;
	ImageResource* mUnchecked;
	bool mSelect;
	int mTouchX;
};

class GUIListBox : public GUIScrollList"""))
edit('gui/pages.cpp', sub1('else if (type == "listbox")', """else if (type == "fmlist")
		{
			GUIFmList* element = new GUIFmList(child);
			mObjects.push_back(element);
			mRenders.push_back(element);
			mActions.push_back(element);
		}
		else if (type == "listbox")"""))

FMTEXT_CPP = r"""
void Fm_Nano(const std::string& path, const std::string& back)
{
	std::string quoted = "'";
	for (char c : path) {
		if ((unsigned char)c < 32)
			return;            // cannot be typed into a shell
		quoted += c == '\'' ? std::string("'\\''") : std::string(1, c);
	}
	DataManager::SetValue("tw_term_back", back);
	DataManager::SetValue("tw_hide_kb", "0");
	gui_changePage("terminalcommand");
	// if something already runs there (nano with unsaved changes), it is only shown
	if (term != NULL)
		term->Run("nano -- " + quoted + "'");
}

int GUIAction::fmtext(std::string arg)
{
	std::string next;
	DataManager::SetValue("tw_fm_msg", "");
	if (arg == "rename") {
		std::string path = DataManager::GetStrValue("tw_filename1");
		DataManager::SetValue("tw_fm_name", path.substr(path.find_last_of('/') + 1));
		next = "fm_rename";
	} else if (arg == "open") {
		std::string path = DataManager::GetStrValue("tw_filename1");
		DataManager::SetValue("tw_fm_open", path);
		DataManager::SetValue("tw_fm_return", "filemanageroptions");
		Fm_Nano(path, "filemanageroptions");
		return 0;
	}
	gui_changePage(next);
	return 0;
}
"""
edit('gui/action.cpp', lambda s: '#include "fmlist.hpp"\n' + s + FMTEXT_CPP)
edit('gui/objects.hpp', sub1('int fmperms(std::string arg);', 'int fmperms(std::string arg);\n\tint fmtext(std::string arg);'))
edit('gui/action.cpp', sub1('ADD_ACTION(fmperms);', 'ADD_ACTION(fmperms);\n\t\tADD_ACTION(fmtext);'))

def editor_pages():
    lst = lambda mode, h: (f'<fmlist style="listbox"><placement x="%indent%" y="%row1_y%" w="%content_width%" h="{h}"/>'
                           f'<icon folder="folder" file="file"/><data mode="{mode}"/></fmlist>\n')
    out = ('<page name="fm_results">\n' + head('{@fmx_search=Search}', '%tw_fm_name%')
           + '<text style="text_m"><placement x="%indent%" y="%row1_y%"/><text>%tw_fm_root%</text></text>\n'
           + '<fmlist style="listbox"><placement x="%indent%" y="320" w="%content_width%" h="1310"/>'
           + '<icon folder="folder" file="file"/><data mode="tree"/><tree dir="%accent_color%" line="#A7A59F"/></fmlist>\n'
           + '<text style="text_m"><placement x="%indent%" y="1650"/><text>{@fmx_dirs_count=Folders}: %tw_fm_dirs%, '
           + '{@fmx_files_count=files}: %tw_fm_files%</text></text>\n'
           + nav('fm_search') + '</page>\n')
    return out
edit('gui/theme/common/portrait.xml', sub1('<page name="filemanageroptions">', editor_pages() + '<page name="filemanageroptions">'))

for name, en, ru in (
        ('fmx_mods', 'Modules', 'Модули'),
        ('fmx_mods_off', 'All off', 'Выключить все'),
        ('fmx_mod_delete', 'Delete now', 'Удалить сейчас'),
        ('fmx_mod_warn', 'Its uninstall script will not run', 'Скрипт удаления модуля не запустится'),
        ('fmx_mod_disable', 'Disable', 'Выключить'),
        ('fmx_mod_enable', 'Enable', 'Включить'),
        ('fmx_mod_remove', 'Remove at boot', 'Удалить позже'),
        ('fmx_mod_keep', 'Do not remove', 'Не удалять'),
        ('fmx_appear', 'Appearance', 'Оформление'),
        ('fmx_statusbar', 'Status bar', 'Строка состояния'),
        ('fmx_splash', 'Splash', 'Заставка'),
        ('fmx_lockview', 'Lock screen', 'Экран блокировки'),
        ('fmx_clock_left', 'Clock: left', 'Часы: слева'),
        ('fmx_clock_mid', 'Clock: middle', 'Часы: по центру'),
        ('fmx_clock_right', 'Clock: right', 'Часы: справа'),
        ('fmx_clock_off', 'Clock: hidden', 'Часы: скрыты'),
        ('fmx_cpu_on', 'Temperature: shown', 'Температура: есть'),
        ('fmx_cpu_off', 'Temperature: hidden', 'Температура: нет'),
        ('fmx_batt_on', 'Battery: shown', 'Батарея: есть'),
        ('fmx_batt_off', 'Battery: hidden', 'Батарея: нет'),
        ('fmx_l_clock_on', 'Clock: shown', 'Часы: есть'),
        ('fmx_l_clock_off', 'Clock: hidden', 'Часы: нет'),
        ('fmx_l_date_on', 'Date: shown', 'Дата: есть'),
        ('fmx_l_date_off', 'Date: hidden', 'Дата: нет'),
        ('fmx_l_notes_on', 'Notifications: shown', 'Уведомления: есть'),
        ('fmx_l_notes_off', 'Notifications: hidden', 'Уведомления: нет'),
        ('fmx_splash_hint', 'PNG from the custom/splash folder', 'PNG из папки custom/splash'),
        ('fmx_splash_std', 'Usual', 'Обычная'),
        ('fmx_dir_card', 'Folder: SD card', 'Папка: SD-карта'),
        ('fmx_dir_int', 'Folder: internal', 'Папка: в памяти'),
        ('fmx_t_dark', 'Dark', 'Тёмная'),
        ('fmx_t_white', 'White', 'Белая'),
        ('fmx_t_accent', 'Accent', 'Акцентная'),
        ('fmx_from_folder', 'From folder', 'Из папки'),
        ('fmx_text_size', 'Text size', 'Размер текста'),
        ('fmx_size_hint', 'Apply to redraw the screen', '«Применить» перерисует экран'),
        ('fmx_size_now', 'Size', 'Размер'),
        ('fmx_by', 'Author', 'Автор'),
        ('fmx_ver', 'Version', 'Версия'),
        ('fmx_favs', 'Favorites', 'Избранное'),
        ('fmx_view', 'View', 'Вид'),
        ('fmx_view_zip', 'View: ZIP', 'Вид: ZIP'),
        ('fmx_view_img', 'View: IMG', 'Вид: IMG'),
        ('fmx_info', 'Details', 'Сведения'),
        ('fmx_fav_add', 'Add to favorites', 'В избранное'),
        ('fmx_fav_del', 'Remove favorite', 'Из избранного'),
        ('fmx_show_all', 'All files', 'Все файлы'),
        ('fmx_only_zip', 'Only ZIP', 'Только ZIP'),
        ('fmx_only_img', 'Only IMG', 'Только IMG'),
        ('fmx_dots_on', 'Hidden: shown', 'Скрытые: видны'),
        ('fmx_dots_off', 'Hidden: hidden', 'Скрытые: спрятаны'),
        ('fmx_i_type', 'Type', 'Тип'),
        ('fmx_i_size', 'Size', 'Размер'),
        ('fmx_i_time', 'Changed', 'Изменён'),
        ('fmx_i_mode', 'Permissions', 'Права'),
        ('fmx_i_owner', 'Owner', 'Владелец'),
        ('fmx_sums', 'Checksums', 'Контрольные суммы'),
        ('fmx_app_off', 'Disable', 'Выключить'),
        ('fmx_app_on', 'Enable', 'Включить'),
        ('fmx_apps', 'Applications', 'Приложения'),
        ('fmx_by_name', 'By name', 'По имени'),
        ('fmx_by_size', 'By size', 'По размеру'),
        ('fmx_by_date', 'By date', 'По дате'),
        ('fmx_sys_hidden', 'System: hidden', 'Системные скрыты'),
        ('fmx_sys_shown', 'System: shown', 'Системные видны'),
        ('fmx_app_size', 'Size with data', 'Размер с данными'),
        ('fmx_app_date', 'Installed', 'Установлено'),
        ('fmx_app_save', 'Save APK', 'Сохранить APK'),
        ('fmx_app_clear', 'Clear data', 'Стереть данные'),
        ('fmx_app_revert', 'Remove updates', 'Удалить обновления'),
        ('fmx_app_revert_note', 'The built-in version stays', 'Останется встроенная версия'),
        ('sort_by_type', 'Type', 'Тип'),
        ('fmx_archive', 'Archive', 'Архив'),
        ('fmx_pack', 'Pack', 'Сжать'),
        ('fmx_unpack', 'Unpack here', 'Распаковать'),
        ('fmx_font', 'Font', 'Шрифт'),
        ('fmx_font_hint', 'The screen is redrawn right away', 'Экран перерисуется сразу'),
        ('fmx_font_cond', 'Narrow', 'Узкий'),
        ('fmx_w_light', 'Light', 'Тонкий'),
        ('fmx_w_regular', 'Regular', 'Обычный'),
        ('fmx_w_medium', 'Medium', 'Средний'),
        ('fmx_w_bold', 'Bold', 'Жирный'),
        ('fmx_enter_new', 'Enter a name for the new file or folder:', 'Введите название нового файла или папки:'),
        ('fmx_enter_rename', 'Enter a new name:', 'Введите новое название:'),
        ('fmx_enter_search', 'Enter a part of the name:', 'Введите часть названия для поиска:'),
        ('fmx_enter_perms', 'Enter permissions as digits, e.g. 755:', 'Введите права числом (например 755):'),
        ('fmx_save', 'Save', 'Сохранить'),
        ('fmx_unsaved', 'There are unsaved changes', 'Есть несохранённые изменения'), ('fmx_discard', 'Do not save', 'Не сохранять')):
    for lang, text in (('en', en), ('ru', ru)):
        edit(f'gui/theme/common/languages/{lang}.xml', sub1('</resources>', f'\t<string name="{name}">{text}</string>\n</resources>'))

# 22. Settings: a switch for root in adb. Recovery's adbd drops to the shell user
# when service.adb.root is 0, so the switch sets it and restarts adbd.
def adb_root(s):
    s = sub1('int DataManager::SetValue(const string& varName, const string& value, const int persist /* = 0 */)',
             '''static void apply_adb_root(void)
{
	const bool root = DataManager::GetIntValue("tw_adb_root") != 0;
	char current[PROPERTY_VALUE_MAX];
	property_get("service.adb.root", current, "1");
	// init.rc reads this to undo "adb root" typed on the computer
	property_set("twrp.adb.unroot", root ? "0" : "1");
	if ((strcmp(current, "0") != 0) == root)
		return;
	property_set("service.adb.root", root ? "1" : "0");
	if (!root)
		property_set("ctl.restart", "adbd");
}

int DataManager::SetValue(const string& varName, const string& value, const int persist /* = 0 */)''')(s)
    s = sub1('''	if (varName == "tw_storage_path") {
		SetBackupFolder();
	}''', '''	if (varName == "tw_storage_path") {
		SetBackupFolder();
	}
	if (varName == "tw_adb_root")
		apply_adb_root();''')(s)
    s = sub1('''	PartitionManager.Mount_All_Storage();
	update_tz_environment_variables();''', '''	PartitionManager.Mount_All_Storage();
	update_tz_environment_variables();
	apply_adb_root();''')(s)
    # next to the screen settings, outside the MTP #ifdef
    return sub1('mPersist.SetValue("tw_military_time", "0");',
                'mPersist.SetValue("tw_military_time", "0");\n\tmPersist.SetValue("tw_adb_root", "1");')(s)
edit('data.cpp', adb_root)
edit('etc/init.rc', sub1('''on property:service.adb.root=1
    restart adbd
''', '''on property:service.adb.root=1
    restart adbd

# root for adb is switched off in TWRP settings
on property:service.adb.root=1 && property:twrp.adb.unroot=1
    setprop service.adb.root 0
    restart adbd
'''))
def adb_root_setting(s):
    i = s.index('<page name="settings">')
    j = s.index('<listitem name="{@zip_sig_chk=', i)
    assert j < s.index('</page>', i)
    return s[:j] + ('<listitem name="{@adb_root_chk=Enable root access for adb}">\n'
                    '\t\t\t\t\t<data variable="tw_adb_root"/>\n\t\t\t\t</listitem>\n\t\t\t\t') + s[j:]
edit('gui/theme/common/portrait.xml', adb_root_setting)
for lang, label in (('en', 'Enable root access for adb'), ('ru', 'Включить root-доступ для adb')):
    edit(f'gui/theme/common/languages/{lang}.xml', lambda s: s.replace(
        '</resources>', f'\t<string name="adb_root_chk">{label}</string>\n\t</resources>'))

# several files at once: mark them in one folder, then copy, move, delete or set permissions
FMM_CPP = r"""
static int fm_multi()
{
	const std::string op = DataManager::GetStrValue("tw_fm_multi_op");
	const std::string dest = DataManager::GetStrValue("tw_file_location1");
	mode_t mode = 0;
	if (op == "chmod") {
		const std::string oct = DataManager::GetStrValue("tw_perm_oct");
		if (oct.size() < 3 || oct.size() > 4 || oct.find_first_not_of("01234567") != std::string::npos) {
			gui_print("Нужно 3 или 4 цифры от 0 до 7\n");
			return 1;
		}
		mode = strtol(oct.c_str(), NULL, 8);
	}
	int done = 0, skipped = 0;
	bool failed = false;
	for (const std::string& from : FmSel_Kept()) {
		struct stat st;
		// "/" and the folders directly in it are mount points
		bool root = from.find_last_of('/') == 0;
		if (lstat(from.c_str(), &st) != 0) {
			skipped++;
			continue;
		}
		int err = 0;
		if (op == "copy" || op == "move") {
			const std::string to = (dest == "/" ? "" : dest) + "/" + from.substr(from.find_last_of('/') + 1);
			if ((op == "move" && root) || lstat(to.c_str(), &st) == 0
					|| (dest + "/").compare(0, from.size() + 1, from + "/") == 0) {
				gui_print("Пропущено: %s\n", from.c_str());
				skipped++;
				continue;
			}
			err = op == "copy" ? fm_run({"cp", "-a", "--", from, to}) : fm_run({"mv", "--", from, to});
		} else if (op == "delete" || op == "chmod") {
			if (root) {
				gui_print("Пропущено: %s\n", from.c_str());
				skipped++;
				continue;
			}
			err = op == "delete" ? fm_run({"rm", "-rf", "--", from}) : fm_chmod(from, mode, false, false, true);
		} else {
			return 1;
		}
		if (err) {
			gui_print("Ошибка: %s\n", from.c_str());
			failed = true;
		} else {
			done++;
		}
	}
	gui_print("Выполнено: %i, пропущено: %i\n", done, skipped);
	return failed ? 1 : 0;
}

int GUIAction::fmmulti(std::string arg)
{
	if (arg == "open") {
		FmSel_Open(DataManager::GetStrValue("tw_file_location1"));
		gui_changePage("fm_multi");
	} else if (arg == "all") {
		FmSel_All(FmSel_Count() != FmSel_Entries().size());
	} else if (arg == "reload") {
		FmSel_Open(FmSel_Dir());
		gui_changePage("fm_multi");
	} else if (FmSel_Count() > 0) {
		FmSel_Keep();
		DataManager::SetValue("tw_fm_multi_op", arg);
		DataManager::SetValue("tw_fm_multi_n", (int)FmSel_Kept().size());
		if (arg.compare("delete") == 0) {
			gui_changePage("fm_multi_delete");
		} else if (arg == "chmod") {
			DataManager::SetValue("tw_perm_oct", "");
			gui_changePage("fm_multi_perms");
		} else {
			DataManager::SetValue("tw_file_location1", FmSel_Dir());
			gui_changePage("fm_multi_dest");
		}
	}
	return 0;
}
"""
edit('gui/objects.hpp', sub1('int fmperms(std::string arg);', 'int fmperms(std::string arg);\n\tint fmmulti(std::string arg);'))
edit('gui/action.cpp', sub1('ADD_ACTION(fmperms);', 'ADD_ACTION(fmperms);\n\t\tADD_ACTION(fmmulti);'))
edit('gui/action.cpp', sub1('int GUIAction::fmperms(', FMM_CPP.lstrip('\n') + '\nint GUIAction::fmperms('))
edit('gui/action.cpp', sub1('if (arg == "delete") {', 'if (arg == "multi") {\n\t\tstatus = fm_multi();\n\t} else if (arg == "moddelete") {\n\t\t// modules are deleted like files, with progress and a result page\n\t\tstatus = Mods_Delete(DataManager::GetIntValue("tw_mod_index")) ? 0 : 1;\n\t\tFmList_Changed();\n\t} else if (arg == "delete") {'))

def multi_pages(s):
    run = [('tw_back', 'fm_multi_back'), ('tw_action', 'fm'), ('tw_action_param', 'multi'), ('tw_action_text2', ''),
           ('tw_has_action2', '0'), ('tw_has_cancel', '0')]
    act = lambda title: ''.join(f'<action function="set">{k}={v}</action>' for k, v in
                                run + [('tw_action_text1', title), ('tw_complete_text1', title)]) + '<action function="page">action_page</action>'
    swipe = lambda title: f'<slider><text>{{@swipe_to_confirm=Swipe to Confirm}}</text><actions>{act(title)}</actions></slider>\n'
    small = lambda label, x, y, arg, w='main_button_half_height': btn(label, x, y, [('fmmulti', arg)], w)
    pages = ('<page name="fm_multi">\n' + head('{@fmx_multi=Select}', '%tw_fm_sel_dir%')
             + '<fmlist style="listbox"><placement x="%indent%" y="%row1_y%" w="%content_width%" h="860"/>'
             + '<icon folder="folder" file="file"/><check on="checkbox_true" off="checkbox_false"/><data mode="select"/></fmlist>\n'
             + '<text style="text_m"><placement x="%indent%" y="1134"/><text>{@fmx_marked=Marked}: %tw_fm_sel_n%</text></text>\n'
             + small('{@fmx_copy=Copy}', '%indent%', '1192', 'copy') + small('{@fmx_move=Move}', '%center_x%', '1192', 'move')
             + small('{@fmx_delete=Delete}', '%indent%', '1384', 'delete') + small('{@fmx_perms=Permissions}', '%center_x%', '1384', 'chmod')
             + small('{@fmx_all=Mark all}', '%indent%', '1576', 'all')
             + nav('filemanagerlist') + '</page>\n')
    pages += ('<page name="fm_multi_dest">\n' + head('{@fmx_where=Where to?}', '%tw_file_location1%')
              + '<fileselector style="fileselector"><placement x="%indent%" y="%row1_y%" w="%content_width%" h="1300"/>'
              + '<text>%tw_file_location1%</text><filter folders="1" files="0"/><path name="tw_file_location1" default="/"/>'
              + '<data name="tw_fm_dest"/><selection name="tw_fm_dest_sel"/></fileselector>\n'
              + swipe('{@fmx_multi=Select}') + nav('fm_multi') + '</page>\n')
    pages += ('<page name="fm_multi_delete">\n' + head('{@fmx_delete=Delete}', '{@fmx_marked=Marked}: %tw_fm_multi_n%')
              + '<text style="text_m_fail"><placement x="%indent%" y="%row2_y%"/><text>{@fmx_forever=This cannot be undone!}</text></text>\n'
              + swipe('{@fmx_delete=Delete}') + nav('fm_multi') + '</page>\n')
    pages += ('<page name="fm_multi_perms">\n' + head('{@fmx_perms=Permissions}', '{@fmx_marked=Marked}: %tw_fm_multi_n%')
              + caption('{@fmx_enter_perms=Enter permissions as digits, e.g. 755:}') + inp('tw_perm_oct', 4, '', '01234567')
              + btn('{@fmx_apply=Apply}', '%center_x%', '780', [(k, v) for k, v in
                    [('set', f'{a}={b}') for a, b in run + [('tw_action_text1', '{@fmx_perms=Permissions}'), ('tw_complete_text1', '{@fmx_perms=Permissions}')]] + [('page', 'action_page')]])
              + '<template name="keyboardtemplate"/>\n' + nav('fm_multi') + '</page>\n')
    # the folder is read again when coming back from an operation
    pages += '<page name="fm_multi_back">\n<template name="page"/>\n<action><condition var1="tw_busy" var2="0"/><action function="fmmulti">reload</action></action>\n</page>\n'
    i = s.index('<page name="filemanagerlist">')
    j = s.index('<fileselector', i)
    button = ('<button style="main_button_half_height"><placement x="%indent%" y="%row21a_y%"/>'
              '<text>{@fmx_multi=Select}</text><action function="fmmulti">open</action></button>\n')
    k = s.index('</page>', i)
    # the list ends above the button
    body = s[i:k].replace('h="%fileselector_filemanager_height%"', 'h="1150"')
    assert body != s[i:k]
    s = s[:i] + body + button + s[k:]
    return s.replace('<page name="filemanagerlist">', pages + '\t\t<page name="filemanagerlist">', 1)
edit('gui/theme/common/portrait.xml', multi_pages)

# 20. Recovery lock, notifications and the torch
import shutil
for name in ('twlock.cpp', 'twlock.hpp'):
    shutil.copy(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'files', 'gui', name), os.path.join(R, 'gui', name))
edit('gui/Android.bp', sub1('"listbox.cpp",', '"listbox.cpp",\n        "twlock.cpp",'))
edit('gui/objects.hpp', sub1('class GUIListBox : public GUIScrollList', """class GUILock : public GUIObject, public RenderObject, public ActionObject
{
public:
	GUILock(xml_node<>* node);
	virtual int Render(void);
	virtual int Update(void);
	virtual int NotifyTouch(TOUCH_STATE state, int x, int y);
	virtual void SetPageFocus(int inFocus);
protected:
	struct LockKey { int x, y, w, h, code; std::string label; };
	int Kind() const;
	std::string State() const;
	void Submit();
	void Press(const LockKey key);
	void Button(int x, int y, int w, int h, int code, const std::string& label);
	void BuildKeys();
	void Dot(int i, int& x, int& y) const;
	void Trace(int x, int y);
	void Text(int cx, int y, const std::string& s, FontResource* font, const COLOR& c, int max_w);
	int Notes(int y, size_t most);
	FontResource* mFont;
	FontResource* mBigFont;
	COLOR mTextColor, mBackColor, mKeyColor, mAccentColor;
	std::vector<LockKey> mKeys;
	std::string mEntry, mFirst, mMessage, mShown;
	int mMode, mStep, mType, mNewType, mShift, mPressed, mTouchX, mTouchY, mStartY;
	bool mSymbols, mRedraw, mDrawing, mDuress;
};

class GUIListBox : public GUIScrollList"""))
edit('gui/pages.cpp', sub1('else if (type == "listbox")', """else if (type == "lockscreen")
		{
			GUILock* element = new GUILock(child);
			mObjects.push_back(element);
			mRenders.push_back(element);
			mActions.push_back(element);
		}
		else if (type == "listbox")"""))
# something drawn by the page under an overlay must not come out on top of it
edit('gui/pages.cpp', sub1("""	ret = (mCurrentPage ? mCurrentPage->Update() : -1);
	if (ret < 0 || ret > 1)
		return ret;
""", """	ret = (mCurrentPage ? mCurrentPage->Update() : -1);
	if (ret < 0 || ret > 1)
		return ret;
	if (ret == 1 && !mOverlays.empty())
		return 2;
"""))

# the duress code: destroy the encryption keys and /data, then switch the phone off
WIPE_CPP = r"""
// works on the block device itself, so it does not matter whether /data can be read
static void destroy_device(const string& path)
{
	int fd = open(path.c_str(), O_RDWR | O_CLOEXEC);
	if (fd < 0) {
		LOGINFO("wipe: cannot open %s\n", path.c_str());
		return;
	}
	uint64_t size = 0;
	if (ioctl(fd, BLKGETSIZE64, &size) == 0 && size > 0) {
		uint64_t range[2] = {0, size};
		if (ioctl(fd, BLKSECDISCARD, &range) != 0 && ioctl(fd, BLKDISCARD, &range) != 0)
			LOGINFO("wipe: discard is not supported\n");
		// superblocks at the start and an encryption footer at the end are overwritten as well
		std::vector<char> zero(1 << 20, 0);
		const uint64_t head = std::min<uint64_t>(size, 64ULL << 20), tail = std::min<uint64_t>(size, 16ULL << 20);
		for (uint64_t at = 0; at < head; at += zero.size())
			if (pwrite(fd, zero.data(), std::min<uint64_t>(zero.size(), head - at), at) <= 0)
				break;
		for (uint64_t at = size - tail; at < size; at += zero.size())
			if (pwrite(fd, zero.data(), std::min<uint64_t>(zero.size(), size - at), at) <= 0)
				break;
		fsync(fd);
	}
	close(fd);
}

void Lock_Wipe()
{
	TWPartitionManager& pm = PartitionManager;
	pm.Panic_Wipe();
	sync();
	reboot(RB_POWER_OFF);
}

void TWPartitionManager::Panic_Wipe()
{
	Disable_MTP();
	// the keys first: they are small and gone in a moment
	TWPartition* metadata = Find_Partition_By_Path("/metadata");
	if (metadata != NULL)
		metadata->Mount(false);
	Mount_By_Path("/data", false);
	TWFunc::Exec_Cmd("rm -rf /metadata/vold /data/unencrypted /data/misc/vold", false);
	sync();
	TWPartition* data = Find_Partition_By_Path("/data");
	if (data == NULL)
		return;
	if (!data->UnMount(false))
		umount2("/data", MNT_DETACH);
	destroy_device(data->Primary_Block_Device);
	// an empty file system, so that the phone can start again
	Format_Data();
}
"""
edit('partitions.hpp', sub1('	int Format_Data();', '	void Panic_Wipe();                                                        // the duress code of the recovery lock\n	int Format_Data();'))
def wipe_code(s):
    head = '#include <linux/fs.h>\n#include <sys/ioctl.h>\n#include <sys/mount.h>\n#include <sys/reboot.h>\n#include <algorithm>\n#include <vector>\n#include "gui/twlock.hpp"\n'
    return head + s + WIPE_CPP
edit('partitionmanager.cpp', wipe_code)

def lock_blank(s):
    assert s.count('PageManager::ChangeOverlay("lock");') == 2
    s = s.replace('PageManager::ChangeOverlay("lock");', 'Lock_ScreenOff();')
    s = sub1("""	} else {
		resetTimerAndUnblank();
	}""", """	} else {
		resetTimerAndUnblank();
		Lock_ScreenOn();
	}""")(s)
    return sub1('#include "blanktimer.hpp"', '#include "blanktimer.hpp"\n#include "twlock.hpp"')(s)
edit('gui/blanktimer.cpp', lock_blank)

def lock_gui(s):
    s = sub1('InputHandler input_handler;', """InputHandler input_handler;

// a finger pulled down from the status bar opens the notifications
static bool shade_pull = false;""")(s)
    s = sub1("""	LOGEVENT("TOUCH_START: %d,%d\\n", x, y);
""", """	LOGEVENT("TOUCH_START: %d,%d\\n", x, y);
	shade_pull = y < 70 && !Lock_Active();
""")(s)
    s = sub1("""			if (state == AS_IN_ACTION_AREA)
			{
				LOGEVENT("TOUCH_DRAG: %d,%d\\n", x, y);""", """			if (shade_pull && y > 400)
			{
				shade_pull = false;
				state = AS_NO_ACTION;
				gui_changeOverlay("shade");
			}
			if (state == AS_IN_ACTION_AREA)
			{
				LOGEVENT("TOUCH_DRAG: %d,%d\\n", x, y);""")(s)
    # two presses of power in a row switch the torch
    s = sub1("""void InputHandler::process_EV_KEY(input_event& ev)\n{\n""", """void InputHandler::process_EV_KEY(input_event& ev)\n{\n	if (ev.code == KEY_POWER && ev.value == 1) {
		static double last = 0;
		timespec now;
		clock_gettime(CLOCK_MONOTONIC, &now);
		double seconds = now.tv_sec + now.tv_nsec / 1e9;
		if (seconds - last < 0.5) {
			Torch_Toggle();
			last = 0;
		} else {
			last = seconds;
		}
	}

""")(s)
    s = sub1("""	gGuiRunning = 1;
""", """	gGuiRunning = 1;

	static bool asked = false;
	if (!asked) {
		asked = true;
		PartitionManager.Mount_By_Path("/cache", false);
		Lock_Start();
	}
""")(s)
    return sub1('#include "blanktimer.hpp"', '#include "blanktimer.hpp"\n#include "twlock.hpp"')(s)
edit('gui/gui.cpp', lock_gui)

def lock_notes(s):
    s = sub1("""	DataManager::SetValue("tw_operation_state", 1);
	DataManager::SetValue(TW_ACTION_BUSY, 0);""", """	DataManager::SetValue("tw_operation_state", 1);
	DataManager::SetValue(TW_ACTION_BUSY, 0);
	Note_Operation(DataManager::GetStrValue("tw_operation"), operation_status != 0);""")(s)
    return '#include "twlock.hpp"\n' + s
edit('gui/action.cpp', lock_notes)

# a reloaded theme has no overlays, and a theme of the user may lack the lock page: put it back
edit('gui/pages.hpp', sub1('static int ChangeOverlay(std::string name);',
                           'static int ChangeOverlay(std::string name);\n\tstatic void KeepLock();'))
edit('gui/pages.hpp', sub1('Page* FindPage(std::string name);',
                           'Page* FindPage(std::string name);\n\tbool OnTop(Page* page) { return !mOverlays.empty() && mOverlays.back() == page; }'))
edit('gui/pages.cpp', lambda s: '#include "twlock.hpp"\n' + sub1('int PageManager::ChangeOverlay(std::string name)', """void PageManager::KeepLock()
{
	if (!Lock_Active() || !mCurrentSet)
		return;
	if (mCurrentSet->FindPage("locked") == NULL)
		ReloadPackage("TWRP", TWRES "ui.xml");
	Page* page = mCurrentSet ? mCurrentSet->FindPage("locked") : NULL;
	if (page && !mCurrentSet->OnTop(page))
		ChangeOverlay("locked");
}

int PageManager::ChangeOverlay(std::string name)""")(s))
edit('gui/gui.cpp', sub1('		blankTimer.checkForTimeout();\n', '		blankTimer.checkForTimeout();\n		PageManager::KeepLock();\n'))

def lock_pages(s):
    widget = lambda mode, h: (f'<lockscreen><placement x="0" y="0" w="1080" h="{h}"/><data mode="{mode}"/>'
                              '<font resource="font_m"/><bigfont resource="font_l"/>'
                              '<color text="%text_color%" background="%background_color%" key="#191B1F" accent="%accent_color%"/></lockscreen>\n')
    power = '<action><touch key="power"/><action function="togglebacklight"/></action>\n'
    keys = ''.join(f'<action><touch key="{k}"/><action function="page">{p}</action></action>\n'
                   for k, p in (('back', 'settings'), ('home', 'main')))
    pages = ('<page name="locked">\n' + widget('locked', 1920) + power + '</page>\n'
             '<page name="shade">\n' + widget('shade', 1920) + power
             + '<action><touch key="back"/><action function="overlay"/></action>\n</page>\n'
             '<page name="lock_setup">\n<template name="page"/>\n' + widget('setup', 1794).replace('y="0"', 'y="0"', 1)
             + keys + '</page>\n')
    i = s.index('<page name="settings">')
    j = s.index('</page>', i)
    button = ('<button style="main_button_half_height"><placement x="%indent%" y="%row18a_y%"/>'
              '<text>{@lock_btn=Screen lock}</text><icon resource="ic_lock"/>'
              '<action function="page">lock_setup</action></button>\n')
    used_icons.add('ic_lock')
    s = s[:j] + button + s[j:]
    return s.replace('<page name="settings">', pages + '\t\t<page name="settings">', 1)

# 21. An icon on every button and the look from theme.py. Must stay last: it covers the buttons added above.
import runpy, shutil
here = os.path.dirname(os.path.abspath(__file__))
icon_data = runpy.run_path(os.path.join(here, 'icons.py'))
look = runpy.run_path(os.path.join(here, 'theme.py'))
palettes = look['PALETTES']
used_icons = set()

def add_icons(s):
    def one(m):
        button = m.group(0)
        label = re.search(r'<text>(?:\{@(\w+)=[^}]*\}|([^<{%]+))</text>', button)
        image = 'main_button' in button
        if not label or not image or '<icon ' in button:
            return button
        key = label.group(1) or label.group(2)
        if 'button_quarter_width' in button:
            return button   # narrow choice chips: offsets, pattern size, +/-
        assert key in icon_data['KEYS'], f'button without an icon: {key}'
        kind = re.search(r'(?:style|resource)="(main_button\w*)"', button).group(1)
        big = kind == 'main_button'
        name = ('icb_' if big else 'ic_') + icon_data['KEYS'][key]
        extra = f'<icon resource="{name}"/>'
        if key in look['DANGEROUS']:
            name += '_red'
            extra = f'<icon resource="{name}"/>'
        used_icons.add(name)
        return button.replace(label.group(0), label.group(0) + extra)
    return re.sub(r'<button\b.*?</button>', one, s, flags=re.S)
edit('gui/theme/common/portrait.xml', add_icons)
assert used_icons, 'no buttons found'

# main menu: a card with the state of the phone, the buttons move down under it
def main_page(s):
    i = s.index('<page name="main2">')
    j = s.index('</page>', i)
    page = s[i:j]
    for old, new in (('%row2a_y%', '556'), ('%row8_y%', '844'), ('%row13a_y%', '1132'), ('%row19_y%', '1420')):
        assert page.count(f'y="{old}"') == 2, old
        page = page.replace(f'y="{old}"', f'y="{new}"')

    def when(*pairs):
        return '<conditions>' + ''.join(f'<condition var1="{v}" var2="{x}"/>' for v, x in pairs) + '</conditions>'

    # blocks of the card: a small name over a large value
    def cell(x, y, name, value, cond=(), color='%text_color%'):
        c = when(*cond) if cond else ''
        return (f'<text color="#A7A59F">{c}<font resource="font_s"/><placement x="{x}" y="{y}"/><text>{name}</text></text>\n'
                f'<text color="{color}">{c}<font resource="font_l"/><placement x="{x}" y="{y + 46}"/>'
                f'<text>{value}</text></text>\n')

    card = ''
    card += '<image><image resource="status_card2"/><placement x="36" y="272"/></image>\n'
    card += cell(112, 286, '{@st_battery=Battery}', '%tw_battery%')
    card += cell(548, 286, '{@st_data=Data}', '{@st_locked=Encrypted}',
                 [('tw_is_encrypted', 1), ('tw_is_decrypted', 0)], '%accent_color%')
    card += cell(548, 286, '{@st_data=Data}', '{@st_open=Decrypted}', [('tw_is_decrypted', 1)])
    card += cell(548, 286, '{@st_data=Data}', '{@st_plain=Not encrypted}', [('tw_is_encrypted', 0)])
    card += cell(112, 418, '{@st_internal=Internal storage}', '%tw_int_free%')
    card += cell(548, 418, '{@st_sd=SD card}', '%tw_sd_free%', [('tw_sd_home', 1)])
    card += cell(548, 418, '{@st_sd=SD card}', '{@st_no_card=Not inserted}', [('tw_sd_home', 0)])
    old = '<text>{@twrp_header=Team Win Recovery Project}</text>'
    assert page.count(old) == 1
    page = page.replace(old, '<text>TWRP</text>')
    page = re.sub(r'<text style="text_l">(\s*<placement[^>]*/>\s*<text>TWRP</text>)',
                  r'<text color="%accent_color%"><font resource="font_l"/>\1', page)
    # the card already shows the battery, so this screen gets a status bar without it
    page = page.replace('<template name="page"/>', '<template name="page_main"/>\n' + card, 1)
    return s[:i] + page + s[j:]
edit('gui/theme/common/portrait.xml', main_page)

# tiles stand one under another with the same small gap that separates the two columns
def compact(page_name, moves):
    def change(s):
        i = s.index(f'<page name="{page_name}">')
        j = s.index('</page>', i)
        page = s[i:j]
        for old, new in moves:
            assert f'y="{old}"' in page, (page_name, old)
            page = page.replace(f'y="{old}"', f'y="{new}"')
        return s[:i] + page + s[j:]
    edit('gui/theme/common/portrait.xml', change)

# Settings: choice of the accent colour
def palette_pages(s):
    i = s.index('<page name="settings">')
    j = s.index('</page>', i)
    button = ('<button style="main_button_half_height"><placement x="%indent%" y="%row21a_y%"/>'
              '<text>{@palette_btn=Colours}</text><icon resource="ic_palette"/>'
              '<action function="page">settings_palette</action></button>\n')
    used_icons.add('ic_palette')
    s = s[:j] + button + s[j:]
    page = ('<page name="settings_palette">\n<template name="page"/>\n'
            '<text style="text_l"><placement x="%col1_x_header%" y="%row3_header_y%"/><text>{@palette_btn=Colours}</text></text>\n')
    for n, key in enumerate(palettes):
        x = '%indent%' if n % 2 == 0 else '%center_x%'
        y = '%row2a_y%' if n < 2 else '%row8_y%'
        icon = f'icb_palette_{key}_fixed'
        page += (f'<button style="main_button"><placement x="{x}" y="{y}"/><text>{{@pal_{key}={palettes[key][2]}}}</text>'
                 f'<icon resource="{icon}"/><actions><action function="set">tw_palette={key}</action>'
                 '<action function="setpalette"/></actions></button>\n')
    page += ''.join(f'<action><touch key="{k}"/><action function="page">{p}</action></action>\n'
                    for k, p in (('back', 'settings'), ('home', 'main')))
    return s.replace('<page name="settings">', page + '</page>\n\t\t<page name="settings">', 1)
edit('gui/theme/common/portrait.xml', palette_pages)
edit('gui/theme/common/portrait.xml', lock_pages)

default = next(iter(palettes))
theme_src = os.path.join(here, 'files', 'theme')
images = f'{R}/gui/theme/portrait_hdpi/images'
for f in os.listdir(theme_src):
    # cards, tinted pictures, and only the icons that some button uses
    stem = f[:-4]
    if stem.startswith(('ic_', 'icb_')) and stem.rsplit('_', 1)[0] not in used_icons \
            and not stem.endswith('_red') and not stem.startswith('icb_palette_'):
        continue
    if stem.startswith(('ic_', 'icb_')) and stem.endswith('_red') and stem not in used_icons:
        continue
    shutil.copy(f'{theme_src}/{f}', f'{images}/{f}')

def resources(s):
    for name in look['TINTED'] + look['DRAWN'] + [look['ANIMATION']]:
        s, n = re.subn(rf'filename="{name}"', f'filename="{name}_{{pal}}"', s)
        assert n, name
    lines = ''
    for name in sorted(used_icons):
        filename = name if name.endswith('_red') else name + '_{pal}'
        lines += f'\t\t<image name="{name}" filename="{filename}" retainaspect="1"/>\n'
    for key in palettes:
        lines += f'\t\t<image name="icb_palette_{key}_fixed" filename="icb_palette_{key}" retainaspect="1"/>\n'
    for name in ('status_card2',):
        lines += f'\t\t<image name="{name}" filename="{name}"/>\n'
    s = sub1('<image name="main_button" filename="main_button"/>',
             '<image name="main_button" filename="main_button"/>\n' + lines)(s)
    for name, value in (('background_color', look['BACKGROUND']), ('fileselector_linecolor', '#2A2D33'),
                        ('accent_color', palettes[default][0]), ('highlight', palettes[default][0]),
                        ('accent_color_semitransparent', palettes[default][0] + '30')):
        s, n = re.subn(rf'<variable name="{name}" value="[^"]*"/>', f'<variable name="{name}" value="{value}"/>', s)
        assert n == 1, name
    s = sub1('<image name="folder" filename="folder"/>', '<image name="folder" filename="folder_{pal}"/>')(s) \
        if '<image name="folder" filename="folder"/>' in s else \
        re.sub(r'(<image name="folder" filename=)"folder"', r'\1"folder_{pal}"', s)
    assert 'folder_{pal}' in s
    # a dark header like the rest of the screen instead of a solid accent bar
    s, n = re.subn(r'<fill color="%accent_color%">(\s*<placement x="0" y="0" w="%screen_width%" h="%header_height%"/>)',
                   r'<fill color="%background_color%">\1', s)
    assert n >= 1
    # the keyboards: cards on the common ground
    s = s.replace('<background color="#111111"/>', f'<background color="{look["BACKGROUND"]}"/>')
    s, n = re.subn(r'(<key-(?:alphanumeric|other) color=)"#111111"', rf'\1"{look["CARD"]}"', s)
    assert n >= 2
    s = s.replace('textcolor="#5b5b5bff"', f'textcolor="{look["MUTED"]}"')
    return s.replace('#0090CA80', '#FFFFFF40')
edit('gui/theme/portrait_hdpi/ui.xml', resources)

def main_status_bar(s):
    m = re.search(r'<template name="page">.*?</template>', s, re.S)
    copy, n = m.group(0), 0
    for text in re.findall(r'<text\b[^>]*>(?:(?!<text\b).)*?<text>\{@battery_pct=[^<]*</text>\s*</text>', copy, re.S):
        copy = copy.replace(text, '')
        n += 1
    assert n == 2, n
    copy = copy.replace('<template name="page">', '<template name="page_main">')
    return s[:m.end()] + '\n\n\t\t' + copy + s[m.end():]
edit('gui/theme/portrait_hdpi/ui.xml', main_status_bar)

# the swipe caption is centred in the part of the track the knob does not cover
edit('gui/slider.cpp', sub1('//LOGINFO("mRenderW: %i mTouchW: %i\\n", mRenderW, mTouchW);',
	'if (sSliderLabel && sTouch && sTouch->GetResource()) {\n'
	'\t\tint w, h;\n'
	'\t\tsSliderLabel->GetCurrentBounds(w, h);\n'
	'\t\tsSliderLabel->SetRenderPos(mRenderX + (mRenderW + sTouchW) / 2, mRenderY + (mRenderH - h) / 2);\n'
	'\t\tsSliderLabel->SetMaxWidth(mRenderW - sTouchW);\n'
	'\t}'))

def list_arrows(s):
    s, n = re.subn(r'(<style name="advanced_listbox">.*?<icon )selected="handle" unselected="handle"',
                   r'\1selected="list_arrow" unselected="list_arrow"', s, flags=re.S)
    assert n == 1
    return s

def sd_warning(s):
    for name, old, new in (('part_sd_lose', '%row18_y%', '%row19_y%'), ('part_sd_undo', '%row19_y%', '%row20_y%')):
        s, n = re.subn(r'<placement x="%center_x%" y="' + old + r'" placement="5"/>(\s*<text>\{@' + name + ')',
                       '<placement x="%center_x%" y="' + new + r'" placement="5"/>\1', s)
        assert n == 1, name
    return s

def arrow_resource(s):
    return sub1('<image name="status_card2"', '<image name="list_arrow" filename="list_arrow"/>\n\t\t<image name="status_card2"')(s)

edit('gui/theme/common/portrait.xml', lambda s: sd_warning(list_arrows(s)))
edit('gui/theme/portrait_hdpi/ui.xml', arrow_resource)

# while the knob is being dragged the caption would run into it, so it is not drawn
edit('gui/slider.cpp', sub1('if (sSliderLabel) {\n\t\tint ret = sSliderLabel->Render();',
	'if (sSliderLabel && sCurTouchX <= mRenderX) {\n\t\tint ret = sSliderLabel->Render();'))

# tabs: cards instead of accent bars
def tabs(s):
    def one(m):
        return m.group(0).replace('<fill color="%accent_color%"', f'<fill color="{look["CARD"]}"')
    s, n = re.subn(r'<template name="tabs_\w+">.*?</template>', one, s, flags=re.S)
    assert n
    return s
edit('gui/theme/portrait_hdpi/ui.xml', tabs)

for lang, col in (('ru', 1), ('en', 2)):
    words = [('palette_btn', 'Цвета', 'Colours'), ('st_battery', 'Уровень батареи', 'Battery level'),
             ('st_internal', 'Внутреннее хранилище', 'Internal storage'), ('st_sd', 'SD-карта', 'SD card'),
             ('st_no_card', 'Не вставлена', 'Not inserted'),
             ('lock_btn', 'Блокировка', 'Screen lock'),
             ('fmx_multi', 'Выделить', 'Select'), ('fmx_move', 'Переместить', 'Move'),
             ('fmx_marked', 'Отмечено', 'Marked'), ('fmx_all', 'Отметить всё', 'Mark all'), ('fmx_where', 'Куда?', 'Where to?'),
             ('reload_note1', 'Заново загружает оформление TWRP.', 'Loads the look of TWRP again.'),
             ('reload_note2', 'Своя тема TWRP/theme/ui.zip, если есть,', 'Your own theme TWRP/theme/ui.zip if it'),
             ('reload_note3', 'загрузится вместо встроенной.', 'exists, otherwise the built-in one.'),
             ('reload_note4', 'Файлы и настройки не меняются.', 'Files and settings are not changed.'),
             ('fmx_dirs_count', 'Папок', 'Folders'), ('fmx_files_count', 'файлов', 'files'),
             ('st_data', 'Раздел /data', '/data partition'), ('st_locked', 'Зашифрован', 'Encrypted'),
             ('st_open', 'Расшифрован', 'Decrypted'), ('st_plain', 'Не зашифрован', 'Not encrypted')]
    words += [(f'pal_{k}', v[1], v[2]) for k, v in palettes.items()]
    extra = ''.join(f'\t<string name="{w[0]}">{w[col]}</string>\n' for w in words)
    if lang == 'ru':
        def short(s):
            for key, text in (('backup_btn', 'Бэкап'), ('decrypt_users', 'Пользователи'),
                              ('fm_open_terminal_btn', 'Терминал здесь'), ('change_fs_btn', 'Файловая система'),
                              ('repair_btn', 'Починить ФС')):
                s, n = re.subn(rf'(<string name="{key}">)[^<]*(</string>)', rf'\g<1>{text}\g<2>', s)
                assert n == 1, key
            return s
        edit('gui/theme/common/languages/ru.xml', short)
    edit(f'gui/theme/common/languages/{lang}.xml', lambda s: s.replace('</resources>', extra + '\t</resources>'))

# information that cannot be read is shown as "unknown" instead of nothing; only texts on
# screen do this, so that actions and conditions keep getting the empty value
UNKNOWN_HELPER = '''static bool gui_is_info_var(const std::string& var)
{
	static const char* const names[] = {
		"tw_battery", "tw_cpu_temp", "tw_version", "tw_int_free", "tw_sd_free",
		"tw_storage_display_name", "tw_storage_free_size", "tw_partition_name",
		"tw_partition_mount_point", "tw_partition_file_system", "tw_partition_size",
		"tw_partition_used", "tw_partition_free", "tw_partition_backup_size", "tw_active_slot",
		"tw_restore_file_date", "tw_sdext_size", "tw_swap_size", "tw_fm_new_n", "tw_fm_new_size",
		"tw_fm_old_n", "tw_fm_old_size",
	};
	for (const char* name : names)
		if (var == name)
			return true;
	return false;
}

static std::string gui_parse(std::string str, bool shown)
{'''

def unknown_values(s):
    s = sub1('std::string gui_parse_text(std::string str)\n{', UNKNOWN_HELPER)(s)
    s = sub1('''			else if (DataManager::GetValue(var, value) == 0)
				str.insert(next, value);''', '''			else {
				bool found = DataManager::GetValue(var, value) == 0;
				if (shown && gui_is_info_var(var) && (!found || value.empty() || value == "-")) {
					value = "unknown";
					// a unit after it says nothing
					for (const char* unit : { "MB", " MB", " \\xc2\\xb0""C" })
						if (str.compare(next, strlen(unit), unit) == 0) {
							str.erase(next, strlen(unit));
							break;
						}
					str.insert(next, value);
				} else if (found) {
					str.insert(next, value);
				}
			}''')(s)
    return sub1('std::string gui_lookup(const std::string& resource_name, const std::string& default_value) {', '''std::string gui_parse_text(std::string str)
{
	return gui_parse(str, false);
}

std::string gui_display_text(std::string str)
{
	return gui_parse(str, true);
}

std::string gui_lookup(const std::string& resource_name, const std::string& default_value) {''')(s)
edit('gui/gui.cpp', unknown_values)
edit('gui/gui.hpp', sub1('std::string gui_parse_text(std::string inText);',
                         'std::string gui_parse_text(std::string inText);\nstd::string gui_display_text(std::string inText);'))

def shown_texts(s):
    assert s.count('gui_parse_text(mText)') == 4
    return s.replace('gui_parse_text(mText)', 'gui_display_text(mText)')
edit('gui/text.cpp', shown_texts)

# the palette is applied while the theme loads: {pal} in picture names and the accent colours
keys = ', '.join(f'"{k}"' for k in palettes)
table = ''.join(f'\t\t{{ "{k}", "{v[0]}" }},\n' for k, v in palettes.items())
edit('gui/pages.cpp', sub1('int PageSet::Load(LoadingContext& ctx, const std::string& filename)', '''struct Palette { const char* key; const char* accent; };
static const Palette kPalettes[] = {
''' + table + '''};
static std::string loaded_palette;

static const Palette& current_palette()
{
	std::string key = DataManager::GetStrValue("tw_palette");
	for (const Palette& p : kPalettes)
		if (key == p.key)
			return p;
	return kPalettes[0];
}

std::string gui_palette_key()
{
	return current_palette().key;
}

// the chosen typeface stands in for the theme's own; languages with their own fonts keep them
std::string gui_font_file(const std::string& file, int* percent)
{
	*percent = 100;
	if (file != "RobotoCondensed-Regular.ttf")
		return file;
	std::string family = DataManager::GetStrValue("tw_font");
	std::string weight = DataManager::GetStrValue("tw_font_weight");
	if (family != "roboto" && family != "source")
		family = "condensed";
	if (weight != "light" && weight != "medium" && weight != "bold")
		weight = "regular";
	// the wider faces are set a little smaller so that long labels still fit
	if (family == "roboto")
		*percent = weight == "bold" ? 87 : 90;
	else if (family == "source")
		*percent = weight == "bold" ? 92 : 95;
	else if (weight == "bold")
		*percent = 96;
	else if (weight == "regular")
		return file;
	return "tw_" + family + "_" + weight + ".ttf";
}

static std::string current_look()
{
	int percent;
	return std::string(current_palette().key) + " " + gui_font_file("RobotoCondensed-Regular.ttf", &percent);
}

// the settings file is read after the theme: load the theme again if its colours are others
void gui_palette_sync()
{
	if (!loaded_palette.empty() && loaded_palette != current_look())
		PageManager::RequestReload();
}

static void apply_palette()
{
	const Palette& p = current_palette();
	loaded_palette = current_look();
	DataManager::SetValue("accent_color", p.accent);
	DataManager::SetValue("highlight", p.accent);
	DataManager::SetValue("accent_color_semitransparent", std::string(p.accent) + "30");
}

int PageSet::Load(LoadingContext& ctx, const std::string& filename)'''))
edit('gui/pages.cpp', sub1('''		LoadVariables(child);

	LOGINFO("Loading mouse cursor...\\n");''', '''		LoadVariables(child);
	if (isMain)
		apply_palette();

	LOGINFO("Loading mouse cursor...\\n");'''))
edit('gui/resources.cpp', sub1('''	bool retain_aspect = (node->first_attribute("retainaspect") != NULL);
	// the value does not matter, if retainaspect is present, we assume that we want to retain it
	LoadImage(pZip, file, &temp_surface);''', '''	bool retain_aspect = (node->first_attribute("retainaspect") != NULL);
	// the value does not matter, if retainaspect is present, we assume that we want to retain it
	with_palette(file);
	LoadImage(pZip, file, &temp_surface);'''))
def animation(s):
    a = 'AnimationResource::AnimationResource(xml_node<>* node, ZipArchiveHandle pZip)'
    i = s.index(a)
    j = s.index('for (;;)', i)
    s = s[:j] + 'with_palette(file);\n\t' + s[j:]
    return sub1('ImageResource::ImageResource(', '''std::string gui_palette_key();

// "{pal}" in a picture name stands for the chosen palette
static void with_palette(std::string& file)
{
	size_t at = file.find("{pal}");
	if (at != std::string::npos)
		file.replace(at, 5, gui_palette_key());
}

ImageResource::ImageResource(''')(s)
edit('gui/resources.cpp', animation)

edit('gui/objects.hpp', sub1('int adbsideload(std::string arg);', 'int adbsideload(std::string arg);\n\tint setpalette(std::string arg);'))
edit('gui/action.cpp', sub1('ADD_ACTION(reload);', 'ADD_ACTION(reload);\n\t\tADD_ACTION(setpalette);'))
edit('gui/action.cpp', sub1('''		DataManager::ResetDefaults();
		PartitionManager.Update_System_Details();''', '''		DataManager::ResetDefaults();
		gui_palette_sync();
		PartitionManager.Update_System_Details();'''))
edit('gui/action.cpp', sub1('int GUIAction::reload(std::string arg __unused)', '''void gui_palette_sync();

int GUIAction::setpalette(std::string arg __unused)
{
	DataManager::Flush();   // the reload reads the settings file again
	PageManager::RequestReload();
	return 0;
}

int GUIAction::reload(std::string arg __unused)'''))
edit('gui/action.cpp', sub1('int GUIAction::restoredefaultsettings(', 'void gui_palette_sync();\n\nint GUIAction::restoredefaultsettings('))
edit('data.cpp', sub1('int DataManager::SetValue(const string& varName, const string& value, const int persist /* = 0 */)',
                      'void gui_palette_sync();\n\nint DataManager::SetValue(const string& varName, const string& value, const int persist /* = 0 */)'))
edit('data.cpp', sub1('''	update_tz_environment_variables();
	apply_adb_root();''', '''	update_tz_environment_variables();
	apply_adb_root();
	gui_palette_sync();'''))
edit('data.cpp', sub1('mPersist.SetValue("tw_adb_root", "1");',
                      f'mPersist.SetValue("tw_adb_root", "1");\n\tmPersist.SetValue("tw_palette", "{default}");\n\tmPersist.SetValue("tw_font", "condensed");\n\tmPersist.SetValue("tw_font_weight", "regular");'))

# the icon sits over the label on tall buttons, beside it on low ones
edit('gui/objects.hpp', sub1('''	GUIImage* mButtonImg;
	ImageResource* mButtonIcon;''', '''	void LayoutIcon();
	GUIImage* mButtonImg;
	ImageResource* mButtonIcon;'''))
edit('gui/button.cpp', sub1('int GUIButton::Render(void)\n{', '''void GUIButton::LayoutIcon()
{
	if (!mButtonIcon || !mButtonIcon->GetResource() || !mButtonLabel || TextPlacement == TEXT_ONLY_RIGHT)
		return;

	const int gap = 16, margin = 28;
	int tw = 0, th = 0;
	mButtonLabel->GetCurrentBounds(tw, th);
	int textX, textY, maxWidth;
	if (mRenderH >= 240) {
		// tall card: icon in the top left corner, the label under it at the left
		maxWidth = mRenderW - 2 * 60;
		if (tw > maxWidth)
			tw = maxWidth;
		mIconX = mRenderX + 60;
		mIconY = mRenderY + 56;
		textX = mIconX + tw / 2;
		textY = mRenderY + mRenderH - 58 - th / 2;
	} else if (tw <= mRenderW - 2 * margin - mIconW - gap) {
		maxWidth = mRenderW - 2 * margin - mIconW - gap;
		mIconX = mRenderX + (mRenderW - (mIconW + gap + tw)) / 2;
		mIconY = mRenderY + (mRenderH - mIconH) / 2;
		textX = mIconX + mIconW + gap + tw / 2;
		textY = mRenderY + mRenderH / 2;
	} else {
		// too long to stand beside the icon: put it underneath
		maxWidth = mRenderW - 2 * 44;
		mIconX = mRenderX + (mRenderW - mIconW) / 2;
		mIconY = mRenderY + 42;
		textX = mRenderX + mRenderW / 2;
		textY = mRenderY + 128;
	}
	mTextX = textX;
	mTextY = textY;
	mButtonLabel->scaleWidth = 1;
	mButtonLabel->SetMaxWidth(maxWidth);
	mButtonLabel->SetRenderPos(textX, textY);
}

int GUIButton::Render(void)
{'''))
edit('gui/button.cpp', sub1('''	if (mButtonIcon && mButtonIcon->GetResource())
		gr_blit''', '''	LayoutIcon();
	if (mButtonIcon && mButtonIcon->GetResource())
		gr_blit'''))

# 23. No Russian text in the code: every message goes through the language files. Must stay last.
strings = runpy.run_path(os.path.join(here, 'strings.py'))['STRINGS']

def look(key):
    return f'gui_lookup("{key}", "{[s for s in strings if s[0] == key][0][1]}")'

def translate(s):
    for key, en, ru in strings:
        if key.startswith('unit_'):
            continue
        call = look(key)
        # a message printed as it is
        s = re.sub(r'gui_print\("%s\\n"\)' % re.escape(ru), lambda m: f'gui_print("%s\\n", {call}.c_str())', s)
        s = re.sub(r'gui_print_color\("(\w+)", "%s\\n"\)' % re.escape(ru),
                   lambda m: f'gui_print_color("{m.group(1)}", "%s\\n", {call}.c_str())', s)
        # a format with arguments
        s = s.replace(f'"{ru}\\n",', f'({call} + "\\n").c_str(),')
        if key == 'fmm_first_only':
            s = s.replace(f'"{ru}" : ""', f'{call} : std::string()').replace(
                'found >= 200 ? ' + call + ' : std::string())', '(found >= 200 ? ' + call + ' : std::string()).c_str())')
        else:
            s = s.replace(f'"{ru}"', call)
    units = '{ "Б", "КБ", "МБ", "ГБ" }'
    if units in s:
        s = s.replace('const char* units[] = ' + units,
                      'const std::string units[] = { ' + ', '.join(look(k) for k in ('unit_b', 'unit_kb', 'unit_mb', 'unit_gb')) + ' }')
        s = s.replace('v, units[u]);', 'v, units[u].c_str());')
    if 'gui_lookup(' in s and '"gui.hpp"' not in s and 'gui/gui.hpp' not in s:
        first = s.index('#include')
        s = s[:first] + '#include "gui/gui.hpp"\n' + s[first:]
    return s

compact('reboot', (('%row8_y%', '640'), ('%row13a_y%', '928'), ('%row18a_y%', '1216'), ('%row17_y%', '1524'), ('%row19_y%', '1580')))
compact('advanced', (('%row8_y%', '640'), ('%row13a_y%', '928'), ('%row17_y%', '1144')))

# 21. control with the hardware keys
for name in ('twkeys.cpp', 'twkeys.hpp'):
    shutil.copy(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'files', 'gui', name), os.path.join(R, 'gui', name))
edit('gui/Android.bp', sub1('"listbox.cpp",', '"listbox.cpp",\n        "twkeys.cpp",'))

def keys_objects(s):
    s = sub1('#include "gui/placement.h"', '#include "gui/placement.h"\n#include "twkeys.hpp"')(s)
    s = sub1('virtual int NotifyKey(int key __unused, bool down __unused) { return 1; }',
             'virtual int NotifyKey(int key __unused, bool down __unused) { return 1; }\n\n'
             '\t// what the hardware keys can press here\n'
             '\tvirtual void KeyTargets(std::vector<KeyTarget>& out __unused) {}')(s)
    for cls in ('GUIButton', 'GUICheckbox', 'GUIScrollList', 'GUISlider', 'GUIKeyboard', 'GUISliderValue', 'GUILock'):
        k = re.search(r'class %s ?: [^\n]*\n\{\npublic:\n' % cls, s).end()
        extra = '\tvirtual void KeyTargets(std::vector<KeyTarget>& out);\n'
        if cls == 'GUIScrollList':
            extra += '\tvirtual void KeyBox(std::vector<KeyTarget>& out __unused, const KeyTarget& row __unused) {}\n'
        s = s[:k] + extra + s[k:]
    k = re.search(r'class GUIFmList : public GUIScrollList\n\{\npublic:\n', s).end()
    return s[:k] + '\tvirtual void KeyBox(std::vector<KeyTarget>& out, const KeyTarget& row);\n' + s[k:]
edit('gui/objects.hpp', keys_objects)

edit('gui/pages.hpp', sub1('static void KeepLock();', 'static void KeepLock();\n\tstatic Page* KeyPage();'))
edit('gui/pages.hpp', sub1('bool OnTop(Page* page)', 'Page* Top() { return mOverlays.empty() ? mCurrentPage : mOverlays.back(); }\n\tbool OnTop(Page* page)'))
edit('gui/pages.hpp', sub1('class Page\n{\npublic:\n', 'class Page\n{\npublic:\n\tconst std::vector<ActionObject*>& Actions() { return mActions; }\n'))
edit('gui/pages.cpp', sub1('int PageManager::Render(void)', 'Page* PageManager::KeyPage()\n{\n\treturn mCurrentSet ? mCurrentSet->Top() : NULL;\n}\n\nint PageManager::Render(void)'))
edit('gui/pages.cpp', sub1('int res = (mCurrentSet ? mCurrentSet->Render() : -1);\n',
                           'int res = (mCurrentSet ? mCurrentSet->Render() : -1);\n\tKeys_Draw();\n'))
edit('gui/pages.cpp', sub1('int res = (mCurrentSet ? mCurrentSet->Update() : -1);\n',
                           'int res = (mCurrentSet ? mCurrentSet->Update() : -1);\n'
                           '\t// the frame lies over the page, so a partly redrawn page is drawn whole\n'
                           '\tif (Keys_Dirty() || (res > 0 && Keys_Active()))\n\t\tres = 2;\n'))

def keys_gui(s):
    s = sub1('if (ev.code == KEY_POWER && ev.value == 1) {\n\t\tstatic double last = 0;',
             'if (ev.code == KEY_POWER && ev.value == 1 && !Keys_Active()) {\n\t\tstatic double last = 0;')(s)
    s = sub1('''			last = seconds;
		}
	}
''', '''			last = seconds;
		}
	}
	if (Keys_Event(ev.code, ev.value)) {
		key_status = KS_NONE;
		return;
	}
''')(s)
    s = sub1('shade_pull = y < 70 && !Lock_Active();', 'Keys_Off();\n\tshade_pull = y < 70 && !Lock_Active();')(s)
    return sub1('#include "twlock.hpp"', '#include "twlock.hpp"\n#include "twkeys.hpp"')(s)
edit('gui/gui.cpp', keys_gui)


# 22. choice of the typeface and its weight
fonts_src = os.path.join(here, 'files', 'fonts')
for f in os.listdir(fonts_src):
    shutil.copy(os.path.join(fonts_src, f), f'{R}/gui/theme/common/fonts/{f}')
edit('gui/resources.cpp', sub1('void FontResource::LoadFont(xml_node<>* node, ZipArchiveHandle pZip)',
    'std::string gui_font_file(const std::string& file, int* percent);\n\n'
    'void FontResource::LoadFont(xml_node<>* node, ZipArchiveHandle pZip)'))
def font_load(s):
    i = s.index('void FontResource::LoadFont(xml_node<>* node')
    j = s.index('void FontResource::DeleteFont', i) if 'void FontResource::DeleteFont' in s[i:] else s.index('void FontResource::Override', i)
    part = s[i:j]
    part = sub1('file = attr->value();', 'int percent = 100;\n\tfile = gui_font_file(attr->value(), &percent);')(part)
    part, n = re.subn(r'gr_ttf_loadFont\((\w+(?:\.\w+\(\))?), font_size, dpi\)', r'gr_ttf_loadFont(\1, font_size * percent / 100, dpi)', part)
    assert n == 2, n
    return s[:i] + part + s[j:]
edit('gui/resources.cpp', font_load)

def font_pages(s):
    i = s.index('<page name="settings">')
    j = s.index('</page>', i)
    button = ('<button style="main_button_half_height"><placement x="%center_x%" y="%row21a_y%"/>'
              '<text>{@fmx_font=Font}</text><icon resource="ic_language"/>'
              '<action function="page">settings_font</action></button>\n')
    s = s[:j] + button + s[j:]
    page = ('<page name="settings_font">\n<template name="page"/>\n'
            '<text style="text_l"><placement x="%col1_x_header%" y="%row3_header_y%"/><text>{@fmx_font=Font}</text></text>\n'
            '<text style="text_m"><placement x="%col1_x_header%" y="%row4_header_y%"/><text>{@fmx_font_hint=The screen is redrawn right away}</text></text>\n')
    def choice(x, y, variable, value, label):
        # the chosen entry carries the tick
        out = ''
        for chosen, icon in ((True, 'ic_ok'), (False, 'ic_language' if variable == 'tw_font' else 'ic_rename')):
            op = '=' if chosen else '!='
            out += (f'<button style="main_button_half_height"><condition var1="{variable}" op="{op}" var2="{value}"/>'
                    f'<placement x="{x}" y="{y}"/><text>{label}</text><icon resource="{icon}"/><actions>'
                    f'<action function="set">{variable}={value}</action><action function="setpalette"/></actions></button>\n')
        return out
    page += choice('%indent%', '%row5_y%', 'tw_font', 'condensed', '{@fmx_font_cond=Narrow}')
    page += choice('%center_x%', '%row5_y%', 'tw_font', 'roboto', 'Roboto')
    page += choice('%indent%', '%row8_y%', 'tw_font', 'source', 'Source Sans')
    page += choice('%indent%', '%row11_y%', 'tw_font_weight', 'light', '{@fmx_w_light=Light}')
    page += choice('%center_x%', '%row11_y%', 'tw_font_weight', 'regular', '{@fmx_w_regular=Regular}')
    page += choice('%indent%', '%row14_y%', 'tw_font_weight', 'medium', '{@fmx_w_medium=Medium}')
    page += choice('%center_x%', '%row14_y%', 'tw_font_weight', 'bold', '{@fmx_w_bold=Bold}')
    page += ''.join(f'<action><touch key="{k}"/><action function="page">{p}</action></action>\n'
                    for k, p in (('back', 'settings'), ('home', 'main')))
    return s.replace('<page name="settings">', page + '</page>\n\t\t<page name="settings">', 1)
edit('gui/theme/common/portrait.xml', font_pages)

# 23. packing and unpacking in the file manager
for name in ('twarc.cpp', 'twarc.hpp'):
    shutil.copy(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'files', 'gui', name), os.path.join(R, 'gui', name))
edit('gui/Android.bp', sub1('"listbox.cpp",', '"listbox.cpp",\n        "twarc.cpp",'))
edit('gui/action.cpp', lambda s: '#include "twarc.hpp"\n' + sub1('int GUIAction::fmmulti(std::string arg)', r"""static int fm_archive(const std::string& arg)
{
	std::vector<std::string> paths;
	if (DataManager::GetIntValue("tw_fm_arc_multi"))
		paths = FmSel_Kept();
	else
		paths.push_back(DataManager::GetStrValue("tw_filename1"));
	std::string out;
	gui_print("Подождите, это может занять время\n");
	const int result = arg == "unpack" ? Arc_Unpack(paths.empty() ? "" : paths[0], out)
			: Arc_Pack(paths, arg == "arczip" ? ARC_ZIP : arg == "arctar" ? ARC_TAR : ARC_TGZ, out);
	if (result == ARC_OK)
		gui_print("Создано: %s\n", out.c_str());
	else if (result == ARC_NOT_ARCHIVE)
		gui_print("Это не архив\n");
	else if (result == ARC_NO_TOOL)
		gui_print("В этой сборке нет нужной программы, попробуйте TAR.GZ\n");
	else
		gui_print("Не получилось (мало места или повреждённый архив)\n");
	return result != ARC_OK;
}

int GUIAction::fmmulti(std::string arg)""")(s))
edit('gui/action.cpp', sub1('if (arg == "multi") {\n\t\tstatus = fm_multi();',
    'if (arg == "arczip" || arg == "arctgz" || arg == "arctar" || arg == "unpack") {\n\t\tstatus = fm_archive(arg);\n\t} else if (arg == "multi") {\n\t\tstatus = fm_multi();'))
edit('gui/action.cpp', sub1('if (arg.compare("delete") == 0) {\n\t\t\tgui_changePage("fm_multi_delete");',
    'if (arg == "archive") {\n\t\t\tDataManager::SetValue("tw_fm_arc_multi", 1);\n\t\t\tgui_changePage("fm_archive");\n\t\t} else if (arg.compare("delete") == 0) {\n\t\t\tgui_changePage("fm_multi_delete");'))

def archive_pages(s):
    def button(x, y, icon, label, action, cond=''):
        return (f'<button style="main_button_half_height">{cond}<placement x="{x}" y="{y}"/><text>{label}</text>'
                f'<icon resource="{icon}"/><actions>{action}</actions></button>\n')
    def start(param, title):
        return ''.join(f'<action function="set">{k}={v}</action>' for k, v in (
            ('tw_back', 'filemanagerlist'), ('tw_action', 'fm'), ('tw_action_param', param),
            ('tw_action_text1', title), ('tw_action_text2', ''), ('tw_complete_text1', title),
            ('tw_has_action2', '0'), ('tw_has_cancel', '0'))) + '<action function="page">action_page</action>'
    i = s.index('<page name="filemanageroptions">')
    j = s.index('</page>', i)
    s = s[:j] + button('%indent%', '%row17_y%', 'ic_zip', '{@fmx_archive=Archive}',
                       '<action function="set">tw_fm_arc_multi=0</action><action function="page">fm_archive</action>') + s[j:]
    i = s.index('<page name="fm_multi">')
    j = s.index('</page>', i)
    s = s[:j] + button('%center_x%', '1576', 'ic_zip', '{@fmx_pack=Pack}', '<action function="fmmulti">archive</action>') + s[j:]
    page = ('<page name="fm_archive">\n<template name="page"/>\n'
            '<text style="text_l"><placement x="%col1_x_header%" y="%row3_header_y%"/><text>{@fmx_archive=Archive}</text></text>\n'
            '<text style="text_m"><condition var1="tw_fm_arc_multi" var2="0"/><placement x="%indent%" y="%row2_y%"/><text>%tw_filename1%</text></text>\n'
            '<text style="text_m"><condition var1="tw_fm_arc_multi" var2="1"/><placement x="%indent%" y="%row2_y%"/><text>{@fmx_marked=Marked}: %tw_fm_multi_n%</text></text>\n')
    page += button('%indent%', '%row5_y%', 'ic_zip', 'ZIP', start('arczip', '{@fmx_pack=Pack}'))
    page += button('%center_x%', '%row5_y%', 'ic_zip', 'TAR.GZ', start('arctgz', '{@fmx_pack=Pack}'))
    # only a single file can be an archive to unpack
    page += button('%indent%', '%row8_y%', 'ic_open', '{@fmx_unpack=Unpack here}', start('unpack', '{@fmx_unpack=Unpack here}'),
                   '<condition var1="tw_fm_arc_multi" var2="0"/><condition var1="tw_fm_isfolder" var2="0"/>')
    page += ('<action><touch key="back"/><action function="page">filemanagerlist</action></action>\n'
             '<action><touch key="home"/><action function="page">main</action></action>\n</page>\n')
    return s.replace('<page name="filemanageroptions">', page + '\t\t<page name="filemanageroptions">', 1)
edit('gui/theme/common/portrait.xml', archive_pages)

# 24. what was still shown in English with the Russian language
edit('gui/terminal.cpp', sub1('output("\\r\\nChild process exited.\\r\\n");',
    'output(("\\r\\n" + gui_lookup("term_exited", "Child process exited.") + "\\r\\n").c_str());'))

# 25. sorting: by type as well, and folders by what is inside them
def selector_sort(s):
    start = s.index('case 3: // by size largest first')
    end = s.index('case 2: // by last modified date')
    s = s[:start] + """case 3:
			if (d1.fileSize == d2.fileSize)
				return (strcasecmp(d1.fileName.c_str(), d2.fileName.c_str()) < 0);
			return d1.fileSize < d2.fileSize;
		case -3:
			if (d1.fileSize == d2.fileSize)
				return (strcasecmp(d1.fileName.c_str(), d2.fileName.c_str()) > 0);
			return d1.fileSize > d2.fileSize;
		case 4:
			if (d1.fileType != DT_DIR && Fm_Ext(d1.fileName) != Fm_Ext(d2.fileName))
				return Fm_Ext(d1.fileName) < Fm_Ext(d2.fileName);
			return (strcasecmp(d1.fileName.c_str(), d2.fileName.c_str()) < 0);
		""" + s[end:]
    s = sub1('std::sort(mFolderList.begin(), mFolderList.end(), fileSort);', """if (mSortOrder == 3 || mSortOrder == -3) {
		long left = 200000;
		for (FileData& f : mFolderList)
			if (f.fileName != "..")
				f.fileSize = Fm_Dir_Size((folder == "/" ? "" : folder) + "/" + f.fileName, left);
	}
	std::sort(mFolderList.begin(), mFolderList.end(), fileSort);""")(s)
    s = sub1('RenderStdItem(yPos, selected, icon, text.c_str());', """// sorted by size, so the size is shown
	if (mSortOrder == 3 || mSortOrder == -3) {
		const FileData& f = itemindex < folderSize ? mFolderList.at(itemindex) : mFileList.at(itemindex - folderSize);
		if (f.fileName != "..")
			text += "   (" + Fm_Size_Text(f.fileSize) + ")";
	}
	RenderStdItem(yPos, selected, icon, text.c_str());""")(s)
    return '#include "fmlist.hpp"\n' + s
edit('gui/fileselector.cpp', selector_sort)

# the first button of the sort bar goes: name, name backwards, type
def sort_bar(s):
    i = s.index('<template name="sort_options">')
    j = s.index('</template>', i)
    part = s[i:j]
    part = sub1('<action function="set">tw_gui_sort_order=1</action>\n\t\t\t</button>',
                '<action function="set">tw_gui_sort_order=4</action>\n\t\t\t</button>')(part)
    empty = '<condition var1="tw_gui_sort_order" op="!=" var2="-1"/>'
    part = sub1(empty, empty + '\n\t\t\t\t\t<condition var1="tw_gui_sort_order" op="!=" var2="4"/>')(part)
    first = part.index('<button>')
    button = part[first:part.index('</button>', first) + len('</button>')]
    by_type = (button.replace('var2="1"', 'var2="4"').replace('{@sort_by_name_only=Name}', '{@sort_by_type=Type}')
               .replace('tw_gui_sort_order=-1', 'tw_gui_sort_order=1'))
    return s[:i] + part + '\t' + by_type + '\n\t\t' + s[j:]
edit('gui/theme/portrait_hdpi/ui.xml', sort_bar)

# 26. installed applications
for name in ('twapps.cpp', 'twapps.hpp'):
    shutil.copy(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'files', 'gui', name), os.path.join(R, 'gui', name))
edit('gui/Android.bp', sub1('"listbox.cpp",', '"listbox.cpp",\n        "twapps.cpp",'))
edit('gui/objects.hpp', sub1('void RenderModule(size_t index, int yPos, bool selected);',
    'void RenderModule(size_t index, int yPos, bool selected);\n\tvoid RenderApp(size_t index, int yPos, bool selected);\n\tbool mApps;'))
APPS_CPP = r"""
static void app_show(size_t index)
{
	const App& a = Apps_List()[index];
	char day[32] = "unknown";
	const time_t when = a.installed / 1000;
	tm parts;
	if (a.installed > 0 && localtime_r(&when, &parts))
		strftime(day, sizeof(day), "%d.%m.%Y %H:%M", &parts);
	DataManager::SetValue("tw_app_index", (int)index);
	DataManager::SetValue("tw_app_label", a.label);
	DataManager::SetValue("tw_app_pkg", a.pkg);
	DataManager::SetValue("tw_app_size", Fm_Size_Text(a.size));
	DataManager::SetValue("tw_app_date", day);
	DataManager::SetValue("tw_app_path", a.path);
	DataManager::SetValue("tw_app_system", a.system ? 1 : 0);
	DataManager::SetValue("tw_app_removable", Apps_Removable(a) ? 1 : 0);
}

static void app_view()
{
	Apps_View(DataManager::GetIntValue("tw_app_sort"), DataManager::GetIntValue("tw_app_show_system"));
	DataManager::SetValue("tw_app_msg", std::to_string(Apps_List().size()));
	FmList_Changed(true);
}

void Fm_App_Tap(size_t index)
{
	if (index >= Apps_List().size())
		return;
	app_show(index);
	gui_changePage("app_view");
}

static int fm_app(const std::string& arg)
{
	const size_t index = DataManager::GetIntValue("tw_app_index");
	if (index >= Apps_List().size())
		return 1;
	// a copy: deleting rebuilds the list
	const App a = Apps_List()[index];
	bool ok = false;
	if (arg == "appsave") {
		std::string out;
		const std::string folder = DataManager::GetStrValue("tw_storage_path") + "/TWRP";
		mkdir(folder.c_str(), 0775);
		ok = Apps_Save(a, folder + "/apps", out);
		if (ok)
			gui_print("Создано: %s\n", out.c_str());
	} else if (arg == "appclear") {
		ok = Apps_Clear(a);
	} else {
		ok = Apps_Delete(a);
		app_view();
	}
	sync();
	gui_print("%s\n", ok ? "Готово" : "Не получилось, подробности в логе");
	return !ok;
}

int GUIAction::fmapp(std::string arg)
{
	if (arg == "open") {
		DataManager::SetValue("tw_app_msg", "");
		if (DataManager::GetIntValue("tw_is_encrypted") && !DataManager::GetIntValue("tw_is_decrypted")) {
			Apps_Load("");
			DataManager::SetValue("tw_app_msg", "Раздел /data зашифрован: список недоступен");
		} else {
			PartitionManager.Mount_By_Path("/data", false);
			// system applications lie in other partitions
			PartitionManager.Mount_By_Path(PartitionManager.Get_Android_Root_Path(), false);
			PartitionManager.Mount_By_Path("/product", false);
			PartitionManager.Mount_By_Path("/system_ext", false);
			const int result = Apps_Load(DataManager::GetStrValue("tw_language") == "ru" ? "ru" : "en");
			if (result == APPS_OK)
				app_view();
			else
				DataManager::SetValue("tw_app_msg", "Список приложений не читается");
		}
		FmList_Changed(true);
		gui_changePage("apps");
		return 0;
	}
	if (arg == "sort")
		DataManager::SetValue("tw_app_sort", (DataManager::GetIntValue("tw_app_sort") + 1) % 3);
	else if (arg == "system")
		DataManager::SetValue("tw_app_show_system", DataManager::GetIntValue("tw_app_show_system") ? 0 : 1);
	app_view();
	return 0;
}
"""
edit('gui/action.cpp', lambda s: '#include <time.h>\n#include "twapps.hpp"\n' + sub1('int GUIAction::fmmulti(std::string arg)',
    APPS_CPP[1:] + '\nint GUIAction::fmmulti(std::string arg)')(s))
edit('gui/action.cpp', sub1('if (arg == "arczip" || arg == "arctgz"',
    'if (arg == "appsave" || arg == "appclear" || arg == "appdelete") {\n\t\tstatus = fm_app(arg);\n\t} else if (arg == "arczip" || arg == "arctgz"'))
edit('gui/action.cpp', sub1('ADD_ACTION(fmmod);', 'ADD_ACTION(fmmod);\n\t\tADD_ACTION(fmapp);'))
edit('gui/objects.hpp', sub1('int fmmod(std::string arg);', 'int fmmod(std::string arg);\n\tint fmapp(std::string arg);'))

def app_pages(s):
    def button(label, icon, x, y, actions, cond='', style='main_button_half_height'):
        return (f'<button style="{style}">{cond}<placement x="{x}" y="{y}"/><text>{label}</text>'
                f'<icon resource="{icon}"/><actions>{actions}</actions></button>\n')
    when = lambda var, val: f'<condition var1="{var}" var2="{val}"/>'
    act = lambda f, v: f'<action function="{f}">{v}</action>'
    def head(title, sub):
        return ('<template name="page"/>\n'
                f'<text style="text_l"><placement x="%col1_x_header%" y="%row3_header_y%"/><text>{title}</text></text>\n'
                f'<text style="text_m"><placement x="%col1_x_header%" y="%row4_header_y%"/><text>{sub}</text></text>\n')
    nav = lambda back: ''.join(f'<action><touch key="{k}"/>{act("page", p)}</action>\n' for k, p in (('back', back), ('home', 'main')))
    page = '<page name="apps">\n' + head('{@fmx_apps=Applications}', '%tw_app_msg%')
    for n, label in enumerate(('{@fmx_by_name=By name}', '{@fmx_by_size=By size}', '{@fmx_by_date=By date}')):
        page += button(label, 'ic_rename', '%indent%', '352', act('fmapp', 'sort'), when('tw_app_sort', n))
    for n, label in enumerate(('{@fmx_sys_hidden=System: hidden}', '{@fmx_sys_shown=System: shown}')):
        page += button(label, 'ic_ok', '%center_x%', '352', act('fmapp', 'system'), when('tw_app_show_system', n))
    page += ('<fmlist style="listbox"><placement x="%indent%" y="556" w="%content_width%" h="1240"/>'
             '<icon folder="folder" file="file"/><tree dir="%accent_color%" line="#A7A59F"/><data mode="apps"/></fmlist>\n'
             + nav('advanced') + '</page>\n')

    def run(param, title):
        return ''.join(act('set', f'{k}={v}') for k, v in (
            ('tw_back', 'apps'), ('tw_action', 'fm'), ('tw_action_param', param), ('tw_action_text1', title),
            ('tw_action_text2', ''), ('tw_complete_text1', title), ('tw_has_action2', '0'), ('tw_has_cancel', '0')))
    def ask(param, title, warning):
        return (run(param, title) + ''.join(act('set', f'{k}={v}') for k, v in (
            ('tw_text1', title), ('tw_text2', '%tw_app_label%'), ('tw_text3', warning), ('tw_text4', ''),
            ('tw_slider_text', '{@swipe_to_confirm=Swipe to Confirm}'))) + act('page', 'confirm_action'))
    text = lambda y, value: f'<text style="text_m"><placement x="%indent%" y="{y}"/><text>{value}</text></text>\n'
    page += ('<page name="app_view">\n' + head('%tw_app_label%', '%tw_app_pkg%')
             + text('420', '{@fmx_app_size=Size with data}: %tw_app_size%')
             + text('500', '{@fmx_app_date=Installed}: %tw_app_date%')
             + text('580', '%tw_app_path%')
             + button('{@fmx_app_save=Save APK}', 'ic_copy', '%indent%', '1192', run('appsave', '{@fmx_app_save=Save APK}') + act('page', 'action_page'))
             + button('{@fmx_app_clear=Clear data}', 'ic_delete_red', '%center_x%', '1192',
                      ask('appclear', '{@fmx_app_clear=Clear data}', '{@fmx_forever=This cannot be undone!}'))
             + button('{@fmx_delete=Delete}', 'ic_delete_red', '%indent%', '1384',
                      ask('appdelete', '{@fmx_delete=Delete}', '{@fmx_forever=This cannot be undone!}'),
                      when('tw_app_removable', 1) + when('tw_app_system', 0))
             # a system application updated from a store goes back to the built in version
             + button('{@fmx_app_revert=Remove updates}', 'ic_delete_red', '%indent%', '1384',
                      ask('appdelete', '{@fmx_app_revert=Remove updates}', '{@fmx_app_revert_note=The built-in version stays}'),
                      when('tw_app_removable', 1) + when('tw_app_system', 1))
             + nav('apps') + '</page>\n')
    s = sub1('<page name="filemanageroptions">', page + '\t\t<page name="filemanageroptions">')(s)
    i = s.index('<page name="advanced">')
    j = s.index('</page>', i)
    part = s[i:j]
    assert part.count('y="1144"') == 1
    part = part.replace('y="1144"', 'y="1336"')
    part += button('{@fmx_apps=Applications}', 'ic_open', '%indent%', '1120', act('fmapp', 'open'))
    return s[:i] + part + s[j:]
edit('gui/theme/common/portrait.xml', app_pages)

# 27. favourite folders, what the file manager shows, details and checksums, apps off and on
for name in ('twinfo.cpp', 'twinfo.hpp', 'twstate.cpp', 'twstate.hpp'):
    shutil.copy(os.path.join(here, 'files', 'gui', name), os.path.join(R, 'gui', name))
edit('gui/Android.bp', sub1('"listbox.cpp",', '"listbox.cpp",\n        "twinfo.cpp",\n        "twstate.cpp",'))
edit('gui/Android.bp', sub1('"libziparchive"\n', '"libziparchive",\n        "libcrypto",\n        "liblz4",\n        "libz"\n'))
edit('data.cpp', sub1('mPersist.SetValue("tw_adb_root", "1");', 'mPersist.SetValue("tw_adb_root", "1");\n'
     '\tmPersist.SetValue("tw_fm_hide", "0");\n\tmPersist.SetValue("tw_fm_filter", "0");\n\tmPersist.SetValue("tw_fm_fav", "");'))

# the list follows the choice of what to show, and a folder chosen elsewhere
edit('gui/objects.hpp', sub1('int mShowNavFolders; // indicates',
     'std::string mShown; // what the file manager list was last read with\n\tint mShowNavFolders; // indicates'))
edit('gui/fileselector.cpp', sub1('int GUIFileSelector::Update(void)\n{', r"""static std::string fm_view_state(const std::string& folder)
{
	return folder + "\n" + DataManager::GetStrValue("tw_fm_hide") + DataManager::GetStrValue("tw_fm_filter");
}

int GUIFileSelector::Update(void)
{"""))
edit('gui/fileselector.cpp', sub1('GUIScrollList::Update();\n', r"""GUIScrollList::Update();

	if (mPathVar == "tw_file_location1" && !updateFileList
			&& fm_view_state(DataManager::GetStrValue(mPathVar)) != mShown) {
		SetVisibleListLocation(0);
		updateFileList = true;
	}
"""))
edit('gui/fileselector.cpp', sub1('d = opendir(folder.c_str());\n\tif (d == NULL) {',
    'const bool manager = mPathVar == "tw_file_location1";\n'
    '\tconst bool hide = manager && DataManager::GetIntValue("tw_fm_hide");\n'
    '\tconst int filter = manager ? DataManager::GetIntValue("tw_fm_filter") : VIEW_ALL;\n'
    '\tif (manager)\n\t\tmShown = fm_view_state(folder);\n\n'
    '\td = opendir(folder.c_str());\n\tif (d == NULL) {'))
edit('gui/fileselector.cpp', sub1('if (data.fileType == DT_DIR) {\n',
    'if (!View_Shows(data.fileName, data.fileType == DT_DIR, hide, filter))\n\t\t\tcontinue;\n\t\tif (data.fileType == DT_DIR) {\n'))
edit('gui/fileselector.cpp', lambda s: '#include "twinfo.hpp"\n' + s)

edit('gui/fmlist.cpp', sub1('if (n == "." || n == "..")\n\t\t\t\tcontinue;',
    'if (n == "." || n == ".." || !View_Shows(n, true, DataManager::GetIntValue("tw_fm_hide"), VIEW_ALL))\n\t\t\t\tcontinue;'))
edit('gui/objects.hpp', sub1('bool mApps;', 'bool mApps;\n\tbool mFav;\n\tvoid RenderFav(size_t index, int yPos, bool selected);'))
edit('gui/fmlist.cpp', sub1('mSelect = mModules = mApps = false;', 'mSelect = mModules = mApps = mFav = false;'))
edit('gui/fmlist.cpp', sub1('mApps = mode == "apps";', 'mApps = mode == "apps";\n\t\tmFav = mode == "favourites";'))
edit('gui/fmlist.cpp', sub1('if (!mSelect && !mModules && !mApps)', 'if (!mSelect && !mModules && !mApps && !mFav)'))
edit('gui/fmlist.cpp', sub1('size_t GUIFmList::GetItemCount()\n{\n',
    'size_t GUIFmList::GetItemCount()\n{\n\tif (mFav)\n\t\treturn Fav_List(DataManager::GetStrValue("tw_fm_fav")).size();\n'))
edit('gui/fmlist.cpp', sub1('void GUIFmList::RenderItem(size_t index, int yPos, bool selected)\n{\n', r"""void GUIFmList::RenderItem(size_t index, int yPos, bool selected)
{
	if (mFav) {
		RenderFav(index, yPos, selected);
		return;
	}
"""))
edit('gui/fmlist.cpp', sub1('void GUIFmList::NotifySelect(size_t index)\n{\n', r"""void GUIFmList::NotifySelect(size_t index)
{
	if (mFav) {
		std::vector<std::string> paths = Fav_List(DataManager::GetStrValue("tw_fm_fav"));
		if (index >= paths.size())
			return;
		struct stat st;
		if (stat(paths[index].c_str(), &st) == 0 && S_ISDIR(st.st_mode)) {
			DataManager::SetValue("tw_file_location1", paths[index]);
			gui_changePage("filemanagerlist");
		} else {
			// a folder that is gone leaves the list
			DataManager::SetValue("tw_fm_fav", Fav_Toggle(DataManager::GetStrValue("tw_fm_fav"), paths[index]));
			DataManager::SetValue("tw_fm_fav_msg", "Папки больше нет, она убрана из избранного");
			FmList_Changed(true);
		}
		return;
	}
"""))
edit('gui/fmlist.cpp', sub1('// an application: its name, then what the list is sorted by', r"""void GUIFmList::RenderFav(size_t index, int yPos, bool selected)
{
	std::vector<std::string> paths = Fav_List(DataManager::GetStrValue("tw_fm_fav"));
	if (index >= paths.size())
		return;
	if (selected && hasHighlightColor) {
		gr_color(mHighlightColor.red, mHighlightColor.green, mHighlightColor.blue, mHighlightColor.alpha);
		gr_fill(mRenderX, yPos, mRenderW, actualItemHeight);
	}
	const int middle = yPos + actualItemHeight / 2;
	int x = mRenderX + 8;
	if (mFolderIcon && mFolderIcon->GetResource()) {
		gr_blit(mFolderIcon->GetResource(), 0, 0, mFolderIcon->GetWidth(), mFolderIcon->GetHeight(), x, middle - mFolderIcon->GetHeight() / 2);
		x += mFolderIcon->GetWidth() + 20;
	}
	gr_color(mFontColor.red, mFontColor.green, mFontColor.blue, mFontColor.alpha);
	if (mFont && mFont->GetResource())
		gr_textEx_scaleW(x, middle, paths[index].c_str(), mFont->GetResource(), mRenderX + mRenderW - x, TEXT_ONLY_RIGHT, 0);
}

// an application: its name, then what the list is sorted by"""))
edit('gui/fmlist.cpp', sub1('gr_textEx_scaleW(mRenderX + 8, middle, a.label.c_str(),',
    'const std::string name = a.disabled ? a.label + " (" + "выключено" + ")" : a.label;\n'
    '\tgr_textEx_scaleW(mRenderX + 8, middle, name.c_str(),'))
edit('gui/fmlist.cpp', lambda s: '#include "twinfo.hpp"\n' + s)

INFO_CPP = r"""
static void fm_fav_check()
{
	DataManager::SetValue("tw_fm_fav_on",
			Fav_Has(DataManager::GetStrValue("tw_fm_fav"), DataManager::GetStrValue("tw_filename1")) ? 1 : 0);
}

int GUIAction::fmfav(std::string arg)
{
	if (arg == "open") {
		DataManager::SetValue("tw_fm_fav_msg", "");
		FmList_Changed(true);
		gui_changePage("fm_favs");
		return 0;
	}
	if (arg == "toggle") {
		DataManager::SetValue("tw_fm_fav", Fav_Toggle(DataManager::GetStrValue("tw_fm_fav"),
				DataManager::GetStrValue("tw_filename1")));
		DataManager::Flush();
	}
	fm_fav_check();
	return 0;
}

int GUIAction::fminfo(std::string arg __unused)
{
	const std::string path = DataManager::GetStrValue("tw_filename1");
	FileInfo info;
	const bool known = Info_Get(path, info);
	std::string type = "?", size = "?";
	if (known && info.type == 'd') {
		long left = 200000;
		const unsigned long long bytes = Fm_Dir_Size(path, left);
		type = "Папка";
		// not everything was counted
		size = (left > 0 ? "" : "> ") + Fm_Size_Text(bytes);
	} else if (known && info.type != '?') {
		type = info.type == 'b' ? "Раздел" : "Файл";
		size = Fm_Size_Text(info.size) + " (" + std::to_string(info.size) + ")";
	}
	DataManager::SetValue("tw_fm_i_type", type);
	DataManager::SetValue("tw_fm_i_size", size);
	DataManager::SetValue("tw_fm_i_time", known ? info.modified : "?");
	DataManager::SetValue("tw_fm_i_mode", known ? info.mode : "?");
	DataManager::SetValue("tw_fm_i_owner", known ? info.owner : "?");
	DataManager::SetValue("tw_fm_i_context", known && !info.context.empty() ? info.context : "?");
	DataManager::SetValue("tw_fm_i_link", known && !info.link.empty() ? "-> " + info.link : "");
	DataManager::SetValue("tw_fm_i_hash", known && (info.type == 'f' || info.type == 'b') ? 1 : 0);
	for (const char* v : { "tw_fm_md5", "tw_fm_sha1", "tw_fm_sha256a", "tw_fm_sha256b" })
		DataManager::SetValue(v, "");
	gui_changePage("fm_info");
	return 0;
}

static int fm_hash()
{
	std::string md5, sha1, sha256;
	gui_print("Подождите, это может занять время\n");
	DataManager::SetProgress(0);
	const bool ok = Info_Hash(DataManager::GetStrValue("tw_filename1"), md5, sha1, sha256,
			[](float part) { DataManager::SetProgress(part); });
	if (!ok) {
		gui_print("Файл не читается\n");
		return 1;
	}
	DataManager::SetValue("tw_fm_md5", md5);
	DataManager::SetValue("tw_fm_sha1", sha1);
	// too long for one line of the screen
	DataManager::SetValue("tw_fm_sha256a", sha256.substr(0, 32));
	DataManager::SetValue("tw_fm_sha256b", sha256.substr(32));
	gui_print("MD5: %s\nSHA-1: %s\nSHA-256: %s\n", md5.c_str(), sha1.c_str(), sha256.c_str());
	return 0;
}
"""
edit('gui/action.cpp', lambda s: '#include "twinfo.hpp"\n#include "twstate.hpp"\n' + sub1('static int fm_app(const std::string& arg)',
    INFO_CPP[1:] + '\nstatic int fm_app(const std::string& arg)')(s))
edit('gui/action.cpp', sub1('if (arg == "appsave" || arg == "appclear"',
    'if (arg == "hash") {\n\t\tstatus = fm_hash();\n\t} else if (arg == "appsave" || arg == "appclear"'))
edit('gui/action.cpp', sub1('ADD_ACTION(fmapp);', 'ADD_ACTION(fmapp);\n\t\tADD_ACTION(fmfav);\n\t\tADD_ACTION(fminfo);'))
edit('gui/objects.hpp', sub1('int fmapp(std::string arg);', 'int fmapp(std::string arg);\n\tint fmfav(std::string arg);\n\tint fminfo(std::string arg);'))

# apps off and on
edit('gui/action.cpp', sub1('DataManager::SetValue("tw_app_removable", Apps_Removable(a) ? 1 : 0);',
    'DataManager::SetValue("tw_app_removable", Apps_Removable(a) ? 1 : 0);\n'
    '\tDataManager::SetValue("tw_app_disabled", a.disabled ? 1 : 0);\n'
    '\t// switching on is always allowed\n'
    '\tDataManager::SetValue("tw_app_switch", a.disabled || !State_Protected(a.pkg) ? 1 : 0);\n'
    '\tDataManager::SetValue("tw_app_state", a.disabled ? "Выключено" : "Включено");'))
edit('gui/action.cpp', sub1('if (arg == "sort")\n\t\tDataManager::SetValue("tw_app_sort"', r"""if (arg == "toggle") {
		const size_t index = DataManager::GetIntValue("tw_app_index");
		if (index >= Apps_List().size())
			return 0;
		const App a = Apps_List()[index];
		const int result = Apps_Enable(a.pkg, a.disabled);
		sync();
		if (result == STATE_OK) {
			app_view();
			app_show(index);
		} else {
			DataManager::SetValue("tw_app_state", result == STATE_UNKNOWN_FORMAT
					? "Формат настроек не распознан, ничего не изменено" : "Не получилось, подробности в логе");
		}
		return 0;
	}
	if (arg == "sort")
		DataManager::SetValue(""" + '"tw_app_sort"'))

def fm_more_pages(s):
    def button(x, y, icon, label, actions, cond=''):
        return (f'<button style="main_button_half_height">{cond}<placement x="{x}" y="{y}"/><text>{label}</text>'
                f'<icon resource="{icon}"/><actions>{actions}</actions></button>\n')
    when = lambda var, val, op='=': f'<condition var1="{var}" op="{op}" var2="{val}"/>'
    act = lambda f, v: f'<action function="{f}">{v}</action>'
    def head(title, sub=''):
        return ('<template name="page"/>\n'
                f'<text style="text_l"><placement x="%col1_x_header%" y="%row3_header_y%"/><text>{title}</text></text>\n'
                + (f'<text style="text_m"><placement x="%col1_x_header%" y="%row4_header_y%"/><text>{sub}</text></text>\n' if sub else ''))
    nav = lambda back: ''.join(f'<action><touch key="{k}"/>{act("page", p)}</action>\n' for k, p in (('back', back), ('home', 'main')))
    text = lambda y, value: f'<text style="text_m"><placement x="%indent%" y="{y}"/><text>{value}</text></text>\n'
    def inside(page, extra):
        i = s.index(f'<page name="{page}">')
        j = s.index('</page>', i)
        return s[:j] + extra + s[j:]

    # the list gives up a row for two buttons
    i = s.index('<page name="filemanagerlist">')
    j = s.index('</page>', i)
    part = sub1('w="%content_width%" h="1150"', 'w="%content_width%" h="960"')(s[i:j])
    s = s[:i] + part + s[j:]
    extra = button('%indent%', '%row18a_y%', 'ic_ok', '{@fmx_favs=Favorites}', act('fmfav', 'open'))
    for n, label in enumerate(('{@fmx_view=View}', '{@fmx_view_zip=View: ZIP}', '{@fmx_view_img=View: IMG}')):
        extra += button('%center_x%', '%row18a_y%', 'ic_files', label, act('page', 'fm_view'), when('tw_fm_filter', n))
    s = inside('filemanagerlist', extra)

    extra = button('%indent%', '%row20_y%', 'ic_search', '{@fmx_info=Details}', act('fminfo', 'open'))
    for on, label in ((0, '{@fmx_fav_add=Add to favorites}'), (1, '{@fmx_fav_del=Remove favorite}')):
        extra += button('%center_x%', '%row17_y%', 'ic_ok', label, act('fmfav', 'toggle'),
                        when('tw_fm_isfolder', 1) + when('tw_fm_fav_on', on))
    extra += f'<action>{when("tw_fm_isfolder", 1)}{act("fmfav", "check")}</action>\n'
    s = inside('filemanageroptions', extra)

    s = inside('fm_archive', button('%indent%', '%row11_y%', 'ic_zip', 'TAR', ''.join(act('set', f'{k}={v}') for k, v in (
        ('tw_back', 'filemanagerlist'), ('tw_action', 'fm'), ('tw_action_param', 'arctar'),
        ('tw_action_text1', '{@fmx_pack=Pack}'), ('tw_action_text2', ''), ('tw_complete_text1', '{@fmx_pack=Pack}'),
        ('tw_has_action2', '0'), ('tw_has_cancel', '0'))) + act('page', 'action_page')))

    pages = '<page name="fm_view">\n' + head('{@fmx_view=View}')
    for value, x, y, label in ((0, '%indent%', '%row5_y%', '{@fmx_show_all=All files}'), (1, '%center_x%', '%row5_y%', '{@fmx_only_zip=Only ZIP}'),
                               (2, '%indent%', '%row8_y%', '{@fmx_only_img=Only IMG}')):
        for chosen, icon in ((True, 'ic_ok'), (False, 'ic_files')):
            pages += button(x, y, icon, label, act('set', f'tw_fm_filter={value}'), when('tw_fm_filter', value, '=' if chosen else '!='))
    pages += button('%indent%', '%row14_y%', 'ic_ok', '{@fmx_dots_on=Hidden: shown}', act('set', 'tw_fm_hide=1'), when('tw_fm_hide', 0))
    pages += button('%indent%', '%row14_y%', 'ic_cancel', '{@fmx_dots_off=Hidden: hidden}', act('set', 'tw_fm_hide=0'), when('tw_fm_hide', 1))
    pages += nav('filemanagerlist') + '</page>\n'

    pages += ('<page name="fm_favs">\n' + head('{@fmx_favs=Favorites}', '%tw_fm_fav_msg%')
              + '<fmlist style="listbox"><placement x="%indent%" y="%row1_y%" w="%content_width%" h="1300"/>'
                '<icon folder="folder" file="file"/><data mode="favourites"/></fmlist>\n'
              + nav('filemanagerlist') + '</page>\n')

    pages += ('<page name="fm_info">\n' + head('{@fmx_info=Details}', '%tw_filename1%')
              + text(350, '{@fmx_i_type=Type}: %tw_fm_i_type%') + text(420, '{@fmx_i_size=Size}: %tw_fm_i_size%')
              + text(490, '{@fmx_i_time=Changed}: %tw_fm_i_time%') + text(560, '{@fmx_i_mode=Permissions}: %tw_fm_i_mode%')
              + text(630, '{@fmx_i_owner=Owner}: %tw_fm_i_owner%') + text(700, 'SELinux: %tw_fm_i_context%')
              + text(770, '%tw_fm_i_link%')
              + text(900, 'MD5: %tw_fm_md5%') + text(970, 'SHA-1: %tw_fm_sha1%') + text(1040, 'SHA-256: %tw_fm_sha256a%')
              + text(1110, '%tw_fm_sha256b%')
              + button('%center_x%', '%row21a_y%', 'ic_apply', '{@fmx_sums=Checksums}', ''.join(act('set', f'{k}={v}') for k, v in (
                    ('tw_back', 'fm_info'), ('tw_action', 'fm'), ('tw_action_param', 'hash'),
                    ('tw_action_text1', '{@fmx_sums=Checksums}'), ('tw_action_text2', ''), ('tw_complete_text1', '{@fmx_sums=Checksums}'),
                    ('tw_has_action2', '0'), ('tw_has_cancel', '0'))) + act('page', 'action_page'), when('tw_fm_i_hash', 1))
              + nav('filemanageroptions') + '</page>\n')
    s = sub1('<page name="filemanageroptions">', pages + '\t\t<page name="filemanageroptions">')(s)

    extra = text(660, '%tw_app_state%')
    for off, icon, label in ((0, 'ic_cancel', '{@fmx_app_off=Disable}'), (1, 'ic_ok', '{@fmx_app_on=Enable}')):
        extra += button('%center_x%', '1384', icon, label, act('fmapp', 'toggle'),
                        when('tw_app_disabled', off) + when('tw_app_switch', 1))
    return inside('app_view', extra)
edit('gui/theme/common/portrait.xml', fm_more_pages)

# 28. the white and the accent theme, themes, fonts and add-ons from the "custom" folder, text size
for name in ('twlook.cpp', 'twlook.hpp'):
    shutil.copy(os.path.join(here, 'files', 'gui', name), os.path.join(R, 'gui', name))
edit('gui/Android.bp', sub1('"listbox.cpp",', '"listbox.cpp",\n        "twlook.cpp",'))

# every colour, drawn or from a picture, can be changed on the way to the screen
edit('minuitwrp/include/minuitwrp/minui.h', sub1('void gr_color(unsigned char r, unsigned char g, unsigned char b, unsigned char a);',
    'void gr_color(unsigned char r, unsigned char g, unsigned char b, unsigned char a);\n'
    'typedef void (*gr_color_map)(unsigned char* r, unsigned char* g, unsigned char* b);\n'
    'void gr_set_color_map(gr_color_map map);\ngr_color_map gr_get_color_map();'))
edit('minuitwrp/graphics.cpp', sub1('void gr_color(unsigned char r, unsigned char g, unsigned char b, unsigned char a)\n{\n',
    'static gr_color_map color_map = NULL;\n\n'
    'void gr_set_color_map(gr_color_map map) { color_map = map; }\n'
    'gr_color_map gr_get_color_map() { return color_map; }\n\n'
    'void gr_color(unsigned char r, unsigned char g, unsigned char b, unsigned char a)\n{\n'
    '    if (color_map)\n        color_map(&r, &g, &b);\n'))
edit('minuitwrp/resources.cpp', sub1('transform_rgb_to_draw(p_row, surface->data + y * width * 4, channels, width);\n    }',
    'transform_rgb_to_draw(p_row, surface->data + y * width * 4, channels, width);\n    }\n'
    '    if (gr_get_color_map()) {\n'
    '        for (size_t at = 0; at < (size_t)width * height * 4; at += 4) {\n'
    '            unsigned char* p = surface->data + at;\n'
    '#if defined(RECOVERY_ARGB) || defined(RECOVERY_BGRA) || defined(RECOVERY_ABGR)\n'
    '            gr_get_color_map()(p + 2, p + 1, p);\n'
    '#else\n'
    '            gr_get_color_map()(p, p + 1, p + 2);\n'
    '#endif\n'
    '        }\n    }'))

edit('data.cpp', sub1('mPersist.SetValue("tw_adb_root", "1");', 'mPersist.SetValue("tw_adb_root", "1");\n'
     '\tmPersist.SetValue("tw_theme_mode", "0");\n\tmPersist.SetValue("tw_theme_custom", "");\n'
     '\tmPersist.SetValue("tw_font_zip", "");\n\tmPersist.SetValue("tw_font_size", "100");\n'
     '\tmPersist.SetValue("tw_custom_internal", "0");'))

# the look: what it is made of, the colours of the theme, the chosen typeface and size
def look_pages_cpp(s):
    s = sub1('static std::string current_look()\n{\n\tint percent;\n\treturn std::string(current_palette().key) + " " + gui_font_file("RobotoCondensed-Regular.ttf", &percent);\n}',
    '''static std::string current_look()
{
	int percent;
	const std::string font = gui_font_file("RobotoCondensed-Regular.ttf", &percent);
	return std::string(current_palette().key) + " " + font + " " + std::to_string(percent) + " "
			+ DataManager::GetStrValue("tw_theme_mode") + " " + DataManager::GetStrValue("tw_theme_custom");
}

static void look_colors()
{
	LookColors colors = { DataManager::GetIntValue("tw_theme_mode"), current_palette().accent, "", "", "" };
	UserTheme theme;
	if (Theme_From_Setting(DataManager::GetStrValue("tw_theme_custom"), theme))
		colors = { theme.mode, current_palette().accent, theme.accent, theme.background, theme.card };
	Look_Setup(colors);
	gr_set_color_map(Look_Map);
}''')(s)

    # the size applies to every face, so the choice of the face no longer returns early
    s = sub1('''	if (file != "RobotoCondensed-Regular.ttf")
		return file;
	std::string family''', '''	if (file != "RobotoCondensed-Regular.ttf")
		return file;
	int size = DataManager::GetIntValue("tw_font_size");
	if (size < 70 || size > 130)
		size = 100;
	std::string family''')(s)
    s = sub1('''	if (family != "roboto" && family != "source")''', '''	if (family == "custom") {
		const std::string user = user_font(weight);
		if (!user.empty()) {
			*percent = size;
			return user;
		}
	}
	if (family != "roboto" && family != "source")''')(s)
    s = sub1('''	else if (weight == "regular")
		return file;
	return "tw_"''', '''	else if (weight == "regular") {
		*percent = size;
		return file;
	}
	*percent = *percent * size / 100;
	return "tw_"''')(s)
    s = sub1('// the chosen typeface stands in for the theme\'s own', '''// a face from a font archive of the "custom" folder, unpacked to /tmp; "" when it
// cannot be read, for example while the storage is not mounted yet
static std::string user_font(const std::string& weight)
{
	const std::string zip = DataManager::GetStrValue("tw_font_zip");
	if (zip.empty())
		return "";
	// the name tells the archives apart, the font cache goes by the name
	const std::string stem = "/tmp/tw_user_" + std::to_string(std::hash<std::string>()(zip)) + "_";
	for (const std::string& face : { weight, std::string("regular") }) {
		const std::string to = stem + face + ".ttf";
		if (access(to.c_str(), F_OK) == 0)
			return to;
		if (access(zip.c_str(), R_OK) == 0 && Zip_Extract(zip, face + ".ttf", to))
			return to;
	}
	return "";
}

// the chosen typeface stands in for the theme's own''')(s)
    s, n = re.subn(r'(int PageSet::Load\(LoadingContext& ctx, const std::string& filename\)\n\{\n)', r'\1\tlook_colors();\n', s)
    assert n == 1
    return '#include <unistd.h>\n#include <functional>\n#include "twlook.hpp"\n' + s
edit('gui/pages.cpp', look_pages_cpp)

edit('gui/resources.cpp', sub1('''		std::string tmpname = "/tmp/" + file;
		if (ExtractResource''', '''		std::string tmpname = "/tmp/" + file;
		if (file[0] == '/')
		{
			// a font of the user, already unpacked
			mFont = twrpTruetype::gr_ttf_loadFont(file.c_str(), font_size * percent / 100, dpi);
			if (!mFont)    // a broken file must not leave the screen without text
				mFont = twrpTruetype::gr_ttf_loadFont(TWRES "fonts/RobotoCondensed-Regular.ttf", font_size, dpi);
		}
		else if (ExtractResource'''))

# the slider can go in steps and then shows a mark for each
def step_member(s):
    s, n = re.subn(r'(class GUISliderValue\b.*?)(\n\t[^\n]*\bmShowCurr\b)', r'\1\n\tint mStep; // 0: any value\2', s, count=1, flags=re.S)
    assert n == 1
    return s
edit('gui/objects.hpp', step_member)
def steps(s):
    s = sub1('mShowCurr = true;\n', 'mShowCurr = true;\n\tmStep = 0;\n')(s)
    s = sub1('attr = child->first_attribute("showrange");', 'attr = child->first_attribute("step");\n\t\tif (attr)\n\t\t\tmStep = atoi(attr->value());\n\n\t\tattr = child->first_attribute("showrange");')(s)
    s = sub1('int newVal = valueFromPct(mValuePct);', '''int newVal = valueFromPct(mValuePct);
		if (mStep > 0) {
			newVal = mMin + (newVal - mMin + mStep / 2) / mStep * mStep;
			newVal = std::min(newVal, mMax);
			mValuePct = pctFromValue(newVal);
		}''')(s)
    return sub1('// slider\n', '''// a mark for every step
	if (mStep > 0 && mMax > mMin) {
		gr_color(mLineColor.red, mLineColor.green, mLineColor.blue, mLineColor.alpha);
		for (int v = mMin; v <= mMax; v += mStep) {
			const int x = mLineX + mSliderW / 2 + (v - mMin) * (mLineW - mSliderW) / (mMax - mMin);
			gr_fill(x - 2, mLineY - mSliderH / 2, 4, mSliderH);
		}
	}

	// slider
''')(s)
edit('gui/slidervalue.cpp', steps)

# folders chosen by a button are read anew, like the one of the file manager
def watched(s):
    s = sub1('if (mPathVar == "tw_file_location1" && !updateFileList',
             'if ((mPathVar == "tw_file_location1" || mPathVar == "tw_addon_dir" || mPathVar == "tw_look_dir")\n\t\t\t&& !updateFileList')(s)
    return sub1('if (manager)\n\t\tmShown', 'if (manager || mPathVar == "tw_addon_dir" || mPathVar == "tw_look_dir")\n\t\tmShown')(s)
edit('gui/fileselector.cpp', watched)

LOOK_CPP = r"""
// "custom" on the card while one is in, unless the settings say otherwise
static std::string custom_folder(const std::string& kind)
{
	std::string root;
	if (!DataManager::GetIntValue("tw_custom_internal")) {
		TWPartition* card = PartitionManager.Find_Partition_By_Path("/external_sd");
		if (card && card->Mount(false))
			root = "/external_sd";
	}
	DataManager::SetValue("tw_custom_card", root.empty() ? 0 : 1);
	if (root.empty()) {
		PartitionManager.Mount_By_Path("/data", false);
		root = "/sdcard";
	}
	root += "/custom";
	mkdir(root.c_str(), 0775);
	for (const char* name : { "themes", "fonts", "addons" })
		mkdir((root + "/" + name).c_str(), 0775);
	return root + "/" + kind;
}

static std::string look_info(const std::string& zip)
{
	std::string text;
	if (!Zip_Read(zip, "info.txt", text, 65536))
		Zip_Read(zip, "addon.prop", text, 65536);
	return text;
}

int GUIAction::fmlook(std::string arg)
{
	if (arg == "addons") {
		DataManager::SetValue("tw_addon_dir", custom_folder("addons"));
		gui_changePage("addons");
	} else if (arg == "themes" || arg == "fonts") {
		DataManager::SetValue("tw_look_kind", arg);
		DataManager::SetValue("tw_look_dir", custom_folder(arg));
		DataManager::SetValue("tw_look_zip", "");
		gui_changePage("look_list");
	} else if (arg == "where") {
		DataManager::SetValue("tw_custom_internal", DataManager::GetIntValue("tw_custom_internal") ? 0 : 1);
		DataManager::Flush();
		const std::string addons = custom_folder("addons");
		DataManager::SetValue("tw_addon_dir", addons);
	} else if (arg == "view") {
		const std::string zip = DataManager::GetStrValue("tw_look_zip");
		if (zip.empty())
			return 0;
		DataManager::SetValue("tw_look_sel", zip);
		DataManager::SetValue("tw_look_zip", "");
		std::map<std::string, std::string> info = Info_Parse(look_info(zip));
		std::string name = info["name"];
		if (name.empty())
			name = zip.substr(zip.find_last_of('/') + 1);
		DataManager::SetValue("tw_look_name", name);
		DataManager::SetValue("tw_look_author", info["author"]);
		DataManager::SetValue("tw_look_version", info["version"]);
		DataManager::SetValue("tw_look_desc", info["description"]);
		bool ok;
		std::string note;
		if (DataManager::GetStrValue("tw_look_kind") == "themes") {
			UserTheme theme;
			ok = Theme_From_Info(info, theme);
			if (!ok)
				note = "В архиве нет верного info.txt (нужна строка accent=#RRGGBB)";
		} else {
			const std::string probe = "/tmp/tw_probe.ttf";
			ok = Zip_Extract(zip, "regular.ttf", probe);
			unlink(probe.c_str());
			if (!ok)
				note = "В архиве нет файла regular.ttf";
		}
		DataManager::SetValue("tw_look_ok", ok ? 1 : 0);
		DataManager::SetValue("tw_look_note", note);
		gui_changePage("look_view");
	} else if (arg == "apply") {
		const std::string zip = DataManager::GetStrValue("tw_look_sel");
		if (DataManager::GetStrValue("tw_look_kind") == "themes") {
			UserTheme theme;
			if (!Theme_From_Info(Info_Parse(look_info(zip)), theme))
				return 0;
			DataManager::SetValue("tw_theme_custom", Theme_To_Setting(theme));
		} else {
			DataManager::SetValue("tw_font", "custom");
			DataManager::SetValue("tw_font_zip", zip);
		}
		DataManager::Flush();
		PageManager::RequestReload();
	}
	return 0;
}
"""
edit('gui/action.cpp', lambda s: '#include "twlook.hpp"\n' + sub1('static void fm_fav_check()', LOOK_CPP[1:] + '\nstatic void fm_fav_check()')(s))
edit('gui/action.cpp', sub1('ADD_ACTION(fminfo);', 'ADD_ACTION(fminfo);\n\t\tADD_ACTION(fmlook);'))
edit('gui/objects.hpp', sub1('int fminfo(std::string arg);', 'int fminfo(std::string arg);\n\tint fmlook(std::string arg);'))

def look_xml(s):
    def button(x, y, icon, label, actions, cond='', style='main_button_half_height'):
        return (f'<button style="{style}">{cond}<placement x="{x}" y="{y}"/><text>{label}</text>'
                f'<icon resource="{icon}"/><actions>{actions}</actions></button>\n')
    when = lambda var, val, op='=': f'<condition var1="{var}" op="{op}" var2="{val}"/>'
    act = lambda f, v: f'<action function="{f}">{v}</action>'
    def head(title, sub=''):
        return ('<template name="page"/>\n'
                f'<text style="text_l"><placement x="%col1_x_header%" y="%row3_header_y%"/><text>{title}</text></text>\n'
                + (f'<text style="text_m"><placement x="%col1_x_header%" y="%row4_header_y%"/><text>{sub}</text></text>\n' if sub else ''))
    nav = lambda back: ''.join(f'<action><touch key="{k}"/>{act("page", p)}</action>\n' for k, p in (('back', back), ('home', 'main')))
    text = lambda y, value: f'<text style="text_m"><placement x="%indent%" y="{y}"/><text>{value}</text></text>\n'
    def inside(page, extra):
        i = s.index(f'<page name="{page}">')
        j = s.index('</page>', i)
        return s[:j] + extra + s[j:]

    # add-ons come from custom/addons
    s = sub1('<action function="page">addons</action>\n', '<action function="fmlook">addons</action>\n')(s)
    i = s.index('<page name="addons">')
    j = s.index('</page>', i)
    part = s[i:j]
    part, n = re.subn(r'<button style="main_button_half_height"><placement x="%(?:indent|center_x)%" y="%row21a_y%"/>.*?</button>\n', '', part, flags=re.S)
    assert n == 2, n
    part = sub1('default="/external_sd/usr_addons"', 'default="/sdcard/custom/addons"')(part)
    for internal, label in ((0, '{@fmx_dir_card=Folder: SD card}'), (1, '{@fmx_dir_int=Folder: internal}')):
        part += button('%indent%', '%row21a_y%', 'ic_storage', label, act('fmlook', 'where'), when('tw_custom_internal', internal))
    s = s[:i] + part + s[j:]

    extra = ''
    for internal, label in ((0, '{@fmx_dir_card=Folder: SD card}'), (1, '{@fmx_dir_int=Folder: internal}')):
        extra += button('%center_x%', '%row18a_y%', 'ic_storage', label, act('fmlook', 'where'), when('tw_custom_internal', internal))
    s = inside('settings', extra)

    # a built-in colour or mode takes the place of a theme from the folder
    i = s.index('<page name="settings_palette">')
    j = s.index('</page>', i)
    part = s[i:j]
    part, n = re.subn(r'<action function="setpalette"/>', act('set', 'tw_theme_custom=') + '<action function="setpalette"/>', part)
    assert n >= 2
    for mode, x, y, label in ((0, '%indent%', '%row14_y%', '{@fmx_t_dark=Dark}'), (1, '%center_x%', '%row14_y%', '{@fmx_t_white=White}'),
                              (2, '%indent%', '%row17_y%', '{@fmx_t_accent=Accent}')):
        for chosen, icon in ((True, 'ic_ok'), (False, 'ic_palette')):
            part += button(x, y, icon, label, act('set', f'tw_theme_mode={mode}') + act('set', 'tw_theme_custom=') + act('setpalette', ''),
                           when('tw_theme_mode', mode, '=' if chosen else '!='))
    part += button('%center_x%', '%row17_y%', 'ic_open', '{@fmx_from_folder=From folder}', act('fmlook', 'themes'))
    s = s[:i] + part + s[j:]

    extra = button('%center_x%', '%row8_y%', 'ic_open', '{@fmx_from_folder=From folder}', act('fmlook', 'fonts'))
    extra += button('%indent%', '%row17_y%', 'ic_resize', '{@fmx_text_size=Text size}', act('page', 'settings_size'))
    s = inside('settings_font', extra)

    pages = ('<page name="settings_size">\n' + head('{@fmx_text_size=Text size}', '{@fmx_size_hint=Apply to redraw the screen}')
             + '<slidervalue><placement x="%indent%" y="%row5_y%" w="%content_width%"/>'
               '<text>{@fmx_size_now=Size}: %tw_font_size%%</text>'
               '<data variable="tw_font_size" min="80" max="125" step="5" showcurr="0" changeondrag="1"/></slidervalue>\n'
             + button('%center_x%', '%row21a_y%', 'ic_apply', '{@fmx_apply=Apply}', act('setpalette', ''))
             + button('%indent%', '%row21a_y%', 'ic_defaults', '100%', act('set', 'tw_font_size=100') + act('setpalette', ''))
             + nav('settings_font') + '</page>\n')
    pages += ('<page name="look_list">\n' + head('{@fmx_from_folder=From folder}', '%tw_look_dir%')
              + '<fileselector style="fileselector"><placement x="%indent%" y="%row1_y%" w="%content_width%" h="1300"/>'
                '<filter folders="0" files="1" nav="0" extn=".zip"/><path name="tw_look_dir" default="/sdcard/custom/themes"/>'
                '<data name="tw_look_zip"/><selection name="tw_look_file"/></fileselector>\n'
              + f'<action><condition var1="tw_look_zip" op="modified"/>{act("fmlook", "view")}</action>\n'
              + f'<action><touch key="back"/>{act("page", "settings")}</action>\n<action><touch key="home"/>{act("page", "main")}</action>\n</page>\n')
    pages += ('<page name="look_view">\n' + head('%tw_look_name%')
              + text(350, '{@fmx_by=Author}: %tw_look_author%') + text(420, '{@fmx_ver=Version}: %tw_look_version%')
              + text(500, '%tw_look_desc%') + text(640, '%tw_look_note%')
              + button('%center_x%', '%row21a_y%', 'ic_apply', '{@fmx_apply=Apply}', act('fmlook', 'apply'), when('tw_look_ok', 1))
              + nav('look_list') + '</page>\n')
    return sub1('<page name="settings_font">', pages + '\t\t<page name="settings_font">')(s)
edit('gui/theme/common/portrait.xml', look_xml)
used_icons.update(('ic_storage', 'ic_resize', 'ic_defaults'))

# 29. appearance settings: status bar, splash picture, what the lock screen shows
SPLASH = '/cache/.twrp_splash.png'
edit('data.cpp', sub1('mPersist.SetValue("tw_adb_root", "1");', 'mPersist.SetValue("tw_adb_root", "1");\n'
     + ''.join(f'\tmPersist.SetValue("{k}", "{v}");\n' for k, v in (
         ('tw_sb_clock', 1), ('tw_sb_cpu', 1), ('tw_sb_batt', 1),
         ('tw_lock_clock', 1), ('tw_lock_date', 1), ('tw_lock_batt', 1), ('tw_lock_notes', 1))).rstrip('\n')))

# the status bar: what is shown and where the clock stands
def status_bar(s):
    def text(conds, x, value, placement=None):
        c = ''.join(f'<condition var1="{a}" op="{op}" var2="{b}"/>' for a, op, b in conds)
        p = f' placement="{placement}"' if placement is not None else ''
        return (f'<text color="%text_color%"><conditions>{c}</conditions><font resource="font_m"/>'
                f'<placement x="{x}" y="%row1_header_y%"{p}/><text>{value}</text></text>\n\t\t\t')
    left, middle, right = ('%indent%', None), ('%center_x%', 5), ('%indent_right%', 1)
    def bar(battery):
        cpu = '{@cpu_temp=CPU: %tw_cpu_temp% °C}'
        out = ''
        for where, clock in ((left, 0), (middle, 1), (right, 2)):
            out += text([('tw_sb_clock', '=', clock)], where[0], '%tw_time%', where[1])
        # what stood where the clock now is moves to the middle
        for conds, where in (([('tw_sb_clock', '!=', 0)], left), ([('tw_sb_clock', '=', 0)], middle)):
            base = [('tw_sb_cpu', '=', 1)] + conds
            out += text(base + [('tw_no_cpu_temp', '=', 0)], where[0], cpu, where[1])
            out += text(base + [('tw_no_cpu_temp', '=', 1)], where[0], '%tw_version%', where[1])
        if battery:
            for conds, where in (([('tw_sb_clock', '!=', 2)], right), ([('tw_sb_clock', '=', 2)], middle)):
                out += text([('tw_sb_batt', '=', 1), ('tw_no_battery_percent', '=', 0), ('tw_battery', '&gt;', 0),
                             ('tw_battery', '&lt;', 101)] + conds, where[0], '{@battery_pct=Battery: %tw_battery%}', where[1])
        return out
    for name, battery in (('page', True), ('page_main', False)):
        m = re.search(rf'<template name="{name}">.*?</template>', s, re.S)
        part = m.group(0)
        a = re.search(r'<text color="%text_color%">\s*<condition var1="tw_no_cpu_temp" var2="1"/>', part).start()
        mark = '<!-- Custom position for status bar items if defined END -->'
        b = part.index(mark) + len(mark)
        part = part[:a] + bar(battery) + part[b:]
        s = s[:m.start()] + part + s[m.end():]
    return s
edit('gui/theme/portrait_hdpi/ui.xml', status_bar)

# the picture at start: /cache is there before the settings and the card are
edit('gui/gui.cpp', sub1('''		flip();
		PageManager::ReleasePackage("splash");
	}''', '''		flip();
		PageManager::ReleasePackage("splash");
		gui_user_splash();
	}'''))
edit('gui/gui.cpp', sub1('extern "C" int gui_init(void)\n{', r"""// a picture of the user's own, over the usual one, fitted to the screen
static void gui_user_splash()
{
	PartitionManager.Mount_By_Path("/cache", false);
	if (access("/cache/.twrp_splash.png", R_OK) != 0)
		return;
	gr_surface picture = NULL, scaled = NULL;
	if (res_create_surface("/cache/.twrp_splash.png", &picture) < 0 || !picture)
		return;
	const float w = gr_fb_width(), h = gr_fb_height();
	const float scale = std::min(w / gr_get_width(picture), h / gr_get_height(picture));
	if (res_scale_surface(picture, &scaled, scale, scale) == 0 && scaled) {
		const int sw = gr_get_width(scaled), sh = gr_get_height(scaled);
		gr_color(0, 0, 0, 255);
		gr_fill(0, 0, w, h);
		gr_blit(scaled, 0, 0, sw, sh, (w - sw) / 2, (h - sh) / 2);
		flip();
		res_free_surface(scaled);
	}
	res_free_surface(picture);
}

extern "C" int gui_init(void)
{"""))
edit('gui/gui.cpp', lambda s: '#include <algorithm>\n#include "partitions.hpp"\n' + s)

SPLASH_CPP = r"""	} else if (arg == "splashes") {
		DataManager::SetValue("tw_look_kind", "splash");
		DataManager::SetValue("tw_look_dir", custom_folder("splash"));
		DataManager::SetValue("tw_look_zip", "");
		gui_changePage("splash_list");
	} else if (arg == "splash") {
		const std::string file = DataManager::GetStrValue("tw_look_zip");
		if (file.empty())
			return 0;
		DataManager::SetValue("tw_look_zip", "");
		const bool ok = set_splash(file);
		DataManager::SetValue("tw_splash_msg", ok ? "Заставка сохранена, появится при следующем запуске"
				: "Не подходит: нужна картинка PNG до 8 МБ, а раздел /cache должен монтироваться");
		gui_changePage("settings_splash");
	} else if (arg == "nosplash") {
		PartitionManager.Mount_By_Path("/cache", false);
		unlink("/cache/.twrp_splash.png");
		DataManager::SetValue("tw_splash_msg", "Возвращена обычная заставка");
	} else if (arg == "where") {"""
edit('gui/action.cpp', sub1('\t} else if (arg == "where") {', SPLASH_CPP))
edit('gui/action.cpp', sub1('for (const char* name : { "themes", "fonts", "addons" })', 'for (const char* name : { "themes", "fonts", "addons", "splash" })'))
edit('gui/action.cpp', sub1('int GUIAction::fmlook(std::string arg)', r"""// copied to /cache only once it has been read as a picture
static bool set_splash(const std::string& file)
{
	struct stat st;
	if (stat(file.c_str(), &st) != 0 || st.st_size <= 0 || st.st_size > (8 << 20))
		return false;
	gr_surface picture = NULL;
	if (res_create_surface(file.c_str(), &picture) < 0 || !picture)
		return false;
	const bool fits = gr_get_width(picture) <= 4096 && gr_get_height(picture) <= 4096;
	res_free_surface(picture);
	if (!fits || !PartitionManager.Mount_By_Path("/cache", false))
		return false;
	const char* part = "/cache/.twrp_splash.part";
	if (TWFunc::copy_file(file, part, 0644) != 0 || rename(part, "/cache/.twrp_splash.png") != 0) {
		unlink(part);
		return false;
	}
	sync();
	return true;
}

int GUIAction::fmlook(std::string arg)"""))

# the lock screen shows what was chosen
def lock_screen(s):
    s = sub1('''		Text(middle, mRenderY + 70, DataManager::GetStrValue("tw_time"), mBigFont, mTextColor, mRenderW);
		// the pattern and the keypad are tall: fewer notifications above them
		Notes(mRenderY + 170, kind == LOCK_PASSWORD ? 3 : 2);''', '''		if (DataManager::GetIntValue("tw_lock_clock"))
			Text(middle, mRenderY + 70, DataManager::GetStrValue("tw_time"), mBigFont, mTextColor, mRenderW);
		std::string line;
		if (DataManager::GetIntValue("tw_lock_date")) {
			const time_t now = time(NULL);
			tm parts;
			char day[16];
			if (localtime_r(&now, &parts) && strftime(day, sizeof(day), "%d.%m.%Y", &parts))
				line = day;
		}
		const int charge = DataManager::GetIntValue("tw_battery");
		if (DataManager::GetIntValue("tw_lock_batt") && charge > 0 && charge <= 100)
			line += (line.empty() ? "" : "   ") + std::to_string(charge) + "%";
		if (!line.empty())
			Text(middle, mRenderY + 150, line, mFont, mTextColor, mRenderW);
		// the pattern and the keypad are tall: fewer notifications above them
		if (DataManager::GetIntValue("tw_lock_notes"))
			Notes(mRenderY + (line.empty() ? 170 : 215), 2);''')(s)
    return sub1('std::string s = DataManager::GetStrValue("tw_time") + "|"',
                'std::string s = DataManager::GetStrValue("tw_battery") + "|" + DataManager::GetStrValue("tw_time") + "|"')(s)
edit('gui/twlock.cpp', lock_screen)

def appearance(s):
    def button(x, y, icon, label, actions, cond=''):
        return (f'<button style="main_button_half_height">{cond}<placement x="{x}" y="{y}"/><text>{label}</text>'
                f'<icon resource="{icon}"/><actions>{actions}</actions></button>\n')
    when = lambda var, val, op='=': f'<condition var1="{var}" op="{op}" var2="{val}"/>'
    act = lambda f, v: f'<action function="{f}">{v}</action>'
    def head(title, sub=''):
        return ('<template name="page"/>\n'
                f'<text style="text_l"><placement x="%col1_x_header%" y="%row3_header_y%"/><text>{title}</text></text>\n'
                + (f'<text style="text_m"><placement x="%col1_x_header%" y="%row4_header_y%"/><text>{sub}</text></text>\n' if sub else ''))
    nav = lambda back: ''.join(f'<action><touch key="{k}"/>{act("page", p)}</action>\n' for k, p in (('back', back), ('home', 'main')))

    # colours and font move from the settings into one page with the rest of the appearance
    i = s.index('<page name="settings">')
    j = s.index('</page>', i)
    part, n = re.subn(r'<button style="main_button_half_height"><placement x="%(?:indent|center_x)%" y="%row21a_y%"/>'
                      r'<text>\{@(?:palette_btn|fmx_font)=[^}]*\}</text>.*?</button>\n?', '', s[i:j], flags=re.S)
    assert n == 2, n
    part += button('%indent%', '%row21a_y%', 'ic_palette', '{@fmx_appear=Appearance}', act('page', 'settings_look'))
    part += button('%center_x%', '%row21a_y%', 'ic_clock', '{@fmx_statusbar=Status bar}', act('page', 'settings_bar'))
    s = s[:i] + part + s[j:]
    for name in ('settings_palette', 'settings_font', 'look_list'):
        i = s.index(f'<page name="{name}">')
        j = s.index('</page>', i)
        part, n = re.subn(r'(<touch key="back"/>(?:</action>)?\s*<action function="page">)settings(</action>)', r'\1settings_look\2', s[i:j])
        assert n == 1, (name, n)
        s = s[:i] + part + s[j:]

    pages = '<page name="settings_look">\n' + head('{@fmx_appear=Appearance}')
    pages += button('%indent%', '%row5_y%', 'ic_palette', '{@palette_btn=Colours}', act('page', 'settings_palette'))
    pages += button('%center_x%', '%row5_y%', 'ic_language', '{@fmx_font=Font}', act('page', 'settings_font'))
    pages += button('%indent%', '%row8_y%', 'ic_resize', '{@fmx_text_size=Text size}', act('page', 'settings_size'))
    pages += button('%center_x%', '%row8_y%', 'ic_image', '{@fmx_splash=Splash}',
                    act('set', 'tw_splash_msg=') + act('page', 'settings_splash'))
    pages += button('%indent%', '%row11_y%', 'ic_lock', '{@fmx_lockview=Lock screen}', act('page', 'settings_lockview'))
    pages += nav('settings') + '</page>\n'

    pages += '<page name="settings_bar">\n' + head('{@fmx_statusbar=Status bar}')
    for n, label in enumerate(('{@fmx_clock_left=Clock: left}', '{@fmx_clock_mid=Clock: middle}',
                               '{@fmx_clock_right=Clock: right}', '{@fmx_clock_off=Clock: hidden}')):
        pages += button('%indent%', '%row5_y%', 'ic_clock', label, act('set', f'tw_sb_clock={(n + 1) % 4}'), when('tw_sb_clock', n))
    def switch(x, y, var, icon, on, off):
        return (button(x, y, 'ic_ok', on, act('set', f'{var}=0'), when(var, 1))
                + button(x, y, 'ic_cancel', off, act('set', f'{var}=1'), when(var, 0)))
    pages += switch('%indent%', '%row8_y%', 'tw_sb_cpu', 'ic_ok', '{@fmx_cpu_on=Temperature: shown}', '{@fmx_cpu_off=Temperature: hidden}')
    pages += switch('%indent%', '%row11_y%', 'tw_sb_batt', 'ic_ok', '{@fmx_batt_on=Battery: shown}', '{@fmx_batt_off=Battery: hidden}')
    pages += nav('settings') + '</page>\n'

    pages += '<page name="settings_lockview">\n' + head('{@fmx_lockview=Lock screen}')
    for y, var, on, off in (('%row5_y%', 'tw_lock_clock', '{@fmx_l_clock_on=Clock: shown}', '{@fmx_l_clock_off=Clock: hidden}'),
                            ('%row8_y%', 'tw_lock_date', '{@fmx_l_date_on=Date: shown}', '{@fmx_l_date_off=Date: hidden}'),
                            ('%row11_y%', 'tw_lock_batt', '{@fmx_batt_on=Battery: shown}', '{@fmx_batt_off=Battery: hidden}'),
                            ('%row14_y%', 'tw_lock_notes', '{@fmx_l_notes_on=Notifications: shown}', '{@fmx_l_notes_off=Notifications: hidden}')):
        pages += switch('%indent%', y, var, 'ic_ok', on, off)
    pages += button('%center_x%', '%row5_y%', 'ic_lock', '{@lock_btn=Screen lock}', act('page', 'lock_setup'))
    pages += nav('settings_look') + '</page>\n'

    pages += ('<page name="settings_splash">\n' + head('{@fmx_splash=Splash}', '{@fmx_splash_hint=PNG from the custom/splash folder}')
              + '<text style="text_m"><placement x="%indent%" y="%row2_y%"/><text>%tw_splash_msg%</text></text>\n'
              + button('%indent%', '%row8_y%', 'ic_open', '{@fmx_from_folder=From folder}', act('fmlook', 'splashes'))
              + button('%center_x%', '%row8_y%', 'ic_defaults', '{@fmx_splash_std=Usual}', act('fmlook', 'nosplash'))
              + nav('settings_look') + '</page>\n')
    pages += ('<page name="splash_list">\n' + head('{@fmx_splash=Splash}', '%tw_look_dir%')
              + '<fileselector style="fileselector"><placement x="%indent%" y="%row1_y%" w="%content_width%" h="1300"/>'
                '<filter folders="0" files="1" nav="0" extn=".png"/><path name="tw_look_dir" default="/sdcard/custom/themes"/>'
                '<data name="tw_look_zip"/><selection name="tw_look_file"/></fileselector>\n'
              + f'<action><condition var1="tw_look_zip" op="modified"/>{act("fmlook", "splash")}</action>\n'
              + nav('settings_splash') + '</page>\n')
    return sub1('<page name="settings_font">', pages + '\t\t<page name="settings_font">')(s)
edit('gui/theme/common/portrait.xml', appearance)
used_icons.update(('ic_clock', 'ic_image', 'ic_palette', 'ic_lock', 'ic_language'))

# 30. buttons stand in two even columns, also when some of them are hidden
shutil.copy(os.path.join(here, 'files', 'gui', 'twgrid.hpp'), os.path.join(R, 'gui', 'twgrid.hpp'))
def move_member(s):
    i = s.index('class GUIButton : ')
    j = s.index('virtual int NotifyTouch(TOUCH_STATE state, int x, int y);', i)
    return s[:i] + s[i:j] + 'void MoveTo(int x, int y);\n\tvoid GridPos(int& x, int& y) { x = mRenderX; y = mRenderY; }\n\n\t' + s[j:]
edit('gui/objects.hpp', move_member)
edit('gui/button.cpp', sub1('int GUIButton::SetRenderPos(int x, int y, int w, int h)\n{', r"""// the whole button, with the picture, the icon, the label and the touch area
void GUIButton::MoveTo(int x, int y)
{
	const int dx = x - mRenderX, dy = y - mRenderY;
	mRenderX = x;
	mRenderY = y;
	mIconX += dx;
	mIconY += dy;
	mTextX += dx;
	mTextY += dy;
	if (mButtonImg)
		mButtonImg->SetRenderPos(x, y);
	if (mButtonLabel)
		mButtonLabel->SetRenderPos(mTextX, mTextY);
	SetActionPos(x, y, mRenderW, mRenderH);
	if (mAction)
		mAction->SetActionPos(x, y, mRenderW, mRenderH);
}

int GUIButton::SetRenderPos(int x, int y, int w, int h)
{"""))

edit('gui/pages.hpp', sub1('std::vector<InputObject*> mInputs;', 'std::vector<InputObject*> mInputs;\n'
     '\tstd::vector<std::pair<GUIButton*, GridItem> > mGrid; // the buttons of the two columns\n\tbool Reflow();'))
edit('gui/pages.hpp', sub1('class Page\n{', '#include "twgrid.hpp"\nclass GUIButton;\n\nclass Page\n{'))
edit('gui/pages.cpp', sub1('''			GUIButton* element = new GUIButton(child);
			mObjects.push_back(element);''', '''			GUIButton* element = new GUIButton(child);
			xml_attribute<>* style = child->first_attribute("style");
			if (style && (!strcmp(style->value(), "main_button") || !strcmp(style->value(), "main_button_half_height"))) {
				GridItem item = GridItem();
				element->GridPos(item.x, item.y);
				mGrid.push_back(std::make_pair(element, item));
			}
			mObjects.push_back(element);'''))
edit('gui/pages.cpp', sub1('int Page::Render(void)\n{\n', r"""// true when a button has moved
bool Page::Reflow()
{
	std::vector<GridItem> items;
	for (auto& g : mGrid) {
		g.second.visible = g.first->isConditionTrue();
		items.push_back(g.second);
	}
	Grid_Layout(items, gr_fb_width() / 2);
	bool moved = false;
	for (size_t i = 0; i < mGrid.size(); i++) {
		int x, y;
		mGrid[i].first->GridPos(x, y);
		if (x != items[i].to_x || y != items[i].to_y) {
			mGrid[i].first->MoveTo(items[i].to_x, items[i].to_y);
			moved = true;
		}
	}
	return moved;
}

int Page::Render(void)
{
	Reflow();
"""))
edit('gui/pages.cpp', sub1('int Page::Update(void)\n{\n\tint retCode = 0;', 'int Page::Update(void)\n{\n\tint retCode = Reflow() ? 2 : 0;'))

def even_pages(s):
    def span(name):
        i = s.index(f'<page name="{name}">')
        return i, s.index('</page>', i)
    def take(name, label):
        nonlocal s
        i, j = span(name)
        found = [m for m in re.finditer(r'<button style="main_button_half_height">.*?</button>\n?', s[i:j], re.S) if label in m.group(0)]
        assert found, (name, label)
        part = s[i:j]
        for m in reversed(found):
            part = part[:m.start()] + part[m.end():]
        s = s[:i] + part + s[j:]
        return ''.join(m.group(0) for m in found)
    def at(buttons, x, y):
        return re.sub(r'<placement x="[^"]*" y="[^"]*"/>', f'<placement x="{x}" y="{y}"/>', buttons)
    def put(name, buttons):
        nonlocal s
        i, j = span(name)
        s = s[:j] + buttons + s[j:]

    # the settings had a fifth button on top of "Restore defaults"
    bar = take('settings', '{@fmx_statusbar=')
    lock_view = take('settings_look', '{@fmx_lockview=')
    size = take('settings_look', '{@fmx_text_size=')
    splash = take('settings_look', '{@fmx_splash=')
    put('settings_look', at(size, '%indent%', '%row8_y%') + at(splash, '%center_x%', '%row8_y%')
        + at(lock_view, '%indent%', '%row11_y%') + at(bar, '%center_x%', '%row11_y%'))
    i, j = span('settings_bar')
    s = s[:i] + s[i:j].replace('<action function="page">settings</action>', '<action function="page">settings_look</action>') + s[j:]

    clock = take('settings_bar', 'tw_sb_clock')
    cpu = take('settings_bar', 'tw_sb_cpu')
    batt = take('settings_bar', 'tw_sb_batt')
    put('settings_bar', at(clock, '%indent%', '%row5_y%') + at(cpu, '%center_x%', '%row5_y%') + at(batt, '%indent%', '%row8_y%'))
    return s
edit('gui/theme/common/portrait.xml', even_pages)

translated = ['gui/action.cpp', 'gui/twlock.cpp', 'gui/fmlist.cpp', 'partition.cpp', 'partitionmanager.cpp']
for name in translated:
    edit(name, translate)

edit('gui/twlock.cpp', sub1('const char* labels[12]', 'const std::string labels[12]'))

for lang, col in (('en', 1), ('ru', 2)):
    extra = ''.join(f'\t<string name="{s[0]}">{s[col].replace("&", "&amp;").replace("<", "&lt;")}</string>\n' for s in strings)
    edit(f'gui/theme/common/languages/{lang}.xml', lambda s: s.replace('</resources>', extra + '\t</resources>'))

# nothing in Russian may remain in the code, apart from the letters of the Russian keyboard
for name in translated:
    with open(f'{R}/{name}') as f:
        for line in f:
            code = line.split('//')[0]
            assert not re.search('[а-яё]', code, re.I) or 'йцукен' in code or 'фывапр' in code.lower() or 'ЯЧСМ' in code, \
                f'{name}: untranslated: {code.strip()}'

# addonctl (a shell script) speaks the chosen language too
edit('data.cpp', sub1('''	if (varName == "tw_adb_root")
		apply_adb_root();''', '''	if (varName == "tw_adb_root")
		apply_adb_root();
	if (varName == "tw_language")
		property_set("twrp.language", value.c_str());'''))
edit('data.cpp', sub1('''	apply_adb_root();
	gui_palette_sync();''', '''	apply_adb_root();
	property_set("twrp.language", GetStrValue("tw_language").c_str());
	gui_palette_sync();'''))

# free space of the internal storage and of the SD card for the card on the main page
edit('partitions.hpp', sub1('void Update_System_Details(', 'void Update_Home_Info();\n\tvoid Update_System_Details('))
def home_info(s):
    s = sub1('void TWPartitionManager::Update_System_Details(void) {', '''void TWPartitionManager::Update_Home_Info() {
	auto free_space = [this](const string& path) -> string {
		TWPartition* part = Find_Partition_By_Path(path);
		struct statfs st;
		if (part == NULL || !part->Mount(false) || statfs(path.c_str(), &st) != 0)
			return "";
		char number[32];
		snprintf(number, sizeof(number), "%.1f ", (double)st.f_bavail * st.f_bsize / (1024.0 * 1024 * 1024));
		string format = gui_lookup("home_free", "%s free");
		size_t at = format.find("%s");
		if (at != string::npos)
			format.replace(at, 2, number + gui_lookup("unit_gb", "GB"));
		return format;
	};
	// a locked /data says nothing about the space in it
	const bool locked = DataManager::GetIntValue("tw_is_encrypted") != 0 && DataManager::GetIntValue("tw_is_decrypted") == 0;
	const string internal = locked ? "" : free_space("/data");
	string card = free_space("/external_sd");
	TWPartition* sd = Find_Partition_By_Path("/external_sd");
	if (card.empty() && sd != NULL && sd->Is_Present)
		card = "-";
	DataManager::SetValue("tw_int_free", internal.empty() ? "-" : internal);
	DataManager::SetValue("tw_sd_free", card);
	DataManager::SetValue("tw_sd_home", card.empty() ? 0 : 1);
}

void TWPartitionManager::Update_System_Details(void) {''')(s)
    s = sub1('''	if (!Write_Fstab())
		LOGERR("Error creating fstab\\n");
	return;''', '''	Update_Home_Info();
	if (!Write_Fstab())
		LOGERR("Error creating fstab\\n");
	return;''')(s)
    # a card put in or taken out while TWRP runs
    start = s.index('void TWPartitionManager::Handle_Uevent(')
    end = s.index('Found no matching fstab entry', start)
    body = s[start:end]
    assert body.count('return;') == 2
    return s[:start] + body.replace('return;', 'Update_Home_Info();\n\t\t\t\t\treturn;') + s[end:]
edit('partitionmanager.cpp', home_info)
edit('data.cpp', sub1('mPersist.SetValue("tw_adb_root", "1");',
                      'mPersist.SetValue("tw_adb_root", "1");\n\tmData.SetValue("tw_sd_home", "0");'))
