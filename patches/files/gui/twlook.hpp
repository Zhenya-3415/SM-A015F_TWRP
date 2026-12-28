// Looks: the light and the accent theme, themes and fonts from the "custom" folder
#ifndef TW_TWLOOK_HPP
#define TW_TWLOOK_HPP
#include <map>
#include <string>

enum { LOOK_DARK, LOOK_WHITE, LOOK_ACCENT };

struct LookColors {
	int mode;
	std::string base;        // the accent the pictures were drawn with, "#rrggbb"
	std::string accent;      // the wanted accent, "" keeps the base one
	std::string background;  // "" keeps what the mode gives
	std::string card;
};
void Look_Setup(const LookColors& colors);
// every colour that is drawn goes through this, in pictures as well
void Look_Map(unsigned char* r, unsigned char* g, unsigned char* b);
bool Look_Color(const std::string& text, unsigned char rgb[3]);   // "#rrggbb"

// "key=value" lines of info.txt
std::map<std::string, std::string> Info_Parse(const std::string& text);

// what a theme archive asks for; kept in one setting
struct UserTheme { int mode; std::string accent, background, card; };
bool Theme_From_Info(const std::map<std::string, std::string>& info, UserTheme& out);
std::string Theme_To_Setting(const UserTheme& t);
bool Theme_From_Setting(const std::string& value, UserTheme& out);

// one file of a zip archive, through unzip; no shell
bool Zip_Read(const std::string& zip, const std::string& entry, std::string& out, size_t limit);
bool Zip_Extract(const std::string& zip, const std::string& entry, const std::string& to);
#endif
