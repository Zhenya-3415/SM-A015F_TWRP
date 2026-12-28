// Switching applications off and on: /data/system/users/0/package-restrictions.xml
#ifndef TW_TWSTATE_HPP
#define TW_TWSTATE_HPP
#include <set>
#include <string>

enum { STATE_OK, STATE_FAILED, STATE_UNKNOWN_FORMAT };

// "dir" is the folder of the user, /data/system/users/0
bool State_Read(const std::string& dir, std::set<std::string>& disabled);
int State_Set(const std::string& dir, const std::string& pkg, bool enable);
// without these the phone does not start properly, they are never switched off
bool State_Protected(const std::string& pkg);
#endif
