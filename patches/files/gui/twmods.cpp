// Magisk and KernelSU modules: a folder per module in /data/adb/modules, empty files
// "disable" and "remove" are the switches
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <ftw.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>
#include <algorithm>

#include "twmods.hpp"

#ifndef TW_ADB_DIR
#define TW_ADB_DIR "/data/adb"
#endif

namespace {

std::vector<Module> mods;

const std::string root = std::string(TW_ADB_DIR) + "/modules";
const std::string updates = std::string(TW_ADB_DIR) + "/modules_update";
const std::string image = std::string(TW_ADB_DIR) + "/ksu/modules.img";

bool exists(const std::string& path)
{
	struct stat st;
	return lstat(path.c_str(), &st) == 0;
}

bool is_dir(const std::string& path)
{
	struct stat st;
	return lstat(path.c_str(), &st) == 0 && S_ISDIR(st.st_mode);
}

std::vector<std::string> folders(const std::string& path)
{
	std::vector<std::string> out;
	DIR* dir = opendir(path.c_str());
	if (dir == NULL)
		return out;
	for (struct dirent* e = readdir(dir); e != NULL; e = readdir(dir)) {
		std::string name = e->d_name;
		if (name != "." && name != ".." && name != "lost+found" && is_dir(path + "/" + name))
			out.push_back(name);
	}
	closedir(dir);
	std::sort(out.begin(), out.end());
	return out;
}

// Older KernelSU keeps the modules inside an image. It is mounted only for one
// operation, so that /data can always be unmounted or formatted afterwards.
struct Image {
	bool mounted;
	Image() : mounted(false)
	{
		if (exists(image) && folders(root).empty()) {
			mkdir(root.c_str(), 0755);
			mounted = system(("mount -t ext4 -o loop " + image + " " + root).c_str()) == 0;
		}
	}
	~Image()
	{
		if (mounted && system(("umount " + root).c_str()) != 0)
			system(("umount -l " + root).c_str());
	}
};

void read_prop(Module& m, const std::string& path)
{
	FILE* f = fopen(path.c_str(), "r");
	if (f == NULL)
		return;
	char line[1024];
	while (fgets(line, sizeof(line), f) != NULL) {
		std::string s = line;
		while (!s.empty() && (s[s.size() - 1] == '\n' || s[s.size() - 1] == '\r'))
			s.erase(s.size() - 1);
		size_t eq = s.find('=');
		if (eq == std::string::npos)
			continue;
		std::string key = s.substr(0, eq), value = s.substr(eq + 1);
		if (key == "name" && !value.empty()) m.name = value;
		else if (key == "version") m.version = value;
		else if (key == "author") m.author = value;
		else if (key == "description") m.description = value;
	}
	fclose(f);
}

bool flag(size_t index, const char* name, bool set)
{
	if (index >= mods.size())
		return false;
	Image img;
	std::string path = root + "/" + mods[index].id;
	if (!is_dir(path))
		return false;
	path += std::string("/") + name;
	if (!set)
		return unlink(path.c_str()) == 0 || errno == ENOENT;
	int fd = open(path.c_str(), O_WRONLY | O_CREAT | O_NOFOLLOW, 0644);
	if (fd < 0)
		return false;
	close(fd);
	sync();
	return true;
}

int remove_entry(const char* path, const struct stat*, int, struct FTW*)
{
	return remove(path);
}

// links are removed, never followed
bool remove_tree(const std::string& path)
{
	if (!exists(path))
		return true;
	return nftw(path.c_str(), remove_entry, 16, FTW_DEPTH | FTW_PHYS | FTW_MOUNT) == 0;
}

} // namespace

const std::vector<Module>& Mods_List() { return mods; }

int Mods_Load()
{
	mods.clear();
	DIR* adb = opendir(TW_ADB_DIR);
	if (adb == NULL)
		return errno == ENOENT && exists("/data/data") ? 0 : -1;
	closedir(adb);
	Image img;
	for (const std::string& id : folders(root)) {
		std::string path = root + "/" + id;
		Module m;
		m.id = m.name = id;
		read_prop(m, path + "/module.prop");
		m.enabled = !exists(path + "/disable");
		m.removing = exists(path + "/remove");
		m.update = exists(updates + "/" + id);
		mods.push_back(m);
	}
	return mods.size();
}

bool Mods_Set_Enabled(size_t index, bool enabled)
{
	if (!flag(index, "disable", !enabled))
		return false;
	mods[index].enabled = enabled;
	return true;
}

bool Mods_Set_Remove(size_t index, bool value)
{
	if (!flag(index, "remove", value))
		return false;
	mods[index].removing = value;
	return true;
}

bool Mods_Delete(size_t index)
{
	if (index >= mods.size())
		return false;
	const std::string id = mods[index].id;
	bool ok;
	{
		Image img;
		// a waiting update would bring the module back
		ok = remove_tree(updates + "/" + id) && remove_tree(root + "/" + id);
	}
	sync();
	if (ok)
		mods.erase(mods.begin() + index);
	return ok;
}
