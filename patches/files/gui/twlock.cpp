// Recovery lock (PIN, password, pattern), notifications and the torch
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>
#include <fcntl.h>
#include <algorithm>
#include <string>
#include <vector>

#include <openssl/evp.h>

#include "../twcommon.h"
#include "../data.hpp"
#include "minuitwrp/minui.h"
#include "rapidxml.hpp"
#include "objects.hpp"
#include "pages.hpp"
#include "twlock.hpp"
#include "twkeys.hpp"

int gui_changeOverlay(std::string overlay);

#ifndef TW_LOCK_FILE
// /cache survives a reboot; wiping it from a stock recovery is the way back after a forgotten secret
#define TW_LOCK_FILE "/cache/.twrp_lock"
#endif

namespace {

const int ITERATIONS = 20000;
const size_t NOTES = 20;
const double GRACE = 0.6;          // seconds in which power pressed again takes the lock back

std::vector<Note> notes;
bool active = false, was_active = false;
double engaged_at = 0;
std::string usb_udc;               // the USB controller that was taken from the gadget
double blocked_until = 0;

double seconds_now()
{
	timespec t;
	clock_gettime(CLOCK_MONOTONIC, &t);
	return t.tv_sec + t.tv_nsec / 1e9;
}

std::string hex(const unsigned char* data, size_t size)
{
	std::string out;
	char b[3];
	for (size_t i = 0; i < size; i++) {
		snprintf(b, sizeof(b), "%02x", data[i]);
		out += b;
	}
	return out;
}

std::string derive(const std::string& secret, const std::string& salt)
{
	unsigned char key[32];
	if (PKCS5_PBKDF2_HMAC(secret.data(), secret.size(), (const unsigned char*)salt.data(), salt.size(),
			ITERATIONS, EVP_sha256(), sizeof(key), key) != 1)
		return "";
	return hex(key, sizeof(key));
}

bool read_lock(int& type, std::string& salt, std::string& hash)
{
	FILE* f = fopen(TW_LOCK_FILE, "r");
	if (!f)
		return false;
	char s[65] = "", h[65] = "";
	int t = 0;
	bool ok = fscanf(f, "%d %64s %64s", &t, s, h) == 3 && t > LOCK_NONE && t <= LOCK_PATTERN;
	fclose(f);
	type = t;
	salt = s;
	hash = h;
	return ok;
}

bool read_duress(std::string& salt, std::string& hash)
{
	FILE* f = fopen(TW_LOCK_FILE, "r");
	if (!f)
		return false;
	char s[65] = "", h[65] = "";
	bool ok = fscanf(f, "%*d %*64s %*64s %64s %64s", s, h) == 2;
	fclose(f);
	salt = s;
	hash = h;
	return ok;
}

std::string new_salt()
{
	unsigned char random[16] = {0};
	FILE* r = fopen("/dev/urandom", "rb");
	if (!r)
		return "";
	bool ok = fread(random, 1, sizeof(random), r) == sizeof(random);
	fclose(r);
	return ok ? hex(random, sizeof(random)) : "";
}

// the whole file or nothing
bool save_lock(const std::string& text)
{
	std::string tmp = std::string(TW_LOCK_FILE) + ".new";
	FILE* f = fopen(tmp.c_str(), "w");
	if (!f)
		return false;
	bool ok = fputs(text.c_str(), f) >= 0 && fflush(f) == 0 && fsync(fileno(f)) == 0;
	ok = fclose(f) == 0 && ok;
	chmod(tmp.c_str(), 0600);
	if (ok)
		ok = rename(tmp.c_str(), TW_LOCK_FILE) == 0;
	if (!ok)
		unlink(tmp.c_str());
	return ok;
}

bool write_file(const char* path, const std::string& value)
{
	int fd = open(path, O_WRONLY | O_CLOEXEC);
	if (fd < 0)
		return false;
	bool ok = write(fd, value.data(), value.size()) == (ssize_t)value.size();
	close(fd);
	return ok;
}

std::string read_word(const char* path)
{
	FILE* f = fopen(path, "r");
	if (!f)
		return "";
	char buf[128] = "";
	if (fscanf(f, "%127s", buf) != 1)
		buf[0] = 0;
	fclose(f);
	return buf;
}

// seconds to wait after this many wrong tries in a row
int wait_after(int wrong)
{
	if (wrong >= 25)
		return 3600;
	if (wrong == 0 || wrong % 5 != 0)
		return 0;
	static const int steps[] = { 30, 60, 300, 900 };
	return steps[wrong / 5 - 1];
}

int read_wrong()
{
	return atoi(read_word(TW_LOCK_FILE ".fails").c_str());
}

void write_wrong(int wrong)
{
	FILE* f = fopen(TW_LOCK_FILE ".fails", "w");
	if (!f)
		return;
	fprintf(f, "%d\n", wrong);
	fflush(f);
	fsync(fileno(f));
	fclose(f);
}

// detaches the gadget from the controller: adb and MTP are gone until the phone is unlocked
void usb_close()
{
	const char* udc = "/config/usb_gadget/g1/UDC";
	std::string name = read_word(udc);
	if (!name.empty() && write_file(udc, "\n"))
		usb_udc = name;
}

void usb_open()
{
	if (!usb_udc.empty())
		write_file("/config/usb_gadget/g1/UDC", usb_udc);
	usb_udc.clear();
}

} // namespace

int Lock_Type()
{
	int type;
	std::string salt, hash;
	return read_lock(type, salt, hash) ? type : LOCK_NONE;
}

bool Lock_Check(const std::string& secret)
{
	int type;
	std::string salt, hash;
	return read_lock(type, salt, hash) && derive(secret, salt) == hash;
}

bool Lock_Set(int type, const std::string& secret)
{
	if (type == LOCK_NONE)
		return unlink(TW_LOCK_FILE) == 0 || Lock_Type() == LOCK_NONE;
	std::string salt = new_salt(), hash = salt.empty() ? "" : derive(secret, salt);
	if (hash.empty())
		return false;
	return save_lock(std::to_string(type) + " " + salt + " " + hash + "\n");
}

bool Lock_Has_Duress()
{
	std::string salt, hash;
	return read_duress(salt, hash);
}

bool Lock_Is_Duress(const std::string& secret)
{
	std::string salt, hash;
	return read_duress(salt, hash) && derive(secret, salt) == hash;
}

bool Lock_Set_Duress(const std::string& secret)
{
	int type;
	std::string salt, hash;
	if (!read_lock(type, salt, hash))
		return false;
	std::string text = std::to_string(type) + " " + salt + " " + hash + "\n";
	if (!secret.empty()) {
		std::string salt2 = new_salt(), hash2 = salt2.empty() ? "" : derive(secret, salt2);
		if (hash2.empty() || Lock_Check(secret))
			return false;
		text += salt2 + " " + hash2 + "\n";
	}
	return save_lock(text);
}

bool Lock_Active() { return active; }

void Lock_ScreenOff()
{
	was_active = active;
	if (Lock_Type() == LOCK_NONE) {
		gui_changeOverlay("lock");
		return;
	}
	active = true;
	engaged_at = seconds_now();
	gui_changeOverlay("locked");
	Lock_Tick();
}

void Lock_ScreenOn()
{
	if (active && !was_active && seconds_now() - engaged_at < GRACE)
		Lock_Open();
}

void Lock_Start()
{
	if (Lock_Type() != LOCK_NONE) {
		blocked_until = seconds_now() + wait_after(read_wrong());
		Lock_ScreenOff();
		was_active = true;
	}
}

void Lock_Open()
{
	active = false;
	usb_open();
	gui_changeOverlay("");
}

// a running backup or sideload may be using the cable, so it is closed afterwards
void Lock_Tick()
{
	if (active && usb_udc.empty() && DataManager::GetIntValue("tw_busy") == 0)
		usb_close();
}

void Note_Add(const std::string& text)
{
	char stamp[8] = "";
	time_t now = time(0);
	strftime(stamp, sizeof(stamp), "%H:%M", localtime(&now));
	notes.insert(notes.begin(), {stamp, text});
	if (notes.size() > NOTES)
		notes.pop_back();
}

const std::vector<Note>& Note_List() { return notes; }
void Note_Clear() { notes.clear(); }

// only operations that take time or change the phone are worth a notification
static std::string operation_title(const std::string& operation)
{
	if (operation == "Flashing" || operation == "Flash Image")
		return "Прошивка";
	if (operation == "Nandroid" || operation == "imaging") {
		std::string title = DataManager::GetStrValue("tw_action_text1");
		return title.empty() ? "Резервная копия" : title;
	}
	if (operation == "Format")
		return "Очистка";
	if (operation == "Change File System" || operation == "Partition SD Card"
			|| operation == "Repair Partition" || operation == "Resize Partition")
		return "Работа с разделом";
	if (operation == "Sideload")
		return "ADB Sideload";
	if (operation == "Repack Image")
		return "Перепаковка образа";
	if (operation == "File manager")
		return "Проводник";
	if (operation == "Fix Contexts")
		return "Исправление контекста";
	if (operation == "OpenRecoveryScript")
		return "Сценарий OpenRecovery";
	return "";
}

void Note_Operation(const std::string& operation, bool failed)
{
	std::string title = operation_title(operation);
	if (!title.empty())
		Note_Add(title + (failed ? ": ошибка" : ": готово"));
}

void Torch_Toggle()
{
	// the node differs between kernels: the first one that exists is used
	static const char* const nodes[] = {
		"/sys/class/camera/flash/rear_flash", "/sys/class/camera/flash/rear_torch_flash",
		"/sys/class/leds/flashlight/brightness", "/sys/class/leds/led:flashlight/brightness",
		"/sys/class/leds/led:torch_0/brightness", "/sys/class/leds/torch-light0/brightness",
		"/sys/class/leds/torch/brightness",
	};
	static bool lit = false;
	for (const char* node : nodes) {
		if (access(node, W_OK) != 0)
			continue;
		lit = !lit;
		int value = lit ? 1 : 0;
		if (lit && strstr(node, "/leds/")) {
			std::string max = std::string(node, strrchr(node, '/') - node) + "/max_brightness";
			value = std::max(1, std::min(100, atoi(read_word(max.c_str()).c_str())));
		}
		write_file(node, std::to_string(value));
		// Qualcomm flash LEDs light up only while their switch is on as well
		write_file("/sys/class/leds/led:switch_0/brightness", lit ? "1" : "0");
		LOGINFO("torch: %s = %d\n", node, value);
		return;
	}
	LOGINFO("torch: no flash LED found\n");
	Note_Add("Фонарик: вспышка не найдена");
}

// ---------------------------------------------------------------- widget

namespace {

enum { MODE_LOCKED, MODE_SETUP, MODE_SHADE };
enum { STEP_OLD, STEP_TYPE, STEP_WARN, STEP_NEW, STEP_AGAIN };
enum { K_CHAR, K_SHIFT, K_BACK, K_OK, K_SPACE, K_SYMBOLS,
	K_PIN, K_PASSWORD, K_PATTERN, K_OFF, K_DURESS, K_DURESS_OFF, K_AGREE, K_CANCEL, K_CLEAR, K_CLOSE };
const int ROW_H = 116;

const char* LETTERS[2][4] = {
	{ "1234567890", "qwertyuiop", "asdfghjkl", "zxcvbnm" },
	{ "1234567890", "QWERTYUIOP", "ASDFGHJKL", "ZXCVBNM" },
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

size_t characters(const std::string& s)
{
	size_t n = 0;
	for (size_t p = 0; p < s.size(); p = next_char(s, p))
		n++;
	return n;
}

} // namespace

GUILock::GUILock(xml_node<>* node) : GUIObject(node)
{
	mFont = mBigFont = NULL;
	mMode = MODE_LOCKED;
	mStep = STEP_TYPE;
	mType = mNewType = LOCK_NONE;
	mShift = 0;
	mSymbols = mRedraw = mDrawing = mDuress = false;
	mPressed = -1;
	mTouchX = mTouchY = mStartY = 0;
	if (!node)
		return;
	xml_node<>* child = FindNode(node, "data");
	if (child && child->first_attribute("mode")) {
		std::string mode = child->first_attribute("mode")->value();
		mMode = mode == "setup" ? MODE_SETUP : mode == "shade" ? MODE_SHADE : MODE_LOCKED;
	}
	mFont = LoadAttrFont(FindNode(node, "font"), "resource");
	mBigFont = LoadAttrFont(FindNode(node, "bigfont"), "resource");
	xml_node<>* color = FindNode(node, "color");
	mTextColor = LoadAttrColor(color, "text", COLOR(255, 255, 255, 255));
	mBackColor = LoadAttrColor(color, "background", COLOR(0, 0, 0, 255));
	mKeyColor = LoadAttrColor(color, "key", COLOR(64, 64, 64, 255));
	mAccentColor = LoadAttrColor(color, "accent", COLOR(0, 144, 202, 255));
	LoadPlacement(FindNode(node, "placement"), &mRenderX, &mRenderY, &mRenderW, &mRenderH);
	SetActionPos(mRenderX, mRenderY, mRenderW, mRenderH);
}

void GUILock::SetPageFocus(int inFocus)
{
	if (!inFocus)
		return;
	mEntry.clear();
	mFirst.clear();
	mMessage.clear();
	mDrawing = mDuress = false;
	mPressed = -1;
	mShift = 0;
	mType = Lock_Type();
	mStep = mType == LOCK_NONE ? STEP_TYPE : STEP_OLD;
	mRedraw = true;
}

// what has to be typed at this moment
int GUILock::Kind() const
{
	if (mMode == MODE_SHADE || (mMode == MODE_SETUP && (mStep == STEP_TYPE || mStep == STEP_WARN)))
		return LOCK_NONE;
	return mMode == MODE_SETUP && mStep >= STEP_NEW ? mNewType : mType;
}

void GUILock::Submit()
{
	// before the delay and the count of wrong tries: it has to work at any moment
	if (mMode == MODE_LOCKED && !mEntry.empty() && Lock_Is_Duress(mEntry)) {
		mEntry.clear();
		Lock_Wipe();
		return;
	}
	if (mMode == MODE_LOCKED || mStep == STEP_OLD) {
		if (seconds_now() < blocked_until || mEntry.empty()) {
			if (Kind() == LOCK_PATTERN)
				mEntry.clear();
			return;
		}
		// counted before the check, so that pulling the battery does not give a free try
		int wrong = read_wrong() + 1;
		write_wrong(wrong);
		if (!Lock_Check(mEntry)) {
			mEntry.clear();
			mMessage = "Неверно";
			if (wait_after(wrong))
				blocked_until = seconds_now() + wait_after(wrong);
			return;
		}
		write_wrong(0);
		mEntry.clear();
		mMessage.clear();
		if (mMode == MODE_LOCKED)
			Lock_Open();
		else
			mStep = STEP_TYPE;
		return;
	}
	if (characters(mEntry) < 4) {
		mMessage = mNewType == LOCK_PATTERN ? "Соедините хотя бы 4 точки" : "Нужно хотя бы 4 знака";
		mEntry.clear();
		return;
	}
	if (mStep == STEP_NEW) {
		if (mDuress && Lock_Check(mEntry)) {
			mMessage = "Совпадает с обычным кодом";
			mEntry.clear();
			return;
		}
		mFirst = mEntry;
		mEntry.clear();
		mMessage.clear();
		mStep = STEP_AGAIN;
		return;
	}
	if (mEntry != mFirst) {
		mMessage = "Не совпадает, начните заново";
		mStep = STEP_NEW;
	} else if (mDuress) {
		mMessage = Lock_Set_Duress(mEntry) ? "Стирающий код задан" : "Не удалось записать на /cache";
		mDuress = false;
		mStep = STEP_TYPE;
	} else if (Lock_Set(mNewType, mEntry)) {
		mMessage = "Блокировка включена";
		mType = mNewType;
		mStep = STEP_TYPE;
	} else {
		mMessage = "Не удалось записать на /cache";
		mStep = STEP_TYPE;
	}
	mEntry.clear();
	mFirst.clear();
}

void GUILock::Press(const LockKey k)
{
	switch (k.code) {
	case K_CHAR: case K_SPACE:
		if (characters(mEntry) < 64)
			mEntry += k.code == K_SPACE ? " " : k.label;
		if (mShift == 1)
			mShift = 0;
		mMessage.clear();
		break;
	case K_BACK:
		if (!mEntry.empty()) {
			size_t p = mEntry.size() - 1;
			while (p > 0 && (mEntry[p] & 0xC0) == 0x80)
				p--;
			mEntry.erase(p);
		}
		break;
	case K_OK: Submit(); break;
	case K_SHIFT: mShift = (mShift + 1) % 3; break;
	case K_SYMBOLS: mSymbols = !mSymbols; break;
	case K_PIN: case K_PASSWORD: case K_PATTERN:
		mNewType = k.code == K_PIN ? LOCK_PIN : k.code == K_PASSWORD ? LOCK_PASSWORD : LOCK_PATTERN;
		mStep = STEP_NEW;
		mDuress = false;
		mEntry.clear();
		mMessage.clear();
		break;
	case K_DURESS:
		mStep = STEP_WARN;
		mMessage.clear();
		break;
	case K_AGREE:
		mDuress = true;
		mNewType = mType;
		mStep = STEP_NEW;
		mEntry.clear();
		break;
	case K_CANCEL: mStep = STEP_TYPE; break;
	case K_DURESS_OFF:
		mMessage = Lock_Set_Duress("") ? "Стирающий код убран" : "Не удалось записать на /cache";
		break;
	case K_OFF:
		if (Lock_Set(LOCK_NONE, "")) {
			mType = LOCK_NONE;
			mMessage = "Блокировка выключена";
		} else {
			mMessage = "Не удалось записать на /cache";
		}
		break;
	case K_CLEAR: Note_Clear(); break;
	case K_CLOSE: gui_changeOverlay(""); break;
	}
	mRedraw = true;
}

void GUILock::Button(int x, int y, int w, int h, int code, const std::string& label)
{
	mKeys.push_back({x, y, w, h, code, label});
}

void GUILock::BuildKeys()
{
	mKeys.clear();
	const int x0 = mRenderX, w = mRenderW, bottom = mRenderY + mRenderH;
	if (mMode == MODE_SHADE) {
		Button(x0 + 48, bottom - 170, w / 2 - 72, 130, K_CLEAR, "Очистить");
		Button(x0 + w / 2 + 24, bottom - 170, w / 2 - 72, 130, K_CLOSE, "Закрыть");
		return;
	}
	if (mMode == MODE_SETUP && mStep == STEP_TYPE) {
		const int top = mRenderY + 500;
		Button(x0 + 48, top, w - 96, 150, K_PIN, "ПИН-код");
		Button(x0 + 48, top + 180, w - 96, 150, K_PASSWORD, "Пароль");
		Button(x0 + 48, top + 360, w - 96, 150, K_PATTERN, "Графический ключ");
		if (mType != LOCK_NONE) {
			Button(x0 + 48, top + 540, w - 96, 150, K_OFF, "Выключить блокировку");
			if (Lock_Has_Duress())
				Button(x0 + 48, top + 720, w - 96, 150, K_DURESS_OFF, "Убрать стирающий код");
			else
				Button(x0 + 48, top + 720, w - 96, 150, K_DURESS, "Задать стирающий код");
		}
		return;
	}
	if (mMode == MODE_SETUP && mStep == STEP_WARN) {
		Button(x0 + 48, mRenderY + 900, w - 96, 150, K_AGREE, "Понимаю, задать");
		Button(x0 + 48, mRenderY + 1080, w - 96, 150, K_CANCEL, "Отмена");
		return;
	}
	if (Kind() == LOCK_PIN) {
		const char* labels[12] = { "1", "2", "3", "4", "5", "6", "7", "8", "9", "Стереть", "0", "Готово" };
		const int top = bottom - 4 * 190;
		for (int i = 0; i < 12; i++)
			Button(x0 + 90 + (i % 3) * 300, top + (i / 3) * 190, 300, 190,
					i == 9 ? K_BACK : i == 11 ? K_OK : K_CHAR, labels[i]);
	} else if (Kind() == LOCK_PASSWORD) {
		const int top = bottom - 5 * ROW_H;
		for (int row = 0; row < 4; row++) {
			std::string chars = mSymbols ? SYMBOLS[row] : LETTERS[mShift ? 1 : 0][row];
			std::vector<std::string> list;
			for (size_t p = 0; p < chars.size(); p = next_char(chars, p))
				list.push_back(chars.substr(p, next_char(chars, p) - p));
			int side = row == 3 ? w * 13 / 100 : 0;
			int inner = w - 2 * side, n = list.size();
			for (int i = 0; i < n; i++)
				Button(x0 + side + inner * i / n, top + row * ROW_H, inner * (i + 1) / n - inner * i / n, ROW_H, K_CHAR, list[i]);
			if (row == 3) {
				Button(x0, top + 3 * ROW_H, side, ROW_H, K_SHIFT, mShift == 2 ? "SHIFT" : "Shift");
				Button(x0 + w - side, top + 3 * ROW_H, side, ROW_H, K_BACK, "Del");
			}
		}
		const int y = top + 4 * ROW_H;
		Button(x0, y, w * 15 / 100, ROW_H, K_SYMBOLS, mSymbols ? "ABC" : "#+=");
		Button(x0 + w * 15 / 100, y, w * 57 / 100, ROW_H, K_SPACE, "пробел");
		Button(x0 + w * 72 / 100, y, w - w * 72 / 100, ROW_H, K_OK, "Готово");
	} else if (Kind() == LOCK_PATTERN && Keys_Active()) {
		Button(x0 + 90, bottom - 110, w - 180, 100, K_OK, "Готово");
	}
}

void GUILock::KeyTargets(std::vector<KeyTarget>& out)
{
	if (!isConditionTrue())
		return;
	BuildKeys();
	std::vector<KeyTarget> keys;
	for (size_t i = 0; i < mKeys.size(); i++) {
		const LockKey& k = mKeys[i];
		const int x = k.x, y = k.y, w = k.w, h = k.h;
		KeyTarget t;
		t.x = x;
		t.y = y;
		t.confirm = false;
		t.rect = [=](int& rx, int& ry, int& rw, int& rh) { rx = x; ry = y; rw = w; rh = h; return true; };
		t.press = [=]() {
			PageManager::NotifyTouch(TOUCH_START, x + w / 2, y + h / 2);
			PageManager::NotifyTouch(TOUCH_RELEASE, x + w / 2, y + h / 2);
		};
		out.push_back(t);
	}
	if (Kind() != LOCK_PATTERN || (mMode == MODE_SETUP && (mStep == STEP_TYPE || mStep == STEP_WARN)))
		return;
	for (int i = 0; i < 9; i++) {
		int cx, cy;
		Dot(i, cx, cy);
		KeyTarget t;
		t.x = cx - 75;
		t.y = cy - 75;
		t.confirm = false;
		t.rect = [=](int& x, int& y, int& w, int& h) { x = cx - 75; y = cy - 75; w = h = 150; return true; };
		t.press = [this, cx, cy]() {
			mMessage.clear();
			Trace(cx, cy);
			mRedraw = true;
		};
		out.push_back(t);
	}
}

// centre of pattern dot 0..8
void GUILock::Dot(int i, int& x, int& y) const
{
	const int step = 300;
	x = mRenderX + mRenderW / 2 + (i % 3 - 1) * step;
	y = mRenderY + mRenderH - 800 + (i / 3) * step;
}

void GUILock::Trace(int x, int y)
{
	for (int i = 0; i < 9; i++) {
		int cx, cy;
		Dot(i, cx, cy);
		if (abs(x - cx) < 90 && abs(y - cy) < 90 && mEntry.find((char)('1' + i)) == std::string::npos) {
			// a dot jumped over is part of the line
			if (!mEntry.empty()) {
				int last = mEntry.back() - '1';
				int col = last % 3 + i % 3, row = last / 3 + i / 3;
				int middle = row / 2 * 3 + col / 2;
				if (col % 2 == 0 && row % 2 == 0 && mEntry.find((char)('1' + middle)) == std::string::npos)
					mEntry += (char)('1' + middle);
			}
			mEntry += (char)('1' + i);
		}
	}
}

void GUILock::Text(int cx, int y, const std::string& s, FontResource* font, const COLOR& c, int max_w)
{
	if (!font || !font->GetResource() || s.empty())
		return;
	int w = twrpTruetype::gr_ttf_measureEx(s.c_str(), font->GetResource());
	gr_color(c.red, c.green, c.blue, c.alpha);
	gr_textEx_scaleW(cx - std::min(w, max_w) / 2, y, s.c_str(), font->GetResource(), max_w, TOP_LEFT, 0);
}

// a filled circle out of horizontal strips
static void circle(int cx, int cy, int r)
{
	for (int dy = -r; dy <= r; dy++) {
		int dx = 0;
		while ((dx + 1) * (dx + 1) + dy * dy <= r * r)
			dx++;
		gr_fill(cx - dx, cy + dy, 2 * dx + 1, 1);
	}
}

// running operation first, then what has happened
int GUILock::Notes(int y, size_t most)
{
	const int x = mRenderX + 48, w = mRenderW - 96;
	size_t shown = 0;
	if (DataManager::GetIntValue("tw_busy") != 0) {
		std::string title = DataManager::GetStrValue("tw_action_text1");
		if (title.empty())
			title = "Выполняется операция";
		int progress = std::max(0, std::min(100, DataManager::GetIntValue("ui_progress")));
		gr_color(mKeyColor.red, mKeyColor.green, mKeyColor.blue, 255);
		gr_fill(x, y, w, 130);
		Text(x + w / 2, y + 22, title + "  " + std::to_string(progress) + "%", mFont, mTextColor, w - 40);
		gr_color(mBackColor.red, mBackColor.green, mBackColor.blue, 255);
		gr_fill(x + 30, y + 92, w - 60, 12);
		gr_color(mAccentColor.red, mAccentColor.green, mAccentColor.blue, 255);
		gr_fill(x + 30, y + 92, (w - 60) * progress / 100, 12);
		y += 146;
	}
	for (const Note& n : Note_List()) {
		if (shown++ >= most)
			break;
		gr_color(mKeyColor.red, mKeyColor.green, mKeyColor.blue, 255);
		gr_fill(x, y, w, 90);
		gr_color(mAccentColor.red, mAccentColor.green, mAccentColor.blue, 255);
		gr_fill(x, y, 8, 90);
		Text(x + w / 2, y + 22, n.time + "   " + n.text, mFont, mTextColor, w - 40);
		y += 102;
	}
	return y;
}

std::string GUILock::State() const
{
	std::string s = DataManager::GetStrValue("tw_time") + "|" + DataManager::GetStrValue("tw_busy") + "|"
			+ DataManager::GetStrValue("ui_progress") + "|" + std::to_string(Note_List().size());
	if (!Note_List().empty())
		s += Note_List().front().time + Note_List().front().text;
	double left = blocked_until - seconds_now();
	if (left > 0)
		s += "|" + std::to_string((int)left);
	return s;
}

int GUILock::Render(void)
{
	if (!isConditionTrue())
		return 0;
	BuildKeys();
	mShown = State();
	const int middle = mRenderX + mRenderW / 2;
	gr_color(mBackColor.red, mBackColor.green, mBackColor.blue, 255);
	gr_fill(mRenderX, mRenderY, mRenderW, mRenderH);

	const int kind = Kind();
	if (mMode == MODE_LOCKED) {
		Text(middle, mRenderY + 70, DataManager::GetStrValue("tw_time"), mBigFont, mTextColor, mRenderW);
		// the pattern and the keypad are tall: fewer notifications above them
		Notes(mRenderY + 170, kind == LOCK_PASSWORD ? 3 : 2);
	} else if (mMode == MODE_SHADE) {
		Text(middle, mRenderY + 70, "Уведомления", mBigFont, mTextColor, mRenderW);
		int end = Notes(mRenderY + 180, 12);
		if (end == mRenderY + 180)
			Text(middle, mRenderY + 300, "Пока пусто", mFont, mTextColor, mRenderW);
	}

	if (mMode != MODE_SHADE) {
		if (mMode == MODE_SETUP && mStep == STEP_WARN) {
			Text(middle, mRenderY + 300, "Внимание", mBigFont, mAccentColor, mRenderW);
			Text(middle, mRenderY + 440, "Если ввести этот код на экране блокировки,", mFont, mTextColor, mRenderW - 40);
			Text(middle, mRenderY + 510, "все данные телефона будут стёрты.", mFont, mTextColor, mRenderW - 40);
			Text(middle, mRenderY + 580, "Вернуть их будет нельзя.", mFont, mTextColor, mRenderW - 40);
			Text(middle, mRenderY + 700, "Смена обычного кода убирает стирающий.", mFont, mTextColor, mRenderW - 40);
		}
		std::string title;
		if (mMode == MODE_SETUP && mStep == STEP_WARN)
			title = "";
		else if (mMode == MODE_SETUP && mStep == STEP_TYPE)
			title = "Чем защищать рекавери?";
		else if (mStep == STEP_AGAIN && mMode == MODE_SETUP)
			title = "Повторите";
		else if (mMode == MODE_SETUP && mStep == STEP_NEW && mDuress)
			title = "Новый стирающий код";
		else if (mMode == MODE_SETUP && mStep == STEP_NEW)
			title = kind == LOCK_PIN ? "Новый ПИН-код" : kind == LOCK_PASSWORD ? "Новый пароль" : "Новый графический ключ";
		else
			title = kind == LOCK_PIN ? "Введите ПИН-код" : kind == LOCK_PASSWORD ? "Введите пароль" : "Нарисуйте ключ";
		int y = mMode == MODE_SETUP ? mRenderY + 300 : mRenderY + mRenderH - (kind == LOCK_PASSWORD ? 920 : 1150);
		Text(middle, y, title, mBigFont, mTextColor, mRenderW);
		if (kind == LOCK_PIN || kind == LOCK_PASSWORD) {
			int n = std::min<size_t>(characters(mEntry), 24);
			gr_color(mAccentColor.red, mAccentColor.green, mAccentColor.blue, 255);
			for (int i = 0; i < n; i++)
				circle(middle + (2 * i - n + 1) * 20, y + 110, 12);
		}
		std::string message = mMessage;
		double left = blocked_until - seconds_now();
		if (left > 0 && (mMode == MODE_LOCKED || mStep == STEP_OLD))
			{
			char clock[16];
			int sec = (int)left + 1;
			snprintf(clock, sizeof(clock), "%d:%02d", sec / 60, sec % 60);
			message = "Подождите: " + std::string(clock);
		}
		Text(middle, y + 140, message, mFont, mAccentColor, mRenderW - 40);
	}

	if (kind == LOCK_PATTERN) {
		gr_color(mAccentColor.red, mAccentColor.green, mAccentColor.blue, 255);
		for (size_t i = 0; i < mEntry.size(); i++) {
			int x1, y1, x2, y2;
			Dot(mEntry[i] - '1', x1, y1);
			if (i + 1 < mEntry.size())
				Dot(mEntry[i + 1] - '1', x2, y2);
			else if (mDrawing)
				x2 = mTouchX, y2 = mTouchY;
			else
				break;
			int steps = std::max(1, std::max(abs(x2 - x1), abs(y2 - y1)) / 4);
			for (int s = 0; s <= steps; s++)
				gr_fill(x1 + (x2 - x1) * s / steps - 6, y1 + (y2 - y1) * s / steps - 6, 12, 12);
		}
		for (int i = 0; i < 9; i++) {
			int x, y;
			Dot(i, x, y);
			bool on = mEntry.find((char)('1' + i)) != std::string::npos;
			const COLOR& c = on ? mAccentColor : mTextColor;
			gr_color(c.red, c.green, c.blue, 255);
			circle(x, y, on ? 34 : 20);
		}
	}

	for (size_t i = 0; i < mKeys.size(); i++) {
		const LockKey& k = mKeys[i];
		bool lit = (int)i == mPressed || (k.code == K_SHIFT && mShift);
		const COLOR& c = lit ? mAccentColor : mKeyColor;
		gr_color(c.red, c.green, c.blue, 255);
		gr_fill(k.x + 4, k.y + 4, k.w - 8, k.h - 8);
		if (mFont && mFont->GetResource())
			Text(k.x + k.w / 2, k.y + (k.h - mFont->GetHeight()) / 2, k.label, mFont, mTextColor, k.w - 8);
	}
	mRedraw = false;
	return 0;
}

int GUILock::Update(void)
{
	if (!isConditionTrue())
		return 0;
	if (mMode == MODE_LOCKED)
		Lock_Tick();
	if (State() != mShown)
		mRedraw = true;
	return mRedraw ? 2 : 0;
}

int GUILock::NotifyTouch(TOUCH_STATE state, int x, int y)
{
	if (!isConditionTrue())
		return 0;
	const bool pattern = Kind() == LOCK_PATTERN;
	mTouchX = x;
	mTouchY = y;
	if (state == TOUCH_START) {
		BuildKeys();
		mPressed = -1;
		mStartY = y;
		for (size_t i = 0; i < mKeys.size(); i++) {
			const LockKey& k = mKeys[i];
			if (x >= k.x && x < k.x + k.w && y >= k.y && y < k.y + k.h) {
				mPressed = i;
				break;
			}
		}
		// drawn even during a wait: the wiping pattern has to work at any moment
		if (pattern && mPressed < 0) {
			mEntry.clear();
			mMessage.clear();
			Trace(x, y);
			mDrawing = !mEntry.empty();
		}
		mRedraw = true;
	} else if (state == TOUCH_DRAG && mDrawing) {
		Trace(x, y);
		mRedraw = true;
	} else if (state == TOUCH_RELEASE) {
		int key = mPressed;
		mPressed = -1;
		mRedraw = true;
		if (mDrawing) {
			mDrawing = false;
			Submit();
		} else if (mMode == MODE_SHADE && mStartY - y > 250) {
			gui_changeOverlay("");
		} else if (key >= 0 && key < (int)mKeys.size()) {
			const LockKey k = mKeys[key];
			if (x >= k.x && x < k.x + k.w && y >= k.y && y < k.y + k.h)
				Press(k);
		}
	}
	return 0;
}
