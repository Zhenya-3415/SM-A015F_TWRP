// File manager: model of the search tree and of the text editor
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
struct FmEntry { std::string name, path; bool dir, marked; unsigned long long size; };
void FmSel_Open(const std::string& dir);
const std::string& FmSel_Dir();
std::vector<FmEntry>& FmSel_Entries();
void FmSel_All(bool marked);
size_t FmSel_Count();
void FmSel_Keep();                             // the marked paths stay while another folder is chosen
const std::vector<std::string>& FmSel_Kept();

bool FmText_Load(const std::string& path);      // false: not editable, see FmText_Error()
const std::string& FmText_Error();
bool FmText_Dirty();
bool FmText_Ready();
std::vector<std::string>& FmText_Lines();      // edited in place by the editor
void FmText_Changed();
int FmText_Generation();                       // grows with every opened file
bool FmText_Save();
#endif
