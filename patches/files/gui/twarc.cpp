// Packing and unpacking with the tools of the recovery: zip, unzip, tar
#include <sys/stat.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <fcntl.h>
#include <stdlib.h>
#include <stdio.h>
#include <unistd.h>

#include "twarc.hpp"

namespace {

bool exists(const std::string& path)
{
	struct stat st;
	return lstat(path.c_str(), &st) == 0;
}

// "name.zip", then "name (2).zip" and so on
std::string free_name(const std::string& dir, const std::string& stem, const std::string& ext)
{
	for (int i = 1; i < 1000; i++) {
		std::string path = dir + "/" + stem + (i > 1 ? " (" + std::to_string(i) + ")" : "") + ext;
		if (!exists(path))
			return path;
	}
	return "";
}

// no shell in between: names with spaces or quotes are passed as they are
int run(const std::string& dir, const std::vector<std::string>& args)
{
	std::vector<char*> argv;
	for (const std::string& a : args)
		argv.push_back(const_cast<char*>(a.c_str()));
	argv.push_back(NULL);
	pid_t pid = fork();
	if (pid < 0)
		return -1;
	if (pid == 0) {
		if (chdir(dir.c_str()) != 0)
			_exit(126);
		execvp(argv[0], argv.data());
		_exit(127);
	}
	int status = 0;
	if (waitpid(pid, &status, 0) != pid || !WIFEXITED(status))
		return -1;
	return WEXITSTATUS(status);
}

std::string parent_of(const std::string& path)
{
	size_t slash = path.find_last_of('/');
	return slash == 0 || slash == std::string::npos ? "" : path.substr(0, slash);
}

std::string name_of(const std::string& path)
{
	return path.substr(path.find_last_of('/') + 1);
}

bool ends(const std::string& s, const std::string& end)
{
	if (s.size() <= end.size())
		return false;
	for (size_t i = 0; i < end.size(); i++)
		if (tolower(s[s.size() - end.size() + i]) != end[i])
			return false;
	return true;
}

} // namespace

int Arc_Pack(const std::vector<std::string>& paths, bool zip, std::string& out)
{
	if (paths.empty() || paths[0].size() < 2)
		return ARC_NOTHING;
	const std::string dir = parent_of(paths[0]);
	const std::string stem = paths.size() == 1 ? name_of(paths[0])
			: dir.empty() ? "files" : name_of(dir);
	const std::string ext = zip ? ".zip" : ".tar.gz";
	const std::string target = free_name(dir, stem, ext);
	if (target.empty())
		return ARC_FAILED;
	// written under another name, so a broken archive is never taken for a whole one
	const std::string part = target + ".part";
	if (exists(part))
		return ARC_FAILED;
	std::vector<std::string> args = zip
		? std::vector<std::string>{"zip", "-r", "-y", "-q", "-b", dir.empty() ? "/" : dir, part, "--"}
		: std::vector<std::string>{"tar", "-czf", part, "--"};
	for (const std::string& p : paths) {
		std::string n = name_of(p);
		// a name that starts with a dash must not be read as an option
		args.push_back(n[0] == '-' ? "./" + n : n);
	}
	const int code = run(dir.empty() ? "/" : dir, args);
	// zip adds ".zip" to a name it does not know
	const std::string made = zip && !exists(part) ? part + ".zip" : part;
	if (code != 0) {
		unlink(made.c_str());
		return code == 127 ? ARC_NO_TOOL : ARC_FAILED;
	}
	if (rename(made.c_str(), target.c_str()) != 0)
		return ARC_FAILED;
	out = name_of(target);
	return ARC_OK;
}

int Arc_Unpack(const std::string& path, std::string& out)
{
	std::string name = name_of(path);
	bool zip = ends(name, ".zip");
	size_t cut = 0;
	for (const char* e : { ".zip", ".tar.gz", ".tgz", ".tar.xz", ".tar.bz2", ".tar" })
		if (ends(name, e)) {
			cut = std::string(e).size();
			break;
		}
	if (!cut)
		return ARC_NOT_ARCHIVE;
	const std::string dir = parent_of(path);
	const std::string target = free_name(dir, name.substr(0, name.size() - cut), "");
	if (target.empty() || mkdir(target.c_str(), 0755) != 0)
		return ARC_FAILED;
	const int code = zip ? run(target, {"unzip", "-n", "-q", path})
			: run(target, {"tar", "-xf", path});
	if (code != 0) {
		rmdir(target.c_str());    // only when nothing came out
		return code == 127 ? ARC_NO_TOOL : ARC_FAILED;
	}
	out = name_of(target);
	return ARC_OK;
}
