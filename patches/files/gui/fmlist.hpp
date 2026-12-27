// File manager: model of the search tree and of marked files
#ifndef TW_FMLIST_HPP
#define TW_FMLIST_HPP
#include <string>
#include <vector>

void FmTree_Clear();
void FmTree_Add(int depth, const std::string& name, const std::string& path, bool dir,
		unsigned long long size = 0);
void FmTree_Sort();                            // folders first, then files, heaviest first
void FmTree_Count(int& dirs, int& files);

// several files at once: the entries of one folder with their marks
struct FmEntry { std::string name, path; bool dir, marked; unsigned long long size; long long time; };
void FmSel_Open(const std::string& dir);
const std::string& FmSel_Dir();
std::vector<FmEntry>& FmSel_Entries();
void FmSel_All(bool marked);
size_t FmSel_Count();
void FmSel_Keep();                             // the marked paths stay while another folder is chosen
const std::vector<std::string>& FmSel_Kept();

// opens the file in nano on the terminal page; "back" returns to the given page
void FmList_Changed(bool top = false);          // redraw, or also scroll back to the top
void Fm_Nano(const std::string& path, const std::string& back);

// sorting of the file manager
std::string Fm_Size_Text(unsigned long long bytes);
// everything inside a folder; "left" bounds the work of one listing
unsigned long long Fm_Dir_Size(const std::string& path, long& left);
std::string Fm_Ext(const std::string& name);   // lower case, empty without one
void Fm_App_Tap(size_t index);                 // a row of the application list
#endif
