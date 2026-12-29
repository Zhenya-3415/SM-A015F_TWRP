// Looks: the light and the accent theme, themes and fonts from the "custom" folder
#include <sys/wait.h>
#include <fcntl.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <algorithm>

#include "twlook.hpp"

namespace {

struct Rgb { int r, g, b; };

LookColors look = { LOOK_DARK, "#FFB020", "", "", "" };
bool active = false;
Rgb base, accent, ground[256];     // ground: what a grey of this brightness becomes
int ground_upto = 0;               // greys up to this brightness are replaced

int luma(int r, int g, int b) { return (r * 30 + g * 59 + b * 11) / 100; }

int hue(int r, int g, int b)
{
	const int hi = std::max({ r, g, b }), lo = std::min({ r, g, b });
	if (hi == lo)
		return -1000;
	int h = hi == r ? 60 * (g - b) / (hi - lo) : hi == g ? 120 + 60 * (b - r) / (hi - lo)
			: 240 + 60 * (r - g) / (hi - lo);
	return h < 0 ? h + 360 : h;
}

Rgb mix(const Rgb& a, const Rgb& b, int part, int whole)
{
	return { a.r + (b.r - a.r) * part / whole, a.g + (b.g - a.g) * part / whole,
		 a.b + (b.b - a.b) * part / whole };
}

Rgb rgb_of(const std::string& text, const Rgb& other)
{
	unsigned char c[3];
	return Look_Color(text, c) ? Rgb{ c[0], c[1], c[2] } : other;
}

// a curve through the points, straight between them
struct Point { int at; Rgb color; };

void curve(const Point* points, int n)
{
	for (int y = 0; y < 256; y++) {
		int i = 0;
		while (i + 2 < n && y > points[i + 1].at)
			i++;
		const Point& a = points[i];
		const Point& b = points[i + 1];
		const int part = std::min(std::max(y - a.at, 0), b.at - a.at);
		ground[y] = mix(a.color, b.color, part, b.at - a.at);
	}
}

Rgb grey(int v) { return { v, v, v }; }

int run(const std::string& zip, const std::string& entry, int to, std::string* out, size_t limit)
{
	int ends[2];
	if (pipe(ends) != 0)
		return -1;
	pid_t pid = fork();
	if (pid == 0) {
		close(ends[0]);
		if (dup2(ends[1], 1) != 1)
			_exit(126);
		execlp("unzip", "unzip", "-p", zip.c_str(), entry.c_str(), (char*)NULL);
		_exit(127);
	}
	close(ends[1]);
	char buf[65536];
	ssize_t n;
	size_t total = 0;
	bool ok = pid > 0;
	while ((n = read(ends[0], buf, sizeof(buf))) > 0) {
		total += n;
		if (total > limit) {
			ok = false;
			break;
		}
		if (out)
			out->append(buf, n);
		else if (write(to, buf, n) != n)
			ok = false;
	}
	close(ends[0]);
	int status = 0;
	if (pid <= 0 || waitpid(pid, &status, 0) != pid || !WIFEXITED(status) || WEXITSTATUS(status) != 0)
		ok = false;
	return ok && total ? 0 : -1;
}

} // namespace

bool Look_Color(const std::string& text, unsigned char rgb[3])
{
	if (text.size() != 7 || text[0] != '#' || text.find_first_not_of("0123456789abcdefABCDEF", 1) != std::string::npos)
		return false;
	const unsigned long v = strtoul(text.c_str() + 1, NULL, 16);
	rgb[0] = v >> 16;
	rgb[1] = v >> 8;
	rgb[2] = v;
	return true;
}

void Look_Setup(const LookColors& colors)
{
	look = colors;
	base = rgb_of(look.base, { 255, 176, 32 });
	accent = rgb_of(look.accent, base);
	const bool recolor = accent.r != base.r || accent.g != base.g || accent.b != base.b;
	// the two greys of the dark theme: the ground (#0E0F11) and a card (#191B1F)
	const int low = 14, card = 26;
	Rgb g = { 14, 15, 17 }, c = { 25, 27, 31 };
	ground_upto = 0;
	if (look.mode == LOOK_WHITE) {
		g = rgb_of(look.background, { 236, 238, 242 });
		c = rgb_of(look.card, { 255, 255, 255 });
		const Point p[] = { { 0, mix(g, grey(0), 1, 16) }, { low, g }, { card, c }, { 46, grey(214) },
				    { 70, grey(188) }, { 120, grey(132) }, { 167, grey(92) }, { 255, grey(22) } };
		curve(p, 8);
		ground_upto = 255;
	} else if (look.mode == LOOK_ACCENT || !look.background.empty() || !look.card.empty()) {
		if (look.mode == LOOK_ACCENT) {
			// no grey in the mix: a tinted grey looks faded, black with the colour stays clean
			// a soft ground, not pure black; the cards are the colour lifted by the same step
			g = { 20, 20, 22 };
			const Rgb tint = mix(grey(0), accent, 17, 100);
			c = { tint.r + 12, tint.g + 12, tint.b + 12 };
		}
		g = rgb_of(look.background, g);
		c = rgb_of(look.card, c);
		const Rgb line = look.mode == LOOK_ACCENT ? mix(g, accent, 34, 100) : Rgb{ 46, 49, 56 };
		const Point p[] = { { 0, mix(g, grey(0), 1, 2) }, { low, g }, { card, c }, { 46, line },
				    { 70, mix(line, grey(70), 1, 2) }, { 100, grey(100) } };
		curve(p, 6);
		ground_upto = 70;
	}
	active = recolor || ground_upto > 0;
}

void Look_Map(unsigned char* r, unsigned char* g, unsigned char* b)
{
	if (!active)
		return;
	const int hi = std::max({ *r, *g, *b }), lo = std::min({ *r, *g, *b });
	const int y = luma(*r, *g, *b);
	Rgb out;
	const int off = abs(hue(*r, *g, *b) - hue(base.r, base.g, base.b));
	if (hi - lo >= 40 && (off <= 16 || off >= 344)) {
		// the accent, also faded into the ground at the edges
		const int top = std::max({ base.r, base.g, base.b });
		const int part = std::min(std::max(hi - 15, 0), top - 15);
		const Rgb under = ground_upto >= 15 ? ground[15] : Rgb{ 14, 15, 17 };
		out = mix(under, accent, part, top - 15);
	} else if (hi - lo < 40 && ground_upto && y <= ground_upto) {
		out = ground[y];
	} else {
		return;
	}
	*r = out.r;
	*g = out.g;
	*b = out.b;
}

std::map<std::string, std::string> Info_Parse(const std::string& text)
{
	std::map<std::string, std::string> out;
	size_t from = 0;
	while (from < text.size()) {
		size_t to = text.find('\n', from);
		if (to == std::string::npos)
			to = text.size();
		std::string line = text.substr(from, to - from);
		from = to + 1;
		// Notepad writes a byte order mark and Windows line ends
		if (line.compare(0, 3, "\xef\xbb\xbf") == 0)
			line.erase(0, 3);
		while (!line.empty() && (line.back() == '\r' || line.back() == ' ' || line.back() == '\t'))
			line.pop_back();
		const size_t eq = line.find('=');
		if (line.empty() || line[0] == '#' || eq == std::string::npos)
			continue;
		std::string key = line.substr(0, eq), value = line.substr(eq + 1);
		while (!key.empty() && key.back() == ' ')
			key.pop_back();
		while (!value.empty() && value[0] == ' ')
			value.erase(0, 1);
		// "%" would be read as a variable of the theme
		std::replace(value.begin(), value.end(), '%', ' ');
		std::replace(value.begin(), value.end(), '{', '(');
		out[key] = value.substr(0, 200);
	}
	return out;
}

bool Theme_From_Info(const std::map<std::string, std::string>& info, UserTheme& out)
{
	auto get = [&](const char* key) {
		auto it = info.find(key);
		return it == info.end() ? std::string() : it->second;
	};
	const std::string mode = get("mode");
	out.mode = mode == "white" ? LOOK_WHITE : mode == "accent" ? LOOK_ACCENT : LOOK_DARK;
	out.accent = get("accent");
	out.background = get("background");
	out.card = get("card");
	unsigned char c[3];
	for (const std::string* v : { &out.accent, &out.background, &out.card })
		if (!v->empty() && !Look_Color(*v, c))
			return false;
	// the text must stay readable: a dark theme cannot have a light ground and the other way round
	for (const std::string* v : { &out.background, &out.card })
		if (!v->empty()) {
			Look_Color(*v, c);
			const int y = luma(c[0], c[1], c[2]);
			if (out.mode == LOOK_WHITE ? y < 170 : y > 100)
				return false;
		}
	return (mode.empty() || mode == "dark" || mode == "white" || mode == "accent") && !out.accent.empty();
}

std::string Theme_To_Setting(const UserTheme& t)
{
	return std::to_string(t.mode) + ";" + t.accent + ";" + t.background + ";" + t.card;
}

bool Theme_From_Setting(const std::string& value, UserTheme& out)
{
	std::string part[4];
	size_t from = 0;
	for (int i = 0; i < 4; i++) {
		const size_t to = i < 3 ? value.find(';', from) : value.size();
		if (to == std::string::npos)
			return false;
		part[i] = value.substr(from, to - from);
		from = to + 1;
	}
	out = { atoi(part[0].c_str()), part[1], part[2], part[3] };
	unsigned char c[3];
	return Look_Color(out.accent, c);
}

bool Zip_Read(const std::string& zip, const std::string& entry, std::string& out, size_t limit)
{
	out.clear();
	return run(zip, entry, -1, &out, limit) == 0;
}

bool Zip_Extract(const std::string& zip, const std::string& entry, const std::string& to)
{
	const std::string part = to + ".part";
	unlink(part.c_str());
	int fd = open(part.c_str(), O_WRONLY | O_CREAT | O_EXCL | O_CLOEXEC, 0644);
	if (fd < 0)
		return false;
	bool ok = run(zip, entry, fd, NULL, 32 << 20) == 0;
	ok = close(fd) == 0 && ok;
	ok = ok && rename(part.c_str(), to.c_str()) == 0;
	if (!ok)
		unlink(part.c_str());
	return ok;
}
