/* musl has no REG_STARTEND (search only between pmatch[0].rm_so and rm_eo), nano needs it */
#include <regex.h>
#include <stdlib.h>
#include <string.h>
#ifndef REG_STARTEND
#define REG_STARTEND 0x1000
static inline int nano_regexec(const regex_t *re, const char *text, size_t n, regmatch_t *m, int flags)
{
	if (!(flags & REG_STARTEND))
		return regexec(re, text, n, m, flags);
	regoff_t from = m[0].rm_so, to = m[0].rm_eo;
	regmatch_t one;
	char *part = strndup(text + from, to - from);
	if (part == NULL)
		return REG_NOMATCH;
	flags &= ~REG_STARTEND;
	if (from > 0 && text[from - 1] != '\n')
		flags |= REG_NOTBOL;
	int result = regexec(re, part, n ? n : 1, n ? m : &one, flags);
	free(part);
	for (size_t i = 0; result == 0 && i < n; i++)
		if (m[i].rm_so >= 0) {
			m[i].rm_so += from;
			m[i].rm_eo += from;
		}
	return result;
}
#define regexec nano_regexec
#endif
