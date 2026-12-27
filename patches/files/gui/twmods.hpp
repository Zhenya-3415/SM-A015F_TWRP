// Magisk and KernelSU modules, managed from recovery (both keep them in the same folder)
#ifndef TW_MODS_HPP
#define TW_MODS_HPP
#include <string>
#include <vector>

struct Module {
	std::string id, name, version, author, description;
	bool enabled, removing, update;      // update: a newer copy waits for the next boot
};

int Mods_Load();                             // the number of modules, -1 if /data/adb cannot be read
const std::vector<Module>& Mods_List();
bool Mods_Set_Enabled(size_t index, bool enabled);
bool Mods_Set_Remove(size_t index, bool remove); // Magisk/KernelSU remove it at the next boot
bool Mods_Delete(size_t index);              // at once, without the module's uninstall script
#endif
