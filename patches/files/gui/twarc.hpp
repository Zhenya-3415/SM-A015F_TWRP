// Packing and unpacking of files and folders; nothing that exists is ever overwritten
#ifndef TW_TWARC_HPP
#define TW_TWARC_HPP
#include <string>
#include <vector>

enum { ARC_OK, ARC_FAILED, ARC_NO_TOOL, ARC_NOT_ARCHIVE, ARC_NOTHING };
enum { ARC_ZIP, ARC_TGZ, ARC_TAR };

// the paths lie in one folder; the archive is made there, "out" is its name
int Arc_Pack(const std::vector<std::string>& paths, int format, std::string& out);
// an archive goes into a new folder next to it, a single compressed file (.gz .xz
// .bz2 .lz4) becomes a new file; "out" is the name of what appeared
int Arc_Unpack(const std::string& path, std::string& out);
#endif
