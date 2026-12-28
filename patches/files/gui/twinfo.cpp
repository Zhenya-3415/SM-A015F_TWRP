// File manager: favourite folders, what is shown, details and checksums of a file
#include <sys/ioctl.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <linux/fs.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>
#include <unistd.h>
#include <openssl/evp.h>
#ifdef __ANDROID__
#include <selinux/selinux.h>
#endif

#include "twinfo.hpp"

namespace {

const size_t FAV_MAX = 50;

bool ends(const std::string& s, const char* end)
{
	size_t n = std::string(end).size();
	if (s.size() < n)
		return false;
	for (size_t i = 0; i < n; i++)
		if (tolower(s[s.size() - n + i]) != end[i])
			return false;
	return true;
}

std::string hex(const unsigned char* data, unsigned len)
{
	static const char digits[] = "0123456789abcdef";
	std::string out;
	for (unsigned i = 0; i < len; i++) {
		out += digits[data[i] >> 4];
		out += digits[data[i] & 15];
	}
	return out;
}

} // namespace

std::vector<std::string> Fav_List(const std::string& list)
{
	std::vector<std::string> out;
	size_t from = 0;
	while (from < list.size()) {
		size_t to = list.find('\n', from);
		if (to == std::string::npos)
			to = list.size();
		if (to > from)
			out.push_back(list.substr(from, to - from));
		from = to + 1;
	}
	return out;
}

bool Fav_Has(const std::string& list, const std::string& path)
{
	for (const std::string& p : Fav_List(list))
		if (p == path)
			return true;
	return false;
}

std::string Fav_Toggle(const std::string& list, const std::string& path)
{
	std::vector<std::string> paths = Fav_List(list);
	bool found = false;
	for (size_t i = 0; i < paths.size(); i++)
		if (paths[i] == path) {
			paths.erase(paths.begin() + i);
			found = true;
			break;
		}
	if (!found && !path.empty() && path.find('\n') == std::string::npos && paths.size() < FAV_MAX)
		paths.push_back(path);
	std::string out;
	for (const std::string& p : paths)
		out += p + "\n";
	return out;
}

bool View_Shows(const std::string& name, bool dir, bool hide_dots, int filter)
{
	if (name == "..")
		return true;
	if (hide_dots && !name.empty() && name[0] == '.')
		return false;
	if (dir || filter == VIEW_ALL)
		return true;
	if (filter == VIEW_ZIP)
		return ends(name, ".zip");
	return ends(name, ".img") || ends(name, ".img.lz4");
}

bool Info_Get(const std::string& path, FileInfo& out)
{
	struct stat st;
	if (lstat(path.c_str(), &st) != 0)
		return false;
	out = FileInfo();
#ifdef __ANDROID__
	char* context = NULL;
	if (lgetfilecon(path.c_str(), &context) >= 0 && context) {
		out.context = context;
		freecon(context);
	}
#endif
	if (S_ISLNK(st.st_mode)) {
		char target[4096];
		ssize_t n = readlink(path.c_str(), target, sizeof(target));
		if (n > 0)
			out.link.assign(target, n);
		struct stat to;
		if (stat(path.c_str(), &to) == 0)
			st = to;
	}
	out.type = S_ISREG(st.st_mode) ? 'f' : S_ISDIR(st.st_mode) ? 'd' : S_ISBLK(st.st_mode) ? 'b' : '?';
	out.size = S_ISREG(st.st_mode) ? st.st_size : 0;
	if (out.type == 'b') {
		int fd = open(path.c_str(), O_RDONLY | O_NONBLOCK);
		if (fd >= 0) {
			unsigned long long bytes = 0;
			if (ioctl(fd, BLKGETSIZE64, &bytes) == 0)
				out.size = bytes;
			close(fd);
		}
	}
	char text[64];
	struct tm tm;
	time_t when = st.st_mtime;
	if (localtime_r(&when, &tm) && strftime(text, sizeof(text), "%Y-%m-%d %H:%M:%S", &tm))
		out.modified = text;
	const char* bits = "rwxrwxrwx";
	std::string rwx;
	for (int i = 0; i < 9; i++)
		rwx += st.st_mode & (0400 >> i) ? bits[i] : '-';
	snprintf(text, sizeof(text), "%04o ", (unsigned)(st.st_mode & 07777));
	out.mode = text + rwx;
	out.owner = std::to_string(st.st_uid) + ":" + std::to_string(st.st_gid);
	return true;
}

bool Info_Hash(const std::string& path, std::string& md5, std::string& sha1,
		std::string& sha256, void (*progress)(float))
{
	FileInfo info;
	if (!Info_Get(path, info) || (info.type != 'f' && info.type != 'b'))
		return false;
	// O_NONBLOCK: a pipe swapped in meanwhile must not hang the recovery
	int fd = open(path.c_str(), O_RDONLY | O_NONBLOCK);
	if (fd < 0)
		return false;
	const EVP_MD* kinds[3] = { EVP_md5(), EVP_sha1(), EVP_sha256() };
	EVP_MD_CTX* ctx[3];
	bool ok = true;
	for (int i = 0; i < 3; i++) {
		ctx[i] = EVP_MD_CTX_new();
		ok = ctx[i] && EVP_DigestInit_ex(ctx[i], kinds[i], NULL) == 1 && ok;
	}
	std::vector<unsigned char> buf(1 << 20);
	unsigned long long done = 0;
	while (ok) {
		ssize_t n = read(fd, buf.data(), buf.size());
		if (n < 0)
			ok = false;
		if (n <= 0)
			break;
		for (int i = 0; i < 3; i++)
			ok = EVP_DigestUpdate(ctx[i], buf.data(), n) == 1 && ok;
		done += n;
		if (progress && info.size)
			progress(done >= info.size ? 1.0f : (float)done / info.size);
	}
	close(fd);
	std::string* out[3] = { &md5, &sha1, &sha256 };
	for (int i = 0; i < 3; i++) {
		unsigned char sum[EVP_MAX_MD_SIZE];
		unsigned len = 0;
		if (ok && EVP_DigestFinal_ex(ctx[i], sum, &len) == 1)
			*out[i] = hex(sum, len);
		else
			ok = false;
		EVP_MD_CTX_free(ctx[i]);
	}
	return ok;
}
