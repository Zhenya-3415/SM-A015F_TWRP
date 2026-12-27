// Control with the hardware keys when the touch screen is broken:
// volume moves a frame, power presses, a long press of power goes back
#ifndef TW_TWKEYS_HPP
#define TW_TWKEYS_HPP
#include <functional>

struct KeyTarget {
	int x, y;                                                  // reading order
	std::function<void()> show;                                // scrolls it into view, may be empty
	std::function<bool(int&, int&, int&, int&)> rect;          // where the frame is drawn
	std::function<void()> press;
	bool confirm;                                              // has to be pressed twice
};

bool Keys_Event(int code, int value);   // true: the key is used up
bool Keys_Active();
void Keys_Off();                        // the screen was touched
bool Keys_Dirty();                      // the frame moved
void Keys_Draw();
#endif
