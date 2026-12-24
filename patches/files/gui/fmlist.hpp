// File manager: model of the search tree and of the text editor
#ifndef TW_FMLIST_HPP
#define TW_FMLIST_HPP
#include <string>

void FmTree_Clear();
void FmTree_Add(int depth, const std::string& name, const std::string& path, bool dir);

bool FmText_Load(const std::string& path);      // false: not editable, see FmText_Error()
const std::string& FmText_Error();
bool FmText_Dirty();
bool FmText_Ready();
void FmText_Select(size_t line);                // fills tw_fm_line, tw_fm_line_no
void FmText_Apply(const std::string& text);
void FmText_Insert(const std::string& text);    // below the selected line
void FmText_Delete();
void FmText_Append();                           // new empty line at the end, selected
bool FmText_Save();
#endif
