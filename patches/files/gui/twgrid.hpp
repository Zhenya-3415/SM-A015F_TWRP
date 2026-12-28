// Two columns of buttons stay even whatever is hidden: no holes, the columns differ
// by at most one button and the spare one is on the left
#ifndef TW_TWGRID_HPP
#define TW_TWGRID_HPP
#include <algorithm>
#include <set>
#include <utility>
#include <vector>

struct GridItem {
	int x, y;          // where the theme puts the button
	bool visible;
	int to_x, to_y;    // where it goes
};

inline void Grid_Layout(std::vector<GridItem>& items, int middle)
{
	std::set<std::pair<int, int> > places;
	std::set<int> rows;
	int left_x = -1, right_x = -1;
	for (GridItem& i : items) {
		i.to_x = i.x;
		i.to_y = i.y;
		places.insert(std::make_pair(i.x, i.y));
		rows.insert(i.y);
		(i.x < middle ? left_x : right_x) = i.x;
	}
	// two buttons stay where they are, and so does a page with one column only
	if (places.size() < 3 || left_x < 0 || right_x < 0)
		return;

	std::vector<GridItem*> column[2];
	for (GridItem& i : items)
		if (i.visible)
			column[i.x < middle ? 0 : 1].push_back(&i);
	for (std::vector<GridItem*>& c : column)
		std::stable_sort(c.begin(), c.end(), [](const GridItem* a, const GridItem* b) { return a->y < b->y; });
	// the lowest button of the longer column goes to the end of the other one
	while (column[0].size() > column[1].size() + 1) {
		column[1].push_back(column[0].back());
		column[0].pop_back();
	}
	while (column[1].size() > column[0].size()) {
		column[0].push_back(column[1].back());
		column[1].pop_back();
	}

	const std::vector<int> row(rows.begin(), rows.end());
	if (column[0].size() > row.size())
		return;
	// buttons at the bottom of the screen stay at the bottom
	const size_t first = row.front() >= 1300 ? row.size() - column[0].size() : 0;
	for (int c = 0; c < 2; c++)
		for (size_t n = 0; n < column[c].size(); n++) {
			column[c][n]->to_x = c ? right_x : left_x;
			column[c][n]->to_y = row[first + n];
		}
}
#endif
