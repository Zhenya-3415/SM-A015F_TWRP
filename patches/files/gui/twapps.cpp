// Installed applications: packages.xml (text or Android binary XML), names from the apk
#include <dirent.h>
#include <ftw.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <sys/stat.h>
#include <unistd.h>
#include <algorithm>
#include <map>

#include <ziparchive/zip_archive.h>

#include "rapidxml.hpp"
#include "fmlist.hpp"
#include "twapps.hpp"
#include "twstate.hpp"

namespace {

std::string root;                  // empty on the phone
std::vector<App> all, shown;
int view_sort = 0;
bool view_system = false;

bool read_file(const std::string& path, std::string& out, size_t limit = 32 << 20)
{
	FILE* f = fopen(path.c_str(), "rbe");
	if (!f)
		return false;
	char buf[65536];
	size_t n;
	out.clear();
	while (out.size() < limit && (n = fread(buf, 1, sizeof(buf), f)) > 0)
		out.append(buf, n);
	fclose(f);
	return true;
}

// ---- packages.xml

typedef std::map<std::string, std::string> Attrs;

// Android 12 binary XML; numbers become text the way the text form writes them
bool abx_packages(const std::string& in, std::vector<Attrs>& out)
{
	size_t at = 4;
	std::vector<std::string> pool;
	bool bad = false;
	auto number = [&](int bytes) {
		uint64_t v = 0;
		if (at + bytes > in.size()) {
			bad = true;
			at = in.size();
			return v;
		}
		while (bytes--)
			v = v << 8 | (unsigned char)in[at++];
		return v;
	};
	auto text = [&]() {
		size_t n = number(2);
		if (at + n > in.size()) {
			bad = true;
			at = in.size();
			return std::string();
		}
		at += n;
		return in.substr(at - n, n);
	};
	auto interned = [&]() {
		uint64_t i = number(2);
		if (i == 0xffff) {
			pool.push_back(text());
			return pool.back();
		}
		if (i >= pool.size()) {
			bad = true;
			return std::string();
		}
		return pool[i];
	};
	int depth = 0;
	Attrs* current = NULL;
	while (at < in.size() && !bad) {
		const int token = (unsigned char)in[at++];
		const int command = token & 15, type = token >> 4;
		if (command == 2) {                       // start of a tag
			const std::string name = interned();
			current = NULL;
			if (depth == 1 && name == "package") {
				out.push_back(Attrs());
				current = &out.back();
			}
			depth++;
		} else if (command == 3) {                // end of a tag
			interned();
			current = NULL;
			depth--;
		} else if (command == 15) {               // attribute
			const std::string name = interned();
			std::string value;
			char num[32];
			switch (type) {
			case 2: value = text(); break;
			case 3: value = interned(); break;
			case 4: case 5: text(); break;        // bytes: not needed here
			case 6: case 7:
				snprintf(num, sizeof(num), type == 7 ? "%x" : "%u", (unsigned)number(4));
				value = num;
				break;
			case 8: case 9:
				snprintf(num, sizeof(num), type == 9 ? "%llx" : "%llu", (unsigned long long)number(8));
				value = num;
				break;
			case 10: number(4); break;
			case 11: number(8); break;
			case 12: value = "true"; break;
			case 13: value = "false"; break;
			default: bad = true;
			}
			if (current)
				(*current)[name] = value;
		} else if (command > 3 && type == 2) {    // text, comments and the like
			text();
		} else if (command > 3 && type == 3) {
			interned();
		}
	}
	return !bad;
}

bool text_packages(std::string in, std::vector<Attrs>& out)
{
	in.push_back('\0');
	rapidxml::xml_document<> doc;
	doc.parse<0>(&in[0]);
	rapidxml::xml_node<>* top = doc.first_node("packages");
	if (!top)
		return false;
	for (rapidxml::xml_node<>* n = top->first_node("package"); n; n = n->next_sibling("package")) {
		out.push_back(Attrs());
		for (rapidxml::xml_attribute<>* a = n->first_attribute(); a; a = a->next_attribute())
			out.back()[a->name()] = a->value();
	}
	return true;
}

// ---- the name of an application, from its apk

uint32_t le(const std::string& d, size_t at, int bytes)
{
	uint32_t v = 0;
	if (at + bytes > d.size())
		return 0;
	while (bytes--)
		v = v << 8 | (unsigned char)d[at + bytes];
	return v;
}

std::string utf8(uint32_t c)
{
	std::string s;
	if (c < 0x80) {
		s += (char)c;
	} else if (c < 0x800) {
		s += (char)(0xc0 | c >> 6);
		s += (char)(0x80 | (c & 63));
	} else if (c < 0x10000) {
		s += (char)(0xe0 | c >> 12);
		s += (char)(0x80 | (c >> 6 & 63));
		s += (char)(0x80 | (c & 63));
	} else {
		s += (char)(0xf0 | c >> 18);
		s += (char)(0x80 | (c >> 12 & 63));
		s += (char)(0x80 | (c >> 6 & 63));
		s += (char)(0x80 | (c & 63));
	}
	return s;
}

// entry "i" of the string pool chunk at "pool"
std::string pool_string(const std::string& d, size_t pool, uint32_t i)
{
	if (le(d, pool, 2) != 1 || i >= le(d, pool + 8, 4))
		return "";
	const bool is_utf8 = le(d, pool + 16, 4) & 0x100;
	size_t at = pool + le(d, pool + 20, 4) + le(d, pool + 28 + 4 * i, 4);
	std::string out;
	if (is_utf8) {
		at += le(d, at, 1) & 0x80 ? 2 : 1;            // length in characters
		uint32_t n = le(d, at++, 1);
		if (n & 0x80)
			n = (n & 0x7f) << 8 | le(d, at++, 1);
		if (at + n <= d.size())
			out = d.substr(at, n);
	} else {
		uint32_t n = le(d, at, 2);
		at += 2;
		if (n & 0x8000) {
			n = (n & 0x7fff) << 16 | le(d, at, 2);
			at += 2;
		}
		for (uint32_t k = 0; k < n && at + 2 <= d.size() && k < 4096; k++, at += 2) {
			uint32_t c = le(d, at, 2);
			if (c >= 0xd800 && c < 0xdc00 && k + 1 < n) {
				c = 0x10000 + ((c - 0xd800) << 10) + (le(d, at + 2, 2) - 0xdc00);
				k++;
				at += 2;
			}
			out += utf8(c);
		}
	}
	return out;
}

// android:label of <application>: a text, or the number of a resource
bool manifest_label(const std::string& d, std::string& text, uint32_t& id)
{
	if (le(d, 0, 2) != 3)
		return false;
	size_t pool = 0, map = 0, map_n = 0;
	for (size_t at = 8; at + 8 <= d.size();) {
		const uint32_t type = le(d, at, 2), size = le(d, at + 4, 4);
		if (size < 8 || at + size > d.size())
			break;
		if (type == 1 && !pool) {
			pool = at;
		} else if (type == 0x180) {
			map = at + 8;
			map_n = (size - 8) / 4;
		} else if (type == 0x102 && pool_string(d, pool, le(d, at + 20, 4)) == "application") {
			const size_t first = at + 16 + le(d, at + 24, 2);
			const uint32_t each = le(d, at + 26, 2), count = le(d, at + 28, 2);
			for (uint32_t i = 0; i < count; i++) {
				const size_t a = first + i * each;
				const uint32_t name = le(d, a + 4, 4);
				// named by its resource number, or else by the word
				if (!((name < map_n && le(d, map + 4 * name, 4) == 0x01010001)
						|| pool_string(d, pool, name) == "label"))
					continue;
				const uint32_t kind = le(d, a + 15, 1), value = le(d, a + 16, 4);
				if (kind == 1)
					id = value;
				else if (kind == 3)
					text = pool_string(d, pool, value);
				return true;
			}
			return false;
		}
		at += size;
	}
	return false;
}

// the value of a resource, in the wanted language if the apk has it
std::string resource_text(const std::string& d, uint32_t id, const std::string& language)
{
	for (int hops = 0; hops < 5; hops++) {
		size_t strings = 0;
		int best = 0;
		uint32_t best_kind = 0, best_value = 0;
		for (size_t at = le(d, 2, 2); at + 8 <= d.size();) {
			const uint32_t type = le(d, at, 2), size = le(d, at + 4, 4);
			if (size < 8 || at + size > d.size())
				break;
			if (type == 1 && !strings) {
				strings = at;
			} else if (type == 0x200 && le(d, at + 8, 4) == id >> 24) {
				for (size_t c = at + le(d, at + 2, 2); c + 8 <= at + size;) {
					const uint32_t ct = le(d, c, 2), cs = le(d, c + 4, 4), head = le(d, c + 2, 2);
					if (cs < 8 || c + cs > at + size)
						break;
					if (ct == 0x201 && le(d, c + 8, 1) == (id >> 16 & 0xff)) {
						const uint32_t flags = le(d, c + 9, 1), count = le(d, c + 12, 4);
						const uint32_t start = le(d, c + 16, 4), entry = id & 0xffff;
						// the language of this configuration: two letters or nothing
						std::string lang = d.substr(c + 28, 2);
						if (lang.size() < 2 || !lang[0])
							lang.clear();
						const int score = lang == language ? 4 : lang.empty() ? 3 : lang == "en" ? 2 : 1;
						uint32_t offset = 0xffffffff;
						if (flags & 1) {                  // sparse: pairs of number and place
							for (uint32_t i = 0; i < count; i++)
								if (le(d, c + head + 4 * i, 2) == entry)
									offset = le(d, c + head + 4 * i + 2, 2) * 4;
						} else if (entry < count) {
							if (flags & 2) {              // 16 bit places
								const uint32_t o = le(d, c + head + 2 * entry, 2);
								if (o != 0xffff)
									offset = o * 4;
							} else {
								offset = le(d, c + head + 4 * entry, 4);
							}
						}
						const size_t e = c + start + offset;
						if (offset != 0xffffffff && score > best && e + 8 <= c + cs) {
							const uint32_t ef = le(d, e + 2, 2);
							if (ef & 8) {                 // compact entry
								best = score;
								best_kind = ef >> 8;
								best_value = le(d, e + 4, 4);
							} else if (!(ef & 1)) {
								const size_t v = e + le(d, e, 2);
								best = score;
								best_kind = le(d, v + 3, 1);
								best_value = le(d, v + 4, 4);
							}
						}
					}
					c += cs;
				}
			}
			at += size;
		}
		if (best_kind == 3)
			return pool_string(d, strings, best_value);
		if (best_kind != 1 || !best)
			return "";
		id = best_value;                              // points at another resource
	}
	return "";
}

bool zip_entry(ZipArchiveHandle zip, const char* name, std::string& out)
{
	ZipEntry entry;
	if (FindEntry(zip, name, &entry) != 0 || entry.uncompressed_length > (96u << 20))
		return false;
	out.resize(entry.uncompressed_length);
	return ExtractToMemory(zip, &entry, (uint8_t*)&out[0], out.size()) == 0;
}

std::string apk_label(const std::string& apk, const std::string& language)
{
	ZipArchiveHandle zip;
	if (OpenArchive(apk.c_str(), &zip) != 0) {
		CloseArchive(zip);
		return "";
	}
	std::string manifest, table, text;
	uint32_t id = 0;
	if (zip_entry(zip, "AndroidManifest.xml", manifest) && manifest_label(manifest, text, id)
			&& id && zip_entry(zip, "resources.arsc", table))
		text = resource_text(table, id, language);
	CloseArchive(zip);
	for (char& c : text)
		if ((unsigned char)c < 32)
			c = ' ';
	return text;
}

bool ends_apk(const std::string& s)
{
	return s.size() > 4 && s.compare(s.size() - 4, 4, ".apk") == 0;
}

std::vector<std::string> apks(const std::string& path)
{
	std::vector<std::string> out;
	if (ends_apk(path)) {
		out.push_back(path);
		return out;
	}
	if (DIR* d = opendir(path.c_str())) {
		while (dirent* e = readdir(d))
			if (ends_apk(e->d_name))
				out.push_back(path + "/" + e->d_name);
		closedir(d);
	}
	// base.apk first, the split parts after it
	std::sort(out.begin(), out.end(), [](const std::string& a, const std::string& b) {
		const bool x = a.find("/split_") != std::string::npos, y = b.find("/split_") != std::string::npos;
		return x != y ? y : a < b;
	});
	return out;
}

// where a path of the running system is found in the recovery
std::string here(const std::string& path)
{
	if (path.compare(0, 8, "/system/") == 0 && access((root + "/system_root/system").c_str(), F_OK) == 0)
		return root + "/system_root" + path;
	return root + path;
}

bool safe_name(const std::string& pkg)
{
	if (pkg.find('.') == std::string::npos || pkg[0] == '.')
		return false;
	for (char c : pkg)
		if (!isalnum((unsigned char)c) && c != '.' && c != '_')
			return false;
	return true;
}

std::vector<std::string> data_dirs(const std::string& pkg)
{
	return { root + "/data/data/" + pkg, root + "/data/user_de/0/" + pkg,
		 root + "/data/media/0/Android/data/" + pkg, root + "/data/media/0/Android/obb/" + pkg };
}

int remove_entry(const char* path, const struct stat*, int, struct FTW*)
{
	return remove(path);
}

// never follows links and never crosses into another partition
bool remove_tree(const std::string& path)
{
	struct stat st;
	if (lstat(path.c_str(), &st) != 0)
		return true;
	return nftw(path.c_str(), remove_entry, 32, FTW_DEPTH | FTW_PHYS | FTW_MOUNT) == 0;
}

bool copy_file(const std::string& from, const std::string& to)
{
	int in = open(from.c_str(), O_RDONLY | O_CLOEXEC);
	if (in < 0)
		return false;
	int out = open(to.c_str(), O_WRONLY | O_CREAT | O_EXCL | O_CLOEXEC, 0644);
	bool ok = out >= 0;
	char buf[65536];
	ssize_t n;
	while (ok && (n = read(in, buf, sizeof(buf))) != 0)
		ok = n > 0 && write(out, buf, n) == n;
	close(in);
	if (out >= 0 && close(out) != 0)
		ok = false;
	return ok;
}

} // namespace

void Apps_Root(const std::string& prefix) { root = prefix; }

std::vector<App>& Apps_List() { return shown; }

void Apps_View(int sort, bool system)
{
	view_sort = sort;
	view_system = system;
	shown.clear();
	for (const App& a : all)
		if (system || !a.system)
			shown.push_back(a);
	std::stable_sort(shown.begin(), shown.end(), [sort](const App& a, const App& b) {
		if (sort == 1 && a.size != b.size)
			return a.size > b.size;                  // largest first
		if (sort == 2 && a.installed != b.installed)
			return a.installed > b.installed;        // newest first
		return strcasecmp(a.label.c_str(), b.label.c_str()) < 0;
	});
}

int Apps_Load(const std::string& language)
{
	all.clear();
	shown.clear();
	std::string xml;
	if (!read_file(root + "/data/system/packages.xml", xml))
		return APPS_LOCKED;
	std::vector<Attrs> packages;
	const bool binary = xml.size() > 4 && memcmp(xml.data(), "ABX\0", 4) == 0;
	if (binary ? !abx_packages(xml, packages) : !text_packages(xml, packages))
		return APPS_UNREADABLE;
	std::set<std::string> off;
	State_Read(root + "/data/system/users/0", off);
	long left = 600000;                             // files looked at for the sizes
	for (Attrs& p : packages) {
		App a;
		a.pkg = p["name"];
		a.disabled = off.count(a.pkg) != 0;
		const std::string code = p["codePath"];
		if (a.pkg.empty() || code.empty())
			continue;
		const std::string flags = p.count("publicFlags") ? p["publicFlags"] : p["flags"];
		a.system = (strtoul(flags.c_str(), NULL, 10) & 1) || code.compare(0, 6, "/data/") != 0;
		const std::string time = p.count("it") ? p["it"] : p["ft"];
		a.installed = strtoll(time.c_str(), NULL, 16);
		a.path = here(code);
		const std::vector<std::string> files = apks(a.path);
		if (!files.empty())
			a.label = apk_label(files[0], language);
		if (a.label.empty())
			a.label = a.pkg;
		a.size = 0;
		if (code.compare(0, 6, "/data/") == 0) {
			a.size += Fm_Dir_Size(a.path, left);
		} else {
			struct stat st;
			for (const std::string& f : files)
				if (stat(f.c_str(), &st) == 0)
					a.size += st.st_size;
		}
		if (safe_name(a.pkg))
			for (const std::string& dir : data_dirs(a.pkg))
				a.size += Fm_Dir_Size(dir, left);
		all.push_back(a);
	}
	Apps_View(view_sort, view_system);
	return APPS_OK;
}

int Apps_Enable(const std::string& pkg, bool enable)
{
	const int result = State_Set(root + "/data/system/users/0", pkg, enable);
	if (result == STATE_OK) {
		for (App& a : all)
			if (a.pkg == pkg)
				a.disabled = !enable;
		Apps_View(view_sort, view_system);
	}
	return result;
}

// only what was installed into /data can be taken off
bool Apps_Removable(const App& a)
{
	const std::string base = root + "/data/app/";
	return safe_name(a.pkg) && a.path.compare(0, base.size(), base) == 0
			&& a.path.size() > base.size() && a.path.find("/..") == std::string::npos
			&& a.path[base.size()] != '/';
}

bool Apps_Save(const App& a, const std::string& folder, std::string& out)
{
	const std::vector<std::string> files = apks(a.path);
	if (files.empty() || !safe_name(a.pkg == "android" ? "system.android" : a.pkg) && a.pkg != "android")
		return false;
	mkdir((folder).c_str(), 0775);
	std::string target = folder + "/" + a.pkg;
	for (int i = 2; mkdir(target.c_str(), 0775) != 0; i++) {
		if (i > 99)
			return false;
		target = folder + "/" + a.pkg + " (" + std::to_string(i) + ")";
	}
	for (const std::string& f : files)
		if (!copy_file(f, target + "/" + f.substr(f.find_last_of('/') + 1)))
			return false;
	out = target;
	return true;
}

// the folders stay, with their owner and label; what is in them goes
bool Apps_Clear(const App& a)
{
	if (!safe_name(a.pkg))
		return false;
	bool ok = true;
	std::vector<std::string> dirs = data_dirs(a.pkg);
	dirs.pop_back();                                // game files in obb are not user data
	for (const std::string& dir : dirs) {
		struct stat st;
		if (lstat(dir.c_str(), &st) != 0 || !S_ISDIR(st.st_mode))
			continue;
		std::vector<std::string> inside;
		if (DIR* d = opendir(dir.c_str())) {
			while (dirent* e = readdir(d))
				if (strcmp(e->d_name, ".") && strcmp(e->d_name, ".."))
					inside.push_back(dir + "/" + e->d_name);
			closedir(d);
		}
		for (const std::string& p : inside)
			ok = remove_tree(p) && ok;
	}
	return ok;
}

// Android drops a package whose files are gone at the next start
bool Apps_Delete(const App& a)
{
	if (!Apps_Removable(a))
		return false;
	bool ok = remove_tree(a.path);
	// Android 11 and newer keep the folder inside one with a random name
	const std::string parent = a.path.substr(0, a.path.find_last_of('/'));
	if (parent.size() > root.size() + 10 && parent.find("/~~") != std::string::npos)
		rmdir(parent.c_str());
	// an updated system application falls back to the copy in the system
	if (!a.system)
		for (const std::string& dir : data_dirs(a.pkg))
			ok = remove_tree(dir) && ok;
	if (ok) {
		for (size_t i = 0; i < all.size(); i++)
			if (all[i].pkg == a.pkg) {
				all.erase(all.begin() + i);
				break;
			}
		Apps_View(view_sort, view_system);
	}
	return ok;
}
