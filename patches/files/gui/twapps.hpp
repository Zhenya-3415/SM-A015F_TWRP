// Installed applications, read from an unlocked /data
#ifndef TW_TWAPPS_HPP
#define TW_TWAPPS_HPP
#include <string>
#include <vector>

struct App {
	std::string pkg, label, path;          // path: the folder or the apk
	bool system;
	long long installed;                   // milliseconds since 1970, 0: not known
	unsigned long long size;               // the apk and the data
	bool disabled;                         // switched off for the owner of the phone
};

enum { APPS_OK, APPS_LOCKED, APPS_UNREADABLE };

int Apps_Load(const std::string& language);
std::vector<App>& Apps_List();             // as shown: filtered and sorted
void Apps_View(int sort, bool system);     // sort: 0 name, 1 size, 2 install date
bool Apps_Removable(const App& a);
bool Apps_Save(const App& a, const std::string& folder, std::string& out);
bool Apps_Clear(const App& a);
bool Apps_Delete(const App& a);
// switches off or on; returns a STATE_ value of twstate.hpp
int Apps_Enable(const std::string& pkg, bool enable);
void Apps_Root(const std::string& prefix); // for tests on a computer
#endif
