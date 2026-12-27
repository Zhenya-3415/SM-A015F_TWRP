// Control with the hardware keys
#include <linux/input.h>
#include <time.h>
#include <algorithm>
#include <string>
#include <vector>

#include "../data.hpp"
#include "rapidxml.hpp"
#include "objects.hpp"
#include "pages.hpp"
#include "blanktimer.hpp"
#include "twlock.hpp"
#include "twkeys.hpp"

extern blanktimer blankTimer;

namespace {

bool active = false, dirty = false;
int focus = 0;
Page* page_seen = NULL;
int volume_held = 0;              // key code, 0: none
bool volume_spent = false;        // used together with power
double volume_at = 0, power_at = 0, armed_at = 0;
int armed = -1;                   // a swipe waits for the second press

double now()
{
	timespec t;
	clock_gettime(CLOCK_MONOTONIC, &t);
	return t.tv_sec + t.tv_nsec / 1e9;
}

void tap(int x, int y)
{
	PageManager::NotifyTouch(TOUCH_START, x, y);
	PageManager::NotifyTouch(TOUCH_RELEASE, x, y);
}

KeyTarget area(int x, int y, int w, int h)
{
	KeyTarget t;
	t.x = x;
	t.y = y;
	t.confirm = false;
	t.rect = [=](int& rx, int& ry, int& rw, int& rh) { rx = x; ry = y; rw = w; rh = h; return true; };
	t.press = [=]() { tap(x + w / 2, y + h / 2); };
	return t;
}

std::vector<KeyTarget> targets()
{
	std::vector<KeyTarget> out;
	Page* page = PageManager::KeyPage();
	if (!page)
		return out;
	for (ActionObject* object : page->Actions())
		object->KeyTargets(out);
	std::stable_sort(out.begin(), out.end(), [](const KeyTarget& a, const KeyTarget& b) {
		return a.y != b.y ? a.y < b.y : a.x < b.x;
	});
	if (page != page_seen) {
		page_seen = page;
		focus = 0;
		armed = -1;
	}
	if (focus >= (int)out.size())
		focus = out.empty() ? 0 : out.size() - 1;
	return out;
}

void move(int step)
{
	std::vector<KeyTarget> all = targets();
	if (all.empty())
		return;
	const int n = all.size();
	focus = ((focus + step) % n + n) % n;
	armed = -1;
	if (all[focus].show)
		all[focus].show();
	dirty = true;
}

void press()
{
	std::vector<KeyTarget> all = targets();
	if (focus >= (int)all.size())
		return;
	if (all[focus].confirm && (armed != focus || now() - armed_at > 4)) {
		armed = focus;
		armed_at = now();
		dirty = true;
		return;
	}
	armed = -1;
	dirty = true;
	all[focus].press();
}

} // namespace

bool Keys_Active() { return active; }

void Keys_Off()
{
	if (active)
		dirty = true;
	active = false;
}

bool Keys_Dirty()
{
	bool was = dirty;
	dirty = false;
	return was;
}

bool Keys_Event(int code, int value)
{
	HardwareKeyboard* kb = PageManager::GetHardwareKeyboard();
	if (code == KEY_VOLUMEUP || code == KEY_VOLUMEDOWN) {
		if (value == 1) {
			volume_held = code;
			volume_spent = false;
			volume_at = now();
		} else if (value == 0 && volume_held == code) {
			volume_held = 0;
			if (volume_spent) {
				kb->KeyUp(code);
				return true;
			}
			if (blankTimer.isScreenOff()) {
				blankTimer.resetTimerAndUnblank();
				return true;
			}
			blankTimer.resetTimerAndUnblank();
			if (!active) {            // the first press only shows the frame
				active = true;
				page_seen = NULL;
				dirty = true;
				return true;
			}
			// held for a moment: jump over five entries
			const int step = now() - volume_at > 0.6 ? 5 : 1;
			move(code == KEY_VOLUMEDOWN ? step : -step);
		}
		return true;
	}
	if (code != KEY_POWER)
		return false;
	if (volume_held) {                // power with volume stays the screenshot
		if (value == 1 && !volume_spent) {
			volume_spent = true;
			kb->KeyDown(volume_held);
		}
		return false;
	}
	if (!active || blankTimer.isScreenOff()) {
		power_at = 0;
		return false;
	}
	if (value == 1) {
		power_at = now();
	} else if (value == 0 && power_at > 0) {
		const bool held = now() - power_at > 0.6;
		power_at = 0;
		blankTimer.resetTimerAndUnblank();
		if (!held) {
			press();
		} else if (!Lock_Active()) {
			kb->KeyDown(KEY_BACK);
			kb->KeyUp(KEY_BACK);
			dirty = true;
		}
	}
	return true;
}

void Keys_Draw()
{
	if (!active)
		return;
	std::vector<KeyTarget> all = targets();
	int x, y, w, h;
	if (focus >= (int)all.size() || !all[focus].rect(x, y, w, h))
		return;
	const int t = 6;
	if (armed == focus)
		gr_color(255, 70, 60, 255);
	else
		gr_color(255, 255, 255, 255);
	gr_fill(x, y, w, t);
	gr_fill(x, y + h - t, w, t);
	gr_fill(x, y, t, h);
	gr_fill(x + w - t, y, t, h);
}

// ---- what each control offers

void GUIButton::KeyTargets(std::vector<KeyTarget>& out)
{
	int x, y, w, h;
	GetActionPos(x, y, w, h);
	if (isConditionTrue() && w > 0 && h > 0)
		out.push_back(area(x, y, w, h));
}

void GUICheckbox::KeyTargets(std::vector<KeyTarget>& out)
{
	int x, y, w, h;
	GetActionPos(x, y, w, h);
	if (isConditionTrue() && w > 0 && h > 0)
		out.push_back(area(x, y, w, h));
}

void GUIScrollList::KeyTargets(std::vector<KeyTarget>& out)
{
	if (!isConditionTrue() || actualItemHeight <= 0)
		return;
	const size_t count = GetItemCount(), visible = GetDisplayItemCount();
	if (!count || (!allowSelection && count <= visible))
		return;
	// text that only scrolls is paged through, not walked line by line
	const size_t step = allowSelection || visible == 0 ? 1 : visible;
	for (size_t i = 0; i < count; i += step) {
		KeyTarget t = area(mRenderX, mRenderY + mHeaderH, mRenderW, actualItemHeight);
		t.show = [this, i]() { SetVisibleListLocation(i); };
		t.rect = [this, i](int& x, int& y, int& w, int& h) {
			x = mRenderX;
			w = mRenderW;
			h = actualItemHeight;
			y = mRenderY + mHeaderH + ((int)i - firstDisplayedItem) * actualItemHeight + y_offset;
			return y >= mRenderY && y + h / 2 < mRenderY + mRenderH;
		};
		auto rect = t.rect;
		const bool selectable = allowSelection;
		t.press = [this, rect, selectable]() {
			int x, y, w, h;
			if (selectable && rect(x, y, w, h))
				tap(x + w / 2, y + h / 2);
		};
		out.push_back(t);
		KeyBox(out, t);
	}
}

// a list of files or modules has a box to the left of the row
void GUIFmList::KeyBox(std::vector<KeyTarget>& out, const KeyTarget& row)
{
	if (!mSelect && !mModules)
		return;
	KeyTarget box = row;
	auto rect = row.rect;
	box.rect = [rect](int& x, int& y, int& w, int& h) {
		if (!rect(x, y, w, h))
			return false;
		w = 110;
		return true;
	};
	auto where = box.rect;
	box.press = [where]() {
		int x, y, w, h;
		if (where(x, y, w, h))
			tap(x + w / 2, y + h / 2);
	};
	out.insert(out.end() - 1, box);
}

void GUIKeyboard::KeyTargets(std::vector<KeyTarget>& out)
{
	if (!isConditionTrue() || currentLayout < 1)
		return;
	const Layout& lay = layouts[currentLayout - 1];
	int top = 0;
	for (int row = 0; row < MAX_KEYBOARD_ROWS; ++row) {
		if (lay.row_end_y[row] <= top)
			break;
		int left = 0;
		for (int col = 0; col < MAX_KEYBOARD_KEYS; ++col) {
			const Key& key = lay.keys[row][col];
			if (key.end_x > left && (key.key != 0 || key.layout != 0))
				out.push_back(area(mRenderX + left, mRenderY + top, key.end_x - left, lay.row_end_y[row] - top));
			left = key.end_x;
		}
		top = lay.row_end_y[row];
	}
}

void GUISlider::KeyTargets(std::vector<KeyTarget>& out)
{
	if (!isConditionTrue())
		return;
	const int x = mRenderX, y = mRenderY, w = mRenderW, h = mRenderH;
	KeyTarget t = area(x, y, w, h);
	t.confirm = true;
	t.press = [=]() {
		PageManager::NotifyTouch(TOUCH_START, x + 1, y + h / 2);
		PageManager::NotifyTouch(TOUCH_DRAG, x + w - 1, y + h / 2);
		PageManager::NotifyTouch(TOUCH_RELEASE, x + w - 1, y + h / 2);
	};
	out.push_back(t);
}

void GUISliderValue::KeyTargets(std::vector<KeyTarget>& out)
{
	int x, y, w, h;
	GetActionPos(x, y, w, h);
	if (!isConditionTrue() || w < 100 || h <= 0)
		return;
	for (int i = 0; i < 5; i++) {
		KeyTarget t = area(x + i * (w - 80) / 4, y, 80, h);
		const int at = x + 1 + i * (w - 3) / 4;
		t.press = [=]() { tap(at, y + h / 2); };
		out.push_back(t);
	}
}
