// File manager: full screen text editor with a cursor and its own RU/EN keyboard
#include <stdlib.h>
#include <string.h>
#include <algorithm>
#include <string>
#include <vector>

#include "../twcommon.h"
#include "../data.hpp"
#include "minuitwrp/minui.h"
#include "rapidxml.hpp"
#include "objects.hpp"
#include "pages.hpp"
#include "fmlist.hpp"

int gui_changePage(std::string newPage);

namespace {

const int TOOLBAR_H = 110, ROW_H = 116, KEY_ROWS = 5, GUTTER = 5, TAB = 4;
const size_t UNDO_LIMIT = 40;

enum { K_CHAR, K_SHIFT, K_BACK, K_ENTER, K_SPACE, K_LANG, K_SYMBOLS, K_TAB,
	K_SAVE, K_UNDO, K_UP, K_DOWN, K_LEFT, K_RIGHT };
enum { EDIT_NONE, EDIT_TYPE, EDIT_ERASE, EDIT_OTHER };

struct Snapshot { std::vector<std::string> lines; size_t line, pos; };

// The editor state outlives the page, so leaving to a dialog and back keeps it
struct State {
	int generation = -1;
	size_t line = 0, pos = 0;          // cursor: pos is a byte offset on a character boundary
	int scroll = 0;                    // pixels scrolled from the first row
	float speed = 0;                   // inertia, pixels per frame
	std::vector<Snapshot> undo;
	int last_edit = EDIT_NONE;
	int lang = 0;                      // 0 EN, 1 RU
	bool symbols = false;
	int shift = 0;                     // 0 off, 1 next letter, 2 locked
} st;

const char* LETTERS[2][2][4] = {
	{ { "1234567890", "qwertyuiop", "asdfghjkl", "zxcvbnm" },
	  { "1234567890", "QWERTYUIOP", "ASDFGHJKL", "ZXCVBNM" } },
	{ { "1234567890", "йцукенгшщзхъ", "фывапролджэё", "ячсмитьбю" },
	  { "1234567890", "ЙЦУКЕНГШЩЗХЪ", "ФЫВАПРОЛДЖЭЁ", "ЯЧСМИТЬБЮ" } },
};
const char* SYMBOLS[4] = { "1234567890", "!@#$%^&*()", "-_=+[]{}<>", ";:,'\"\\|/?`~" };

size_t next_char(const std::string& s, size_t p)
{
	if (p >= s.size())
		return s.size();
	p++;
	while (p < s.size() && (s[p] & 0xC0) == 0x80)
		p++;
	return p;
}

size_t prev_char(const std::string& s, size_t p)
{
	if (p == 0)
		return 0;
	p--;
	while (p > 0 && (s[p] & 0xC0) == 0x80)
		p--;
	return p;
}

int width_of(const std::string& s, size_t from, size_t to)
{
	int cols = 0;
	for (size_t p = from; p < to; p = next_char(s, p))
		cols += s[p] == '\t' ? TAB : 1;
	return cols;
}

// byte offset of the column inside [from, to]
size_t at_column(const std::string& s, size_t from, size_t to, int col)
{
	int cols = 0;
	size_t p = from;
	while (p < to) {
		int w = s[p] == '\t' ? TAB : 1;
		if (cols + w > col)
			break;
		cols += w;
		p = next_char(s, p);
	}
	return p;
}

} // namespace

GUIFmEditor::GUIFmEditor(xml_node<>* node) : GUIObject(node)
{
	mFont = mKeyFont = NULL;
	mCharW = mLineH = 1;
	mCols = 10;
	mRedraw = true;
	mPressed = -1;
	mDragY = 0;
	mDragging = false;
	if (!node)
		return;
	mFont = LoadAttrFont(FindNode(node, "font"), "resource");
	mKeyFont = LoadAttrFont(FindNode(node, "keyfont"), "resource");
	xml_node<>* color = FindNode(node, "color");
	mTextColor = LoadAttrColor(color, "text", COLOR(255, 255, 255, 255));
	mBackColor = LoadAttrColor(color, "background", COLOR(0, 0, 0, 255));
	mKeyColor = LoadAttrColor(color, "key", COLOR(64, 64, 64, 255));
	mAccentColor = LoadAttrColor(color, "accent", COLOR(0, 144, 202, 255));
	LoadPlacement(FindNode(node, "placement"), &mRenderX, &mRenderY, &mRenderW, &mRenderH);
	SetActionPos(mRenderX, mRenderY, mRenderW, mRenderH);
	if (mFont && mFont->GetResource()) {
		mCharW = std::max(1, twrpTruetype::gr_ttf_measureEx("0000000000", mFont->GetResource()) / 10);
		mLineH = mFont->GetHeight() + 14;
	}
	mCols = std::max(10, mRenderW / mCharW - GUTTER - 1);
}

int GUIFmEditor::textTop() const { return mRenderY + TOOLBAR_H; }
int GUIFmEditor::keysTop() const { return mRenderY + mRenderH - ROW_H * KEY_ROWS; }
size_t GUIFmEditor::pageRows() const { return std::max(1, (keysTop() - textTop()) / mLineH); }

// soft wrap: one entry per screen row
void GUIFmEditor::layoutText()
{
	mRows.clear();
	std::vector<std::string>& lines = FmText_Lines();
	for (size_t i = 0; i < lines.size(); i++) {
		const std::string& s = lines[i];
		size_t from = 0;
		do {
			size_t to = at_column(s, from, s.size(), mCols);
			if (to == from && from < s.size())
				to = next_char(s, from);
			mRows.push_back({i, from, to});
			from = to;
		} while (from < s.size());
	}
}

size_t GUIFmEditor::cursorRow() const
{
	for (size_t r = 0; r < mRows.size(); r++) {
		const EdRow& row = mRows[r];
		bool last = r + 1 >= mRows.size() || mRows[r + 1].line != row.line;
		if (row.line == st.line && st.pos >= row.from && (st.pos < row.to || (last && st.pos == row.to)))
			return r;
	}
	return 0;
}

void GUIFmEditor::showCursor()
{
	int y = cursorRow() * mLineH, area = keysTop() - textTop();
	st.speed = 0;
	if (y < st.scroll)
		st.scroll = y;
	else if (y + mLineH > st.scroll + area)
		st.scroll = y + mLineH - area;
}

// new file: start at the top; also keeps the cursor inside the text
void GUIFmEditor::sync()
{
	if (st.generation != FmText_Generation()) {
		st.generation = FmText_Generation();
		st.line = st.pos = 0;
		st.scroll = 0;
		st.speed = 0;
		st.undo.clear();
		st.last_edit = EDIT_NONE;
		mRedraw = true;
	}
	if (!FmText_Ready()) {
		mRows.clear();
		return;
	}
	std::vector<std::string>& lines = FmText_Lines();
	if (lines.empty())
		lines.push_back("");
	st.line = std::min(st.line, lines.size() - 1);
	st.pos = std::min(st.pos, lines[st.line].size());
	layoutText();
}

// undo step per burst of typing or erasing, not per character
void GUIFmEditor::remember(int kind)
{
	if (kind == EDIT_OTHER || kind != st.last_edit) {
		st.undo.push_back({FmText_Lines(), st.line, st.pos});
		if (st.undo.size() > UNDO_LIMIT)
			st.undo.erase(st.undo.begin());
	}
	st.last_edit = kind;
}

void GUIFmEditor::modified()
{
	if (!FmText_Dirty())
		DataManager::SetValue("tw_fm_msg", "Изменено, не сохранено");
	FmText_Changed();
}

void GUIFmEditor::type(const std::string& text)
{
	remember(EDIT_TYPE);
	FmText_Lines()[st.line].insert(st.pos, text);
	st.pos += text.size();
	modified();
}

void GUIFmEditor::enter()
{
	remember(EDIT_OTHER);
	std::vector<std::string>& lines = FmText_Lines();
	std::string rest = lines[st.line].substr(st.pos);
	lines[st.line].erase(st.pos);
	lines.insert(lines.begin() + st.line + 1, rest);
	st.line++;
	st.pos = 0;
	modified();
}

void GUIFmEditor::backspace()
{
	std::vector<std::string>& lines = FmText_Lines();
	if (st.pos == 0 && st.line == 0)
		return;
	remember(EDIT_ERASE);
	if (st.pos > 0) {
		size_t from = prev_char(lines[st.line], st.pos);
		lines[st.line].erase(from, st.pos - from);
		st.pos = from;
	} else {
		st.pos = lines[st.line - 1].size();
		lines[st.line - 1] += lines[st.line];
		lines.erase(lines.begin() + st.line);
		st.line--;
	}
	modified();
}

void GUIFmEditor::move(int key)
{
	std::vector<std::string>& lines = FmText_Lines();
	st.last_edit = EDIT_NONE;
	if (key == K_LEFT) {
		if (st.pos > 0)
			st.pos = prev_char(lines[st.line], st.pos);
		else if (st.line > 0)
			st.pos = lines[--st.line].size();
	} else if (key == K_RIGHT) {
		if (st.pos < lines[st.line].size())
			st.pos = next_char(lines[st.line], st.pos);
		else if (st.line + 1 < lines.size()) {
			st.line++;
			st.pos = 0;
		}
	} else {
		size_t row = cursorRow();
		if ((key == K_UP && row == 0) || (key == K_DOWN && row + 1 >= mRows.size()))
			return;
		int col = width_of(lines[st.line], mRows[row].from, st.pos);
		placeCursor(key == K_UP ? row - 1 : row + 1, col);
	}
}

void GUIFmEditor::placeCursor(size_t row, int col)
{
	if (mRows.empty())
		return;
	row = std::min(row, mRows.size() - 1);
	const EdRow& r = mRows[row];
	std::vector<std::string>& lines = FmText_Lines();
	st.line = r.line;
	st.pos = at_column(lines[r.line], r.from, r.to, std::max(0, col));
	// the end of a wrapped row belongs to the next row
	bool last = row + 1 >= mRows.size() || mRows[row + 1].line != r.line;
	if (!last && st.pos == r.to && r.to > r.from)
		st.pos = prev_char(lines[r.line], r.to);
	st.last_edit = EDIT_NONE;
}

void GUIFmEditor::buildKeys()
{
	mKeys.clear();
	const int x0 = mRenderX, w = mRenderW;
	// toolbar
	const char* tools[6] = { "Сохранить", "Отмена", "", "", "", "" };
	const int codes[6] = { K_SAVE, K_UNDO, K_UP, K_DOWN, K_LEFT, K_RIGHT };
	const int parts[6] = { 3, 3, 2, 2, 2, 2 };
	for (int i = 0, used = 0; i < 6; used += parts[i], i++)
		mKeys.push_back({x0 + w * used / 14, mRenderY, w * (used + parts[i]) / 14 - w * used / 14, TOOLBAR_H, codes[i], tools[i]});

	const int top = keysTop();
	for (int row = 0; row < 4; row++) {
		std::string chars = st.symbols ? SYMBOLS[row] : LETTERS[st.lang][st.shift ? 1 : 0][row];
		std::vector<std::string> list;
		for (size_t p = 0; p < chars.size(); p = next_char(chars, p))
			list.push_back(chars.substr(p, next_char(chars, p) - p));
		// the last row of characters also holds Shift and Backspace
		int side = row == 3 ? w * 13 / 100 : 0;
		int inner = w - 2 * side;
		int n = list.size();
		for (int i = 0; i < n; i++)
			mKeys.push_back({x0 + side + inner * i / n, top + row * ROW_H, inner * (i + 1) / n - inner * i / n, ROW_H, K_CHAR, list[i]});
		if (row == 3) {
			mKeys.push_back({x0, top + 3 * ROW_H, side, ROW_H, st.symbols ? K_TAB : K_SHIFT,
					st.symbols ? "Tab" : (st.shift == 2 ? "SHIFT" : "Shift")});
			mKeys.push_back({x0 + w - side, top + 3 * ROW_H, side, ROW_H, K_BACK, "Del"});
		}
	}
	const int y = top + 4 * ROW_H;
	struct { int code, part; const char* label; } bottom[5] = {
		{ K_SYMBOLS, 15, st.symbols ? "ABC" : "#+=" },
		{ K_LANG, 17, st.lang ? "RU" : "EN" },
		{ K_SPACE, 34, "пробел" },
		{ K_CHAR, 12, "." },
		{ K_ENTER, 22, "Ввод" },
	};
	for (int i = 0, used = 0; i < 5; used += bottom[i].part, i++)
		mKeys.push_back({x0 + w * used / 100, y, w * (used + bottom[i].part) / 100 - w * used / 100, ROW_H, bottom[i].code, bottom[i].label});
}

void GUIFmEditor::press(int key)
{
	const EdKey k = mKeys[key];
	if (k.code == K_SYMBOLS) {
		st.symbols = !st.symbols;
	} else if (k.code == K_LANG) {
		st.lang = 1 - st.lang;
		st.symbols = false;
	} else if (k.code == K_SHIFT) {
		st.shift = (st.shift + 1) % 3;
	} else if (FmText_Ready()) {
		sync();
		switch (k.code) {
		case K_CHAR:
			type(k.label);
			if (st.shift == 1)
				st.shift = 0;
			break;
		case K_SPACE: type(" "); break;
		case K_TAB: type("\t"); break;
		case K_ENTER: enter(); break;
		case K_BACK: backspace(); break;
		case K_SAVE:
			DataManager::SetValue("tw_fm_msg", FmText_Save() ? "Сохранено" : FmText_Error());
			st.last_edit = EDIT_NONE;
			break;
		case K_UNDO:
			if (!st.undo.empty()) {
				FmText_Lines() = st.undo.back().lines;
				st.line = st.undo.back().line;
				st.pos = st.undo.back().pos;
				st.undo.pop_back();
				st.last_edit = EDIT_NONE;
				modified();
			}
			break;
		default:
			move(k.code);
		}
		sync();
		showCursor();
	}
	buildKeys();
	mRedraw = true;
}

void GUIFmEditor::scrollTo(int pos)
{
	int max = std::max(0, (int)mRows.size() * mLineH - (keysTop() - textTop()));
	st.scroll = std::max(0, std::min(pos, max));
	mRedraw = true;
}

void GUIFmEditor::drawText(int x, int y, const std::string& s, FontResource* font, const COLOR& c, int max_w)
{
	if (!font || !font->GetResource() || s.empty())
		return;
	gr_color(c.red, c.green, c.blue, c.alpha);
	gr_textEx_scaleW(x, y, s.c_str(), font->GetResource(), max_w, TOP_LEFT, 0);
}

int GUIFmEditor::Render(void)
{
	if (!isConditionTrue())
		return 0;
	sync();
	buildKeys();
	gr_color(mBackColor.red, mBackColor.green, mBackColor.blue, 255);
	gr_fill(mRenderX, mRenderY, mRenderW, mRenderH);

	const int left = mRenderX + (GUTTER + 1) * mCharW;
	if (FmText_Ready()) {
		std::vector<std::string>& lines = FmText_Lines();
		size_t cursor = cursorRow();
		gr_clip(mRenderX, textTop(), mRenderW, keysTop() - textTop());
		for (size_t i = st.scroll / mLineH; i < mRows.size(); i++) {
			const EdRow& r = mRows[i];
			int y = textTop() + (int)i * mLineH - st.scroll;
			if (y >= keysTop())
				break;
			if (r.from == 0) {
				std::string number = std::to_string(r.line + 1);
				drawText(mRenderX + (GUTTER - (int)number.size()) * mCharW, y, number, mFont, mAccentColor, GUTTER * mCharW);
			}
			std::string shown;
			for (size_t p = r.from; p < r.to; p = next_char(lines[r.line], p))
				if (lines[r.line][p] == '\t')
					shown += std::string(TAB, ' ');
				else
					shown += lines[r.line].substr(p, next_char(lines[r.line], p) - p);
			drawText(left, y, shown, mFont, mTextColor, mRenderX + mRenderW - left);
			if (i == cursor) {
				gr_color(mAccentColor.red, mAccentColor.green, mAccentColor.blue, 255);
				gr_fill(left + width_of(lines[r.line], r.from, st.pos) * mCharW, y, 4, mLineH);
			}
		}
		gr_noclip();
	}

	for (size_t i = 0; i < mKeys.size(); i++) {
		const EdKey& k = mKeys[i];
		bool active = (int)i == mPressed || (k.code == K_SHIFT && st.shift);
		const COLOR& c = active ? mAccentColor : mKeyColor;
		gr_color(c.red, c.green, c.blue, 255);
		gr_fill(k.x + 3, k.y + 4, k.w - 6, k.h - 8);
		if (k.code >= K_UP) {
			gr_color(mTextColor.red, mTextColor.green, mTextColor.blue, 255);
			const int cx = k.x + k.w / 2, cy = k.y + k.h / 2, r = 18;
			for (int n = 0; n <= r; n++) {
				if (k.code == K_UP) gr_fill(cx - n, cy - r / 2 + n, 2 * n + 1, 1);
				else if (k.code == K_DOWN) gr_fill(cx - n, cy + r / 2 - n, 2 * n + 1, 1);
				else if (k.code == K_LEFT) gr_fill(cx - r / 2 + n, cy - n, 1, 2 * n + 1);
				else gr_fill(cx + r / 2 - n, cy - n, 1, 2 * n + 1);
			}
		} else if (mKeyFont && mKeyFont->GetResource()) {
			int tw = twrpTruetype::gr_ttf_measureEx(k.label.c_str(), mKeyFont->GetResource());
			drawText(k.x + std::max(3, (k.w - tw) / 2), k.y + (k.h - mKeyFont->GetHeight()) / 2, k.label,
					mKeyFont, mTextColor, k.w - 6);
		}
	}
	mRedraw = false;
	return 0;
}

int GUIFmEditor::Update(void)
{
	if (!isConditionTrue())
		return 0;
	if (st.generation != FmText_Generation())
		mRedraw = true;
	// inertia starts when the finger is lifted
	if (st.speed != 0 && !mDragging && FmText_Ready()) {
		int before = st.scroll;
		scrollTo(st.scroll + (int)st.speed);
		st.speed *= 0.92f;
		if (st.scroll == before || (st.speed < 2 && st.speed > -2))
			st.speed = 0;
	}
	return mRedraw ? 2 : 0;
}

int GUIFmEditor::NotifyTouch(TOUCH_STATE state, int x, int y)
{
	if (state == TOUCH_START) {
		mPressed = -1;
		mDragging = false;
		mDragY = y;
		st.speed = 0;
		for (size_t i = 0; i < mKeys.size(); i++) {
			const EdKey& k = mKeys[i];
			if (x >= k.x && x < k.x + k.w && y >= k.y && y < k.y + k.h) {
				mPressed = i;
				press(i);
				break;
			}
		}
	} else if (state == TOUCH_HOLD || state == TOUCH_REPEAT) {
		// a finger resting after a drag does not fling
		st.speed = 0;
		// holding repeats erasing and the arrows
		if (mPressed >= 0 && mPressed < (int)mKeys.size()) {
			int code = mKeys[mPressed].code;
			if (code == K_BACK || code >= K_UP)
				press(mPressed);
		}
	} else if (state == TOUCH_DRAG) {
		if (mPressed < 0 && FmText_Ready()) {
			int step = mDragY - y;
			// a few pixels of jitter are still a tap
			if (mDragging || step > 12 || step < -12) {
				scrollTo(st.scroll + step);
				st.speed = 0.6f * step + 0.4f * st.speed;
				mDragY = y;
				mDragging = true;
			}
		}
	} else if (state == TOUCH_RELEASE) {
		if (mPressed < 0 && !mDragging && FmText_Ready() && y >= textTop() && y < keysTop()) {
			sync();
			int col = (x - mRenderX - (GUTTER + 1) * mCharW + mCharW / 2) / mCharW;
			placeCursor((y - textTop() + st.scroll) / mLineH, col);
		}
		if (!mDragging)
			st.speed = 0;
		mPressed = -1;
		mDragging = false;
		mRedraw = true;
	}
	return 0;
}
