// Switching applications off and on: /data/system/users/0/package-restrictions.xml
// Android 12 and newer write it as binary XML ("ABX"). It is changed only when the
// file can first be rebuilt from what was read byte for byte, so nothing gets lost.
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>
#include <map>
#include <vector>
#ifdef __ANDROID__
#include <selinux/selinux.h>
#endif

#include "twstate.hpp"

namespace {

enum { START_TAG = 2, END_TAG = 3, ATTRIBUTE = 15 };
enum { T_NULL = 1, T_STRING, T_INTERNED, T_HEX, T_BASE64, T_INT, T_INT_HEX, T_LONG, T_LONG_HEX,
       T_FLOAT, T_DOUBLE, T_TRUE, T_FALSE };

struct Token {
	int command, type;
	std::string name;     // of a tag or an attribute
	std::string value;    // the bytes of the value as they are; for T_INTERNED the string
};

bool has_name(int command)
{
	return command == START_TAG || command == END_TAG || command == ATTRIBUTE;
}

bool abx_read(const std::string& in, std::vector<Token>& out)
{
	if (in.size() < 4 || memcmp(in.data(), "ABX\0", 4) != 0)
		return false;
	size_t at = 4;
	std::vector<std::string> pool;
	bool bad = false;
	auto take = [&](size_t n) {
		if (at + n > in.size()) {
			bad = true;
			at = in.size();
			return std::string();
		}
		at += n;
		return in.substr(at - n, n);
	};
	auto number = [&]() {
		std::string b = take(2);
		return b.size() < 2 ? 0 : (unsigned char)b[0] << 8 | (unsigned char)b[1];
	};
	auto interned = [&]() {
		unsigned i = number();
		if (i == 0xffff) {
			std::string s = take(number());
			if (pool.size() < 0xffff)
				pool.push_back(s);
			return s;
		}
		if (i >= pool.size()) {
			bad = true;
			return std::string();
		}
		return pool[i];
	};
	while (at < in.size() && !bad) {
		const int byte = (unsigned char)in[at++];
		Token t;
		t.command = byte & 15;
		t.type = byte >> 4;
		if (has_name(t.command))
			t.name = interned();
		// the name of a tag is its only content, whatever type the token says
		if (t.command != START_TAG && t.command != END_TAG) {
			switch (t.type) {
			case T_NULL: case T_TRUE: case T_FALSE: break;
			case T_STRING: t.value = take(number()); break;
			case T_INTERNED: t.value = interned(); break;
			case T_HEX: case T_BASE64: t.value = take(number()); break;
			case T_INT: case T_INT_HEX: case T_FLOAT: t.value = take(4); break;
			case T_LONG: case T_LONG_HEX: case T_DOUBLE: t.value = take(8); break;
			default: bad = true;
			}
		}
		out.push_back(t);
	}
	return !bad;
}

std::string abx_write(const std::vector<Token>& tokens)
{
	std::string out("ABX\0", 4);
	std::map<std::string, unsigned> pool;
	auto number = [&](unsigned v) {
		out += (char)(v >> 8);
		out += (char)v;
	};
	auto interned = [&](const std::string& s) {
		auto found = pool.find(s);
		if (found != pool.end()) {
			number(found->second);
			return;
		}
		number(0xffff);
		number(s.size());
		out += s;
		if (pool.size() < 0xffff) {
			const unsigned next = pool.size();
			pool[s] = next;
		}
	};
	for (const Token& t : tokens) {
		out += (char)(t.command | t.type << 4);
		if (has_name(t.command))
			interned(t.name);
		if (t.command == START_TAG || t.command == END_TAG)
			continue;
		if (t.type == T_STRING || t.type == T_HEX || t.type == T_BASE64) {
			number(t.value.size());
			out += t.value;
		} else if (t.type == T_INTERNED) {
			interned(t.value);
		} else {
			out += t.value;
		}
	}
	return out;
}

long number_of(const Token& t)
{
	if (t.type == T_INT || t.type == T_INT_HEX) {
		uint32_t v = 0;
		for (char c : t.value)
			v = v << 8 | (unsigned char)c;
		return v;
	}
	return strtol(t.value.c_str(), NULL, 10);
}

// the <pkg> elements right inside the root: where each starts and its attributes end
struct Element { size_t start, end; std::string pkg; bool disabled; };

std::vector<Element> abx_elements(const std::vector<Token>& tokens, size_t& root_end)
{
	std::vector<Element> out;
	int depth = 0;
	root_end = 0;
	for (size_t i = 0; i < tokens.size(); i++) {
		const Token& t = tokens[i];
		if (t.command == START_TAG) {
			if (depth == 1 && t.name == "pkg") {
				Element e = { i, i + 1, "", false };
				while (e.end < tokens.size() && tokens[e.end].command == ATTRIBUTE) {
					const Token& a = tokens[e.end++];
					if (a.name == "name")
						e.pkg = a.value;
					else if (a.name == "enabled")
						e.disabled = number_of(a) >= 2;
				}
				out.push_back(e);
			}
			depth++;
		} else if (t.command == END_TAG) {
			if (--depth == 0)
				root_end = i;
		}
	}
	return out;
}

// ---- the text form

struct TextAttr { size_t from, to; std::string name, value; };
struct TextElement { size_t close; std::vector<TextAttr> attrs; };

// reads every <pkg ...>; "close" is where its "/>" or ">" begins
bool text_elements(const std::string& s, std::vector<TextElement>& out)
{
	for (size_t at = 0; (at = s.find("<pkg ", at)) != std::string::npos;) {
		TextElement e;
		size_t i = at + 4;
		while (true) {
			while (i < s.size() && isspace((unsigned char)s[i]))
				i++;
			if (i >= s.size())
				return false;
			if (s[i] == '>' || s[i] == '/')
				break;
			const size_t from = i, eq = s.find('=', i);
			if (eq == std::string::npos || eq + 1 >= s.size() || (s[eq + 1] != '"' && s[eq + 1] != '\''))
				return false;
			const size_t end = s.find(s[eq + 1], eq + 2);
			if (end == std::string::npos)
				return false;
			e.attrs.push_back({ from, end + 1, s.substr(from, eq - from), s.substr(eq + 2, end - eq - 2) });
			i = end + 1;
		}
		e.close = i;
		out.push_back(e);
		at = i;
	}
	return true;
}

const std::string* attr_of(const TextElement& e, const char* name)
{
	for (const TextAttr& a : e.attrs)
		if (a.name == name)
			return &a.value;
	return NULL;
}

// ---- the file

bool read_file(const std::string& path, std::string& out)
{
	FILE* f = fopen(path.c_str(), "rbe");
	if (!f)
		return false;
	char buf[65536];
	size_t n;
	out.clear();
	while (out.size() < (16 << 20) && (n = fread(buf, 1, sizeof(buf), f)) > 0)
		out.append(buf, n);
	const bool ok = !ferror(f) && out.size() < (16 << 20);
	fclose(f);
	return ok;
}

// the new file gets the owner, the mode and the label of the old one
bool write_like(const std::string& like, const std::string& path, const std::string& data)
{
	struct stat st;
	if (stat(like.c_str(), &st) != 0)
		return false;
	const std::string part = path + ".twrp-part";
	unlink(part.c_str());
	int fd = open(part.c_str(), O_WRONLY | O_CREAT | O_EXCL | O_CLOEXEC, 0600);
	if (fd < 0)
		return false;
	bool ok = write(fd, data.data(), data.size()) == (ssize_t)data.size()
			&& fchown(fd, st.st_uid, st.st_gid) == 0 && fchmod(fd, st.st_mode & 07777) == 0;
#ifdef __ANDROID__
	char* context = NULL;
	if (ok && getfilecon(like.c_str(), &context) >= 0 && context) {
		ok = fsetfilecon(fd, context) == 0;
		freecon(context);
	}
#endif
	ok = ok && fsync(fd) == 0;
	ok = close(fd) == 0 && ok;
	ok = ok && rename(part.c_str(), path.c_str()) == 0;
	if (!ok)
		unlink(part.c_str());
	return ok;
}

// Android reads the "-backup" file instead of the main one when it is there
std::string source(const std::string& dir)
{
	const std::string backup = dir + "/package-restrictions-backup.xml";
	return access(backup.c_str(), F_OK) == 0 ? backup : dir + "/package-restrictions.xml";
}

} // namespace

bool State_Read(const std::string& dir, std::set<std::string>& disabled)
{
	disabled.clear();
	std::string data;
	if (!read_file(source(dir), data))
		return false;
	if (data.compare(0, 4, "ABX\0", 4) == 0) {
		std::vector<Token> tokens;
		if (!abx_read(data, tokens))
			return false;
		size_t root_end;
		for (const Element& e : abx_elements(tokens, root_end))
			if (e.disabled)
				disabled.insert(e.pkg);
		return true;
	}
	std::vector<TextElement> elements;
	if (data.find("<package-restrictions") == std::string::npos || !text_elements(data, elements))
		return false;
	for (const TextElement& e : elements) {
		const std::string* name = attr_of(e, "name");
		const std::string* state = attr_of(e, "enabled");
		if (name && state && atoi(state->c_str()) >= 2)
			disabled.insert(*name);
	}
	return true;
}

bool State_Protected(const std::string& pkg)
{
	for (const char* p : { "android", "com.android.systemui", "com.android.settings", "com.android.phone",
			"com.android.shell", "com.android.packageinstaller", "com.google.android.packageinstaller",
			"com.android.permissioncontroller", "com.google.android.permissioncontroller",
			"com.samsung.android.permissioncontroller", "com.sec.android.app.launcher" })
		if (pkg == p)
			return true;
	return pkg.compare(0, 22, "com.android.providers.") == 0;
}

int State_Set(const std::string& dir, const std::string& pkg, bool enable)
{
	if (pkg.empty() || pkg.find_first_of("\"'<>&") != std::string::npos
			|| (!enable && State_Protected(pkg)))
		return STATE_FAILED;
	const std::string from = source(dir), main_file = dir + "/package-restrictions.xml";
	std::string data, changed;
	if (!read_file(from, data))
		return STATE_FAILED;
	if (data.compare(0, 4, "ABX\0", 4) == 0) {
		std::vector<Token> tokens;
		if (!abx_read(data, tokens) || abx_write(tokens) != data)
			return STATE_UNKNOWN_FORMAT;
		size_t root_end;
		const std::vector<Element> elements = abx_elements(tokens, root_end);
		if (!root_end)
			return STATE_UNKNOWN_FORMAT;
		Token state = { ATTRIBUTE, T_INT, "enabled", std::string("\0\0\0\3", 4) };    // by the user
		const Element* found = NULL;
		for (const Element& e : elements)
			if (e.pkg == pkg)
				found = &e;
		if (found) {
			std::vector<Token> part(tokens.begin(), tokens.begin() + found->start + 1);
			for (size_t i = found->start + 1; i < found->end; i++)
				if (tokens[i].name != "enabled" && tokens[i].name != "enabledCaller")
					part.push_back(tokens[i]);
			if (!enable)
				part.push_back(state);
			part.insert(part.end(), tokens.begin() + found->end, tokens.end());
			tokens.swap(part);
		} else if (!enable) {
			const std::vector<Token> added = {
				{ START_TAG, T_INTERNED, "pkg", "" },
				{ ATTRIBUTE, T_STRING, "name", pkg },
				state,
				{ END_TAG, T_INTERNED, "pkg", "" },
			};
			tokens.insert(tokens.begin() + root_end, added.begin(), added.end());
		}
		changed = abx_write(tokens);
	} else {
		std::vector<TextElement> elements;
		const size_t root_end = data.rfind("</package-restrictions>");
		if (root_end == std::string::npos || !text_elements(data, elements))
			return STATE_UNKNOWN_FORMAT;
		changed = data;
		const TextElement* found = NULL;
		for (const TextElement& e : elements) {
			const std::string* name = attr_of(e, "name");
			if (name && *name == pkg)
				found = &e;
		}
		if (found) {
			// from the end, so the earlier positions stay right
			if (!enable)
				changed.insert(found->close, " enabled=\"3\"");
			for (size_t i = found->attrs.size(); i--;) {
				const TextAttr& a = found->attrs[i];
				if (a.name == "enabled" || a.name == "enabledCaller") {
					size_t begin = a.from;
					while (begin && changed[begin - 1] == ' ')
						begin--;
					changed.erase(begin, a.to - begin);
				}
			}
		} else if (!enable) {
			changed.insert(root_end, "<pkg name=\"" + pkg + "\" enabled=\"3\" />\n");
		}
	}
	// the file as it was stays next to it
	if (!write_like(from, main_file + ".twrp-bak", data) || !write_like(from, main_file, changed))
		return STATE_FAILED;
	const std::string backup = dir + "/package-restrictions-backup.xml";
	if (from == backup && unlink(backup.c_str()) != 0)
		return STATE_FAILED;
	const std::string reserve = main_file + ".reservecopy";
	if (access(reserve.c_str(), F_OK) == 0 && !write_like(main_file, reserve, changed))
		unlink(reserve.c_str());
	return STATE_OK;
}
