// Recovery lock (PIN, password, pattern), notifications and the torch
#ifndef TW_TWLOCK_HPP
#define TW_TWLOCK_HPP
#include <string>
#include <vector>

enum { LOCK_NONE, LOCK_PIN, LOCK_PASSWORD, LOCK_PATTERN };

int Lock_Type();
bool Lock_Set(int type, const std::string& secret);      // LOCK_NONE removes the lock
bool Lock_Check(const std::string& secret);

// a second secret that destroys the data when it is typed on the lock screen
bool Lock_Set_Duress(const std::string& secret);        // empty removes it; a new lock removes it too
bool Lock_Has_Duress();
bool Lock_Is_Duress(const std::string& secret);
void Lock_Wipe();                                       // keys and /data, then power off

void Lock_Start();                        // when the GUI starts: ask if a lock is set
void Lock_ScreenOff();                    // shows the lock over the current page
void Lock_ScreenOn();                     // a second press of power right away takes it back
void Lock_Open();                         // the right secret was entered
bool Lock_Active();
void Lock_Tick();                         // closes USB once nothing is running

void Note_Add(const std::string& text);   // newest first
void Note_Operation(const std::string& operation, bool failed);
struct Note { std::string time, text; };
const std::vector<Note>& Note_List();
void Note_Clear();

void Torch_Toggle();
#endif
