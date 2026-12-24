// File manager: search tree and text editor, shown as native TWRP scroll lists
#include <ctype.h>
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/xattr.h>
#include <unistd.h>
#include <algorithm>
#include <string>
#include <vector>

#include "../twcommon.h"
#include "../data.hpp"
#include "rapidxml.hpp"
#include "objects.hpp"
#include "pages.hpp"
#include "fmlist.hpp"

int gui_changePage(std::string newPage);

namespace {

struct Node { int depth; std::string name, path; bool dir, open; };
struct Row { size_t line; std::string text; };

std::vector<Node> tree;
std::vector<std::string> lines;
std::vector<Row> rows;
std::string file_path, load_error;
size_t selected_line = 0;
bool dirty = false, crlf = false, final_newline = true, ready = false;
int generation = 0;   // new content: lists scroll back to the top
int revision = 0;     // changed content: lists redraw

const size_t MAX_SIZE = 256 * 1024;
const size_t MAX_LINES = 4000;
const size_t ROW_CHARS = 40;

std::vector<size_t> visible_nodes()
{
	std::vector<size_t> out;
	int hidden_below = -1;
	for (size_t i = 0; i < tree.size(); i++) {
		if (hidden_below >= 0 && tree[i].depth > hidden_below)
			continue;
		hidden_below = tree[i].dir && !tree[i].open ? tree[i].depth : -1;
		out.push_back(i);
	}
	return out;
}

// long lines are wrapped, counting UTF-8 characters rather than bytes
void build_rows()
{
	rows.clear();
	for (size_t i = 0; i < lines.size(); i++) {
		std::string text = lines[i];
		for (size_t tab = text.find('\t'); tab != std::string::npos; tab = text.find('\t'))
			text.replace(tab, 1, "    ");
		bool first = true;
		size_t pos = 0;
		do {
			size_t end = pos, chars = 0;
			while (end < text.size() && chars < ROW_CHARS) {
				end++;
				while (end < text.size() && (text[end] & 0xC0) == 0x80)
					end++;
				chars++;
			}
			std::string prefix = first ? std::to_string(i + 1) + "  " : "      ";
			rows.push_back({i, prefix + text.substr(pos, end - pos)});
			pos = end;
			first = false;
		} while (pos < text.size());
	}
	revision++;
}

std::string pretty_json(const std::string& in)
{
	std::string out;
	int depth = 0;
	bool quoted = false;
	for (size_t i = 0; i < in.size(); i++) {
		char c = in[i];
		if (quoted) {
			out += c;
			if (c == '\\' && i + 1 < in.size())
				out += in[++i];
			else if (c == '"')
				quoted = false;
			continue;
		}
		if (isspace((unsigned char)c))
			continue;
		if (c == '"')
			quoted = true;
		if (c == '}' || c == ']')
			out += "\n" + std::string(2 * (depth > 0 ? --depth : 0), ' ');
		out += c;
		if (c == '{' || c == '[')
			out += "\n" + std::string(2 * ++depth, ' ');
		else if (c == ',')
			out += "\n" + std::string(2 * depth, ' ');
		else if (c == ':')
			out += ' ';
	}
	return out;
}

void changed()
{
	dirty = true;
	build_rows();
}

} // namespace

void FmTree_Clear()
{
	tree.clear();
	generation++;
}

void FmTree_Add(int depth, const std::string& name, const std::string& path, bool dir)
{
	tree.push_back({depth, name, path, dir, true});
}

bool FmText_Load(const std::string& path)
{
	lines.clear();
	rows.clear();
	file_path = path;
	load_error.clear();
	dirty = crlf = ready = false;
	final_newline = true;
	selected_line = 0;
	generation++;

	struct stat st;
	if (stat(path.c_str(), &st) != 0 || !S_ISREG(st.st_mode)) {
		load_error = "Это не файл";
		return false;
	}
	std::string data;
	FILE* f = fopen(path.c_str(), "rb");
	if (f == NULL) {
		load_error = std::string("Не открывается: ") + strerror(errno);
		return false;
	}
	char buf[4096];
	size_t n;
	while ((n = fread(buf, 1, sizeof(buf), f)) > 0 && data.size() <= MAX_SIZE)
		data.append(buf, n);
	bool failed = ferror(f) != 0;
	fclose(f);
	if (failed)
		load_error = "Ошибка чтения";
	else if (data.size() > MAX_SIZE)
		load_error = "Файл больше 256 КБ";
	else if (data.find('\0') != std::string::npos)
		load_error = "Это не текстовый файл";
	if (!load_error.empty())
		return false;

	// one long line of JSON is unreadable: show (and save) it formatted
	size_t first = data.find_first_not_of(" \t\r\n");
	if (first != std::string::npos && (data[first] == '{' || data[first] == '[')
			&& std::count(data.begin(), data.end(), '\n') <= 1)
		data = pretty_json(data) + "\n";

	final_newline = data.empty() || data[data.size() - 1] == '\n';
	size_t newlines = std::count(data.begin(), data.end(), '\n'), pairs = 0;
	for (size_t p = data.find("\r\n"); p != std::string::npos; p = data.find("\r\n", p + 2))
		pairs++;
	crlf = newlines > 0 && pairs == newlines;
	for (size_t start = 0; start < data.size();) {
		size_t end = data.find('\n', start);
		if (end == std::string::npos)
			end = data.size();
		std::string line = data.substr(start, end - start);
		if (crlf && !line.empty() && line[line.size() - 1] == '\r')
			line.erase(line.size() - 1);
		lines.push_back(line);
		start = end + 1;
	}
	if (lines.size() > MAX_LINES) {
		lines.clear();
		load_error = "В файле больше 4000 строк";
		return false;
	}
	ready = true;
	build_rows();
	return true;
}

const std::string& FmText_Error() { return load_error; }
bool FmText_Dirty() { return dirty; }
bool FmText_Ready() { return ready; }

void FmText_Select(size_t line)
{
	if (line >= lines.size())
		return;
	selected_line = line;
	DataManager::SetValue("tw_fm_line", lines[line]);
	DataManager::SetValue("tw_fm_line_no", std::to_string(line + 1));
}

void FmText_Apply(const std::string& text)
{
	if (selected_line < lines.size() && lines[selected_line] != text) {
		lines[selected_line] = text;
		changed();
	}
}

void FmText_Insert(const std::string& text)
{
	if (!ready)
		return;
	size_t at = lines.empty() ? 0 : std::min(selected_line + 1, lines.size());
	lines.insert(lines.begin() + at, text);
	selected_line = at;
	changed();
}

void FmText_Delete()
{
	if (selected_line < lines.size()) {
		lines.erase(lines.begin() + selected_line);
		changed();
	}
}

void FmText_Append()
{
	if (!ready)
		return;
	lines.push_back("");
	changed();
	FmText_Select(lines.size() - 1);
}

// Written to a temporary file first, so a failure never leaves a half-written original
bool FmText_Save()
{
	load_error.clear();
	if (!ready)
		return false;
	std::string data;
	for (size_t i = 0; i < lines.size(); i++) {
		data += lines[i];
		if (i + 1 < lines.size() || final_newline)
			data += crlf ? "\r\n" : "\n";
	}
	char* real = realpath(file_path.c_str(), NULL);
	std::string target = real ? real : file_path;
	free(real);
	struct stat st;
	if (stat(target.c_str(), &st) != 0) {
		load_error = std::string("Не сохранено: ") + strerror(errno);
		return false;
	}
	std::string tmp = target + ".twrp_tmp";
	int fd = open(tmp.c_str(), O_WRONLY | O_CREAT | O_TRUNC, 0600);
	bool ok = fd >= 0;
	for (size_t done = 0; ok && done < data.size();) {
		ssize_t n = write(fd, data.data() + done, data.size() - done);
		ok = n > 0;
		if (ok)
			done += n;
	}
	if (ok) {
		// FAT has no owners or modes, so these two may fail there
		if (fchown(fd, st.st_uid, st.st_gid) != 0 || fchmod(fd, st.st_mode & 07777) != 0)
			LOGINFO("fmlist: owner or mode not kept for %s\n", target.c_str());
		char context[256];
		ssize_t len = getxattr(target.c_str(), "security.selinux", context, sizeof(context));
		if (len > 0)
			fsetxattr(fd, "security.selinux", context, len, 0);
		ok = fsync(fd) == 0;
	}
	if (fd >= 0 && close(fd) != 0)
		ok = false;
	if (ok)
		ok = rename(tmp.c_str(), target.c_str()) == 0;
	if (!ok) {
		load_error = std::string("Не сохранено: ") + strerror(errno);
		unlink(tmp.c_str());
		return false;
	}
	dirty = false;
	return true;
}

// ---------------------------------------------------------------- widget

GUIFmList::GUIFmList(xml_node<>* node) : GUIScrollList(node)
{
	mFolderIcon = mFileIcon = NULL;
	mGeneration = mRevision = -1;
	xml_node<>* child = FindNode(node, "icon");
	if (child) {
		mFolderIcon = LoadAttrImage(child, "folder");
		mFileIcon = LoadAttrImage(child, "file");
	}
	child = FindNode(node, "data");
	mTree = child && child->first_attribute("mode")
		&& std::string(child->first_attribute("mode")->value()) == "tree";
	int w = 0, h = 0;
	if (mTree && mFolderIcon && mFolderIcon->GetResource()) {
		w = mFolderIcon->GetWidth();
		h = mFolderIcon->GetHeight();
	}
	SetMaxIconSize(w, h);
}

int GUIFmList::Update(void)
{
	if (!isConditionTrue())
		return 0;
	if (mGeneration != generation) {
		mGeneration = generation;
		SetVisibleListLocation(0);
		mUpdate = 1;
	}
	if (mRevision != revision) {
		mRevision = revision;
		if (firstDisplayedItem >= (int)GetItemCount())
			SetVisibleListLocation(GetItemCount() ? GetItemCount() - 1 : 0);
		mUpdate = 1;
	}
	GUIScrollList::Update();
	if (mUpdate) {
		mUpdate = 0;
		if (Render() == 0)
			return 2;
	}
	return 0;
}

size_t GUIFmList::GetItemCount()
{
	return mTree ? visible_nodes().size() : rows.size();
}

void GUIFmList::RenderItem(size_t index, int yPos, bool selected)
{
	if (!mTree) {
		if (index < rows.size())
			RenderStdItem(yPos, selected, NULL, rows[index].text.c_str());
		return;
	}
	std::vector<size_t> vis = visible_nodes();
	if (index >= vis.size())
		return;
	const Node& n = tree[vis[index]];
	std::string text(std::min(n.depth, 8) * 4, ' ');
	if (n.dir)
		text += n.open ? "- " : "+ ";
	text += n.name;
	RenderStdItem(yPos, selected, n.dir ? mFolderIcon : mFileIcon, text.c_str());
}

void GUIFmList::NotifySelect(size_t index)
{
	if (!mTree) {
		if (index < rows.size()) {
			FmText_Select(rows[index].line);
			gui_changePage("fm_line");
		}
		return;
	}
	std::vector<size_t> vis = visible_nodes();
	if (index >= vis.size())
		return;
	Node& n = tree[vis[index]];
	if (n.dir) {
		n.open = !n.open;
		revision++;
		mUpdate = 1;
	} else {
		DataManager::SetValue("tw_fm_open", n.path);
		DataManager::SetValue("tw_fm_return", "fm_results");
		FmText_Load(n.path);
		DataManager::SetValue("tw_fm_msg", FmText_Error());
		gui_changePage("fm_editor");
	}
}
