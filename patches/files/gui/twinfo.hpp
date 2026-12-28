// File manager: favourite folders, what is shown, details and checksums of a file
#ifndef TW_TWINFO_HPP
#define TW_TWINFO_HPP
#include <string>
#include <vector>

// favourites are kept in one setting, a path per line
std::vector<std::string> Fav_List(const std::string& list);
bool Fav_Has(const std::string& list, const std::string& path);
std::string Fav_Toggle(const std::string& list, const std::string& path);

enum { VIEW_ALL, VIEW_ZIP, VIEW_IMG };
// folders are never filtered by type, ".." is always there
bool View_Shows(const std::string& name, bool dir, bool hide_dots, int filter);

struct FileInfo {
	char type;                   // 'f' file, 'd' folder, 'b' block device, '?' other
	unsigned long long size;     // of a file or a block device
	std::string modified, mode, owner, context, link;
};
bool Info_Get(const std::string& path, FileInfo& out);
// one pass over the file; only for files and block devices
bool Info_Hash(const std::string& path, std::string& md5, std::string& sha1,
		std::string& sha256, void (*progress)(float));
#endif
