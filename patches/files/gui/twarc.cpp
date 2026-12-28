// Packing and unpacking with the tools of the recovery: zip, unzip, tar
#include <sys/stat.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <stdlib.h>
#include <stdio.h>
#include <unistd.h>
#include <lz4frame.h>
#include <zlib.h>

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

bool write_all(int fd, const char* data, size_t len)
{
	while (len) {
		ssize_t n = write(fd, data, len);
		if (n < 0 && errno == EINTR)
			continue;
		if (n <= 0)
			return false;
		data += n;
		len -= n;
	}
	return true;
}

bool from_gzip(const std::string& path, int to)
{
	gzFile in = gzopen(path.c_str(), "rb");
	if (!in)
		return false;
	std::vector<char> buf(1 << 18);
	bool ok = true;
	int n;
	while ((n = gzread(in, buf.data(), buf.size())) > 0)
		if (!write_all(to, buf.data(), n)) {
			ok = false;
			break;
		}
	// gzread copies what is not gzip as it is
	if (n < 0 || gzdirect(in))
		ok = false;
	return gzclose(in) == Z_OK && ok;
}

// the frame format of the lz4 tool and of Samsung firmware (.img.lz4)
bool from_lz4(const std::string& path, int to)
{
	FILE* in = fopen(path.c_str(), "rb");
	if (!in)
		return false;
	LZ4F_dctx* ctx = NULL;
	bool ok = !LZ4F_isError(LZ4F_createDecompressionContext(&ctx, LZ4F_VERSION));
	std::vector<char> src(1 << 18), dst(1 << 20);
	size_t left = 1, got;    // 0 once a frame is complete
	while (ok && (got = fread(src.data(), 1, src.size(), in)) > 0) {
		size_t used = 0;
		bool full = false;
		while (ok && (used < got || full)) {
			size_t out = dst.size(), take = got - used;
			left = LZ4F_decompress(ctx, dst.data(), &out, src.data() + used, &take, NULL);
			if (LZ4F_isError(left) || (!take && !out && used < got))
				ok = false;
			else
				ok = write_all(to, dst.data(), out);
			used += take;
			full = out == dst.size();
		}
	}
	if (ferror(in) || left != 0)
		ok = false;
	fclose(in);
	LZ4F_freeDecompressionContext(ctx);
	return ok;
}

// stdout of a tool into a descriptor
int run_to(const std::string& tool, const std::string& path, int to)
{
	pid_t pid = fork();
	if (pid < 0)
		return -1;
	if (pid == 0) {
		if (dup2(to, 1) != 1)
			_exit(126);
		execlp(tool.c_str(), tool.c_str(), path.c_str(), (char*)NULL);
		_exit(127);
	}
	int status = 0;
	if (waitpid(pid, &status, 0) != pid || !WIFEXITED(status))
		return -1;
	return WEXITSTATUS(status);
}

// .tar.lz4: tar reads from a pipe, no unpacked copy takes up space
int untar_lz4(const std::string& dir, const std::string& path)
{
	int ends_[2];
	if (pipe(ends_) != 0)
		return -1;
	void (*before)(int) = signal(SIGPIPE, SIG_IGN);
	pid_t pid = fork();
	if (pid == 0) {
		close(ends_[1]);
		if (dup2(ends_[0], 0) != 0 || chdir(dir.c_str()) != 0)
			_exit(126);
		execlp("tar", "tar", "-xf", "-", (char*)NULL);
		_exit(127);
	}
	close(ends_[0]);
	const bool whole = pid > 0 && from_lz4(path, ends_[1]);
	close(ends_[1]);
	int status = 0;
	int code = -1;
	if (pid > 0 && waitpid(pid, &status, 0) == pid && WIFEXITED(status))
		code = WEXITSTATUS(status);
	signal(SIGPIPE, before);
	return code == 0 && !whole ? -1 : code;
}

int unpack_one(const std::string& path, const std::string& ext, std::string& out)
{
	const std::string name = name_of(path);
	std::string stem = name.substr(0, name.size() - ext.size()), suffix;
	size_t dot = stem.find_last_of('.');
	if (dot != std::string::npos && dot > 0) {
		suffix = stem.substr(dot);
		stem.erase(dot);
	}
	const std::string target = free_name(parent_of(path), stem, suffix);
	const std::string part = target + ".part";
	if (target.empty())
		return ARC_FAILED;
	int fd = open(part.c_str(), O_WRONLY | O_CREAT | O_EXCL, 0644);
	if (fd < 0)
		return ARC_FAILED;
	int code;
	if (ext == ".gz")
		code = from_gzip(path, fd) ? 0 : 1;
	else if (ext == ".lz4")
		code = from_lz4(path, fd) ? 0 : 1;
	else
		code = run_to(ext == ".xz" ? "xzcat" : "bzcat", path, fd);
	if (close(fd) != 0 && code == 0)
		code = 1;
	if (code != 0 || rename(part.c_str(), target.c_str()) != 0) {
		unlink(part.c_str());
		return code == 127 ? ARC_NO_TOOL : ARC_FAILED;
	}
	out = name_of(target);
	return ARC_OK;
}

} // namespace

int Arc_Pack(const std::vector<std::string>& paths, int format, std::string& out)
{
	const bool zip = format == ARC_ZIP;
	if (paths.empty() || paths[0].size() < 2)
		return ARC_NOTHING;
	const std::string dir = parent_of(paths[0]);
	const std::string stem = paths.size() == 1 ? name_of(paths[0])
			: dir.empty() ? "files" : name_of(dir);
	const std::string ext = zip ? ".zip" : format == ARC_TGZ ? ".tar.gz" : ".tar";
	const std::string target = free_name(dir, stem, ext);
	if (target.empty())
		return ARC_FAILED;
	// written under another name, so a broken archive is never taken for a whole one
	const std::string part = target + ".part";
	if (exists(part))
		return ARC_FAILED;
	std::vector<std::string> args = zip
		? std::vector<std::string>{"zip", "-r", "-y", "-q", "-b", dir.empty() ? "/" : dir, part, "--"}
		: std::vector<std::string>{"tar", format == ARC_TGZ ? "-czf" : "-cf", part, "--"};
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
	std::string ext;
	// Odin firmware (.tar.md5) is a tar with a line of text after it
	for (const char* e : { ".tar.gz", ".tar.xz", ".tar.bz2", ".tar.lz4", ".tar.md5", ".tgz", ".tar", ".zip", ".apk", ".jar" })
		if (ends(name, e)) {
			ext = e;
			break;
		}
	if (ext.empty()) {
		for (const char* e : { ".gz", ".xz", ".bz2", ".lz4" })
			if (ends(name, e))
				return unpack_one(path, e, out);
		return ARC_NOT_ARCHIVE;
	}
	const std::string dir = parent_of(path);
	const std::string target = free_name(dir, name.substr(0, name.size() - ext.size()), "");
	if (target.empty() || mkdir(target.c_str(), 0755) != 0)
		return ARC_FAILED;
	const bool zip = ext == ".zip" || ext == ".apk" || ext == ".jar";
	const int code = zip ? run(target, {"unzip", "-n", "-q", path})
			: ext == ".tar.lz4" ? untar_lz4(target, path)
			: run(target, {"tar", "-xf", path});
	if (code != 0) {
		rmdir(target.c_str());    // only when nothing came out
		return code == 127 ? ARC_NO_TOOL : ARC_FAILED;
	}
	out = name_of(target);
	return ARC_OK;
}
