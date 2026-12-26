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
#include <sys/types.h>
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

// mark and link are what "tree -F" writes after a name: / = | * and -> target
struct Node { int depth; std::string name, path; bool dir, open; unsigned long long size; std::string mark, link; };

std::vector<Node> tree;
std::vector<std::string> lines;
std::string file_path, load_error;
bool dirty = false, crlf = false, final_newline = true, ready = false, was_empty = false;
int text_generation = 0;
int generation = 0;   // new content: lists scroll back to the top
int revision = 0;     // changed content: lists redraw

const size_t MAX_SIZE = 256 * 1024;
const size_t MAX_LINES = 4000;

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

} // namespace

static std::string size_text(unsigned long long bytes)
{
	const char* units[] = { "Б", "КБ", "МБ", "ГБ" };
	double v = bytes;
	int u = 0;
	while (v >= 1024 && u < 3) {
		v /= 1024;
		u++;
	}
	char buf[32];
	snprintf(buf, sizeof(buf), u && v < 10 ? "%.1f %s" : "%.0f %s", v, units[u]);
	return buf;
}

void FmTree_Clear()
{
	tree.clear();
	generation++;
}

void FmTree_Add(int depth, const std::string& name, const std::string& path, bool dir,
		unsigned long long size)
{
	Node n = {depth, name, path, dir, true, size, dir ? "/" : "", ""};
	struct stat st;
	if (lstat(path.c_str(), &st) == 0) {
		if (S_ISLNK(st.st_mode)) {
			char target[256];
			ssize_t len = readlink(path.c_str(), target, sizeof(target));
			if (len > 0)
				n.link = " -> " + std::string(target, len);
			n.mark = "";
		} else if (S_ISSOCK(st.st_mode)) {
			n.mark = "=";
		} else if (S_ISFIFO(st.st_mode)) {
			n.mark = "|";
		} else if (S_ISREG(st.st_mode) && (st.st_mode & 0111)) {
			n.mark = "*";
		}
	}
	tree.push_back(n);
}

void FmTree_Count(int& dirs, int& files)
{
	dirs = files = 0;
	for (const Node& n : tree)
		(n.dir ? dirs : files)++;
}

// is there another entry on this level below row i, before its branch ends
static bool branch_goes_on(const std::vector<size_t>& vis, size_t i, int level)
{
	for (size_t j = i + 1; j < vis.size(); j++) {
		if (tree[vis[j]].depth < level)
			return false;
		if (tree[vis[j]].depth == level)
			return true;
	}
	return false;
}

static std::string row_text(const Node& n)
{
	std::string text;
	if (!n.dir)
		text = "[" + size_text(n.size) + "]  ";
	text += n.name + n.mark + n.link;
	if (n.dir && !n.open)
		text += "  [+]";
	return text;
}

// sorts the children of one folder; each child moves together with its own subtree
static std::vector<Node> sorted(const std::vector<Node>& in)
{
	std::vector<std::vector<Node>> groups;
	for (const Node& n : in) {
		if (groups.empty() || n.depth <= in.front().depth)
			groups.push_back({});
		groups.back().push_back(n);
	}
	std::stable_sort(groups.begin(), groups.end(), [](const std::vector<Node>& a, const std::vector<Node>& b) {
		const Node &x = a.front(), &y = b.front();
		if (x.dir != y.dir)
			return x.dir;
		if (!x.dir && x.size != y.size)
			return x.size > y.size;
		return x.name < y.name;
	});
	std::vector<Node> out;
	for (const std::vector<Node>& g : groups) {
		out.push_back(g.front());
		std::vector<Node> rest = sorted(std::vector<Node>(g.begin() + 1, g.end()));
		out.insert(out.end(), rest.begin(), rest.end());
	}
	return out;
}

void FmTree_Sort()
{
	tree = sorted(tree);
	generation++;
}

bool FmText_Load(const std::string& path)
{
	lines.clear();
	file_path = path;
	load_error.clear();
	dirty = crlf = ready = false;
	final_newline = true;
	text_generation++;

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

	was_empty = data.empty();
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
	return true;
}

const std::string& FmText_Error() { return load_error; }
bool FmText_Dirty() { return dirty; }
bool FmText_Ready() { return ready; }

std::vector<std::string>& FmText_Lines() { return lines; }
void FmText_Changed() { dirty = true; }
int FmText_Generation() { return text_generation; }

// Written to a temporary file first, so a failure never leaves a half-written original
bool FmText_Save()
{
	load_error.clear();
	if (!ready)
		return false;
	std::string data;
	// an empty file left empty stays empty
	bool keep_empty = was_empty && lines.size() == 1 && lines[0].empty();
	for (size_t i = 0; i < lines.size() && !keep_empty; i++) {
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
	mDirColor = mLineColor = mFontColor;
	child = FindNode(node, "tree");
	if (child) {
		mDirColor = LoadAttrColor(child, "dir", mFontColor);
		mLineColor = LoadAttrColor(child, "line", mFontColor);
	}
	// the branch lines run from row to row without a break
	mSeparatorH = 0;
	// no pictures are drawn, their size only keeps the rows high enough to touch
	int h = 0;
	if (mFolderIcon && mFolderIcon->GetResource())
		h = mFolderIcon->GetHeight();
	SetMaxIconSize(0, h);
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
	return visible_nodes().size();
}

// drawn like "tree": the branches are lines, so they fit any font and row height
void GUIFmList::RenderItem(size_t index, int yPos, bool selected)
{
	std::vector<size_t> vis = visible_nodes();
	if (index >= vis.size())
		return;
	const Node& n = tree[vis[index]];
	const int step = 40, thick = 3, middle = yPos + actualItemHeight / 2;
	const int depth = std::min(n.depth, 8);

	if (selected && hasHighlightColor) {
		gr_color(mHighlightColor.red, mHighlightColor.green, mHighlightColor.blue, mHighlightColor.alpha);
		gr_fill(mRenderX, yPos, mRenderW, actualItemHeight);
	}
	gr_color(mLineColor.red, mLineColor.green, mLineColor.blue, mLineColor.alpha);
	for (int level = 0; level <= depth; level++) {
		int x = mRenderX + 8 + level * step;
		bool more = branch_goes_on(vis, index, level);
		if (level < depth) {
			if (more)
				gr_fill(x, yPos, thick, actualItemHeight);        // |
		} else {
			gr_fill(x, yPos, thick, more ? actualItemHeight : middle - yPos + thick);
			gr_fill(x, middle, step - 12, thick);                     // |-- or `--
		}
	}
	const COLOR& color = n.dir ? mDirColor : mFontColor;
	gr_color(color.red, color.green, color.blue, color.alpha);
	if (mFont && mFont->GetResource()) {
		int x = mRenderX + 8 + (depth + 1) * step;
		gr_textEx_scaleW(x, middle, row_text(n).c_str(), mFont->GetResource(),
				mRenderX + mRenderW - x, TEXT_ONLY_RIGHT, 0);
	}
}

void GUIFmList::NotifySelect(size_t index)
{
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
