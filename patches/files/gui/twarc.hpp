// Packing and unpacking of files and folders; nothing that exists is ever overwritten
#ifndef TW_TWARC_HPP
#define TW_TWARC_HPP
#include <string>
#include <vector>

enum { ARC_OK, ARC_FAILED, ARC_NO_TOOL, ARC_NOT_ARCHIVE, ARC_NOTHING };

// the paths lie in one folder; the archive is made there, "out" is its name
int Arc_Pack(const std::vector<std::string>& paths, bool zip, std::string& out);
// into a new folder next to the archive, "out" is its name
int Arc_Unpack(const std::string& path, std::string& out);
#endif
