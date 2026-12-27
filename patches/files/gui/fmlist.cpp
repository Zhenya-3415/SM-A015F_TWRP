// File manager: search tree and file marking, shown as native TWRP scroll lists
#include <ctype.h>
#include <dirent.h>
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
#include "twmods.hpp"

int gui_changePage(std::string newPage);

namespace {

// mark and link are what "tree -F" writes after a name: / = | * and -> target
struct Node { int depth; std::string name, path; bool dir, open; unsigned long long size; std::string mark, link; };

std::vector<Node> tree;
std::vector<FmEntry> entries;
std::vector<std::string> kept;
std::string folder = "/";
int generation = 0;   // new content: lists scroll back to the top
int revision = 0;     // changed content: lists redraw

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

void FmSel_Open(const std::string& dir)
{
	folder = dir.empty() ? "/" : dir;
	entries.clear();
	DIR* d = opendir(folder.c_str());
	if (d) {
		while (dirent* e = readdir(d)) {
			std::string n = e->d_name;
			if (n == "." || n == "..")
				continue;
			std::string full = (folder == "/" ? "" : folder) + "/" + n;
			struct stat st;
			bool known = lstat(full.c_str(), &st) == 0;
			bool is_dir = known && S_ISDIR(st.st_mode);
			entries.push_back({n, full, is_dir, false, known && !is_dir ? (unsigned long long)st.st_size : 0});
		}
		closedir(d);
	}
	std::sort(entries.begin(), entries.end(), [](const FmEntry& a, const FmEntry& b) {
		return a.dir != b.dir ? a.dir : a.name < b.name;
	});
	DataManager::SetValue("tw_fm_sel_dir", folder);
	DataManager::SetValue("tw_fm_sel_n", "0");
	generation++;
}

const std::string& FmSel_Dir() { return folder; }
std::vector<FmEntry>& FmSel_Entries() { return entries; }

size_t FmSel_Count()
{
	size_t n = 0;
	for (const FmEntry& e : entries)
		n += e.marked;
	return n;
}

static void marks_changed()
{
	DataManager::SetValue("tw_fm_sel_n", std::to_string(FmSel_Count()));
	revision++;
}

void FmSel_All(bool marked)
{
	for (FmEntry& e : entries)
		e.marked = marked;
	marks_changed();
}

void FmSel_Keep()
{
	kept.clear();
	for (const FmEntry& e : entries)
		if (e.marked)
			kept.push_back(e.path);
}

const std::vector<std::string>& FmSel_Kept() { return kept; }

void FmList_Changed(bool top)
{
	revision++;
	if (top)
		generation++;
}

GUIFmList::GUIFmList(xml_node<>* node) : GUIScrollList(node)
{
	mFolderIcon = mFileIcon = NULL;
	mGeneration = mRevision = -1;
	xml_node<>* child = FindNode(node, "icon");
	if (child) {
		mFolderIcon = LoadAttrImage(child, "folder");
		mFileIcon = LoadAttrImage(child, "file");
	}
	mChecked = mUnchecked = NULL;
	mSelect = mModules = false;
	mTouchX = 0;
	xml_node<>* data = FindNode(node, "data");
	if (data && data->first_attribute("mode"))
	{
		std::string mode = data->first_attribute("mode")->value();
		mSelect = mode == "select";
		mModules = mode == "modules";
	}
	child = FindNode(node, "check");
	if (child) {
		mChecked = LoadAttrImage(child, "on");
		mUnchecked = LoadAttrImage(child, "off");
	}
	mDirColor = mLineColor = mFontColor;
	child = FindNode(node, "tree");
	if (child) {
		mDirColor = LoadAttrColor(child, "dir", mFontColor);
		mLineColor = LoadAttrColor(child, "line", mFontColor);
	}
	// the branch lines run from row to row without a break
	if (!mSelect && !mModules)
		mSeparatorH = 0;
	// no pictures are drawn, their size only keeps the rows high enough to touch
	int h = 0;
	if (mFolderIcon && mFolderIcon->GetResource())
		h = mFolderIcon->GetHeight();
	SetMaxIconSize(0, h);
}

// the first row leads one folder up
size_t GUIFmList::UpRows() const
{
	return FmSel_Dir() == "/" ? 0 : 1;
}

void GUIFmList::RenderEntry(size_t index, int yPos, bool selected)
{
	if (selected && hasHighlightColor) {
		gr_color(mHighlightColor.red, mHighlightColor.green, mHighlightColor.blue, mHighlightColor.alpha);
		gr_fill(mRenderX, yPos, mRenderW, actualItemHeight);
	}
	const int middle = yPos + actualItemHeight / 2;
	const bool up = index < UpRows();
	if (!up && index - UpRows() >= FmSel_Entries().size())
		return;
	const FmEntry* e = up ? NULL : &FmSel_Entries()[index - UpRows()];
	int x = mRenderX + 8;
	ImageResource* box = e && e->marked ? mChecked : mUnchecked;
	if (box && box->GetResource()) {
		if (e)
			gr_blit(box->GetResource(), 0, 0, box->GetWidth(), box->GetHeight(), x, middle - box->GetHeight() / 2);
		x += box->GetWidth() + 24;
	}
	ImageResource* icon = !e || e->dir ? mFolderIcon : mFileIcon;
	if (icon && icon->GetResource()) {
		gr_blit(icon->GetResource(), 0, 0, icon->GetWidth(), icon->GetHeight(), x, middle - icon->GetHeight() / 2);
		x += icon->GetWidth() + 20;
	}
	std::string text = up ? ".." : e->name;
	if (e && !e->dir)
		text += "   (" + size_text(e->size) + ")";
	gr_color(mFontColor.red, mFontColor.green, mFontColor.blue, mFontColor.alpha);
	if (mFont && mFont->GetResource())
		gr_textEx_scaleW(x, middle, text.c_str(), mFont->GetResource(), mRenderX + mRenderW - x, TEXT_ONLY_RIGHT, 0);
}

// a module: the box is its switch, the rest of the row opens its page
void GUIFmList::RenderModule(size_t index, int yPos, bool selected)
{
	if (index >= Mods_List().size())
		return;
	const Module& m = Mods_List()[index];
	if (selected && hasHighlightColor) {
		gr_color(mHighlightColor.red, mHighlightColor.green, mHighlightColor.blue, mHighlightColor.alpha);
		gr_fill(mRenderX, yPos, mRenderW, actualItemHeight);
	}
	const int middle = yPos + actualItemHeight / 2;
	int x = mRenderX + 8;
	ImageResource* box = m.enabled ? mChecked : mUnchecked;
	if (box && box->GetResource()) {
		gr_blit(box->GetResource(), 0, 0, box->GetWidth(), box->GetHeight(), x, middle - box->GetHeight() / 2);
		x += box->GetWidth() + 24;
	}
	std::string text = m.name;
	if (!m.version.empty())
		text += "  " + m.version;
	if (m.removing)
		text = std::string("[удалится] ") + text;
	else if (m.update)
		text = std::string("[обновится] ") + text;
	const COLOR& color = m.removing ? mLineColor : mFontColor;
	gr_color(color.red, color.green, color.blue, color.alpha);
	if (mFont && mFont->GetResource())
		gr_textEx_scaleW(x, middle, text.c_str(), mFont->GetResource(), mRenderX + mRenderW - x, TEXT_ONLY_RIGHT, 0);
}

void Fm_Module_Tap(size_t index, bool box);

void GUIFmList::SelectEntry(size_t index)
{
	if (index < UpRows()) {
		size_t slash = FmSel_Dir().find_last_of('/');
		FmSel_Open(slash == 0 ? "/" : FmSel_Dir().substr(0, slash));
		return;
	}
	index -= UpRows();
	if (index >= FmSel_Entries().size())
		return;
	FmEntry& e = FmSel_Entries()[index];
	// the box on the left marks, the rest of a folder row opens it
	int box = mRenderX + (mChecked && mChecked->GetResource() ? mChecked->GetWidth() + 40 : 130);
	if (e.dir && mTouchX > box) {
		FmSel_Open(e.path);
	} else {
		e.marked = !e.marked;
		marks_changed();
		mUpdate = 1;
	}
}

int GUIFmList::NotifyTouch(TOUCH_STATE state, int x, int y)
{
	if (state == TOUCH_START)
		mTouchX = x;
	return GUIScrollList::NotifyTouch(state, x, y);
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
	if (mModules)
		return Mods_List().size();
	if (mSelect)
		return UpRows() + FmSel_Entries().size();
	return visible_nodes().size();
}

// drawn like "tree": the branches are lines, so they fit any font and row height
void GUIFmList::RenderItem(size_t index, int yPos, bool selected)
{
	if (mModules) {
		RenderModule(index, yPos, selected);
		return;
	}
	if (mSelect) {
		RenderEntry(index, yPos, selected);
		return;
	}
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
	if (mModules) {
		int box = mRenderX + (mChecked && mChecked->GetResource() ? mChecked->GetWidth() + 40 : 130);
		Fm_Module_Tap(index, mTouchX <= box);
		return;
	}
	if (mSelect) {
		SelectEntry(index);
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
		Fm_Nano(n.path, "fm_results");
	}
}
