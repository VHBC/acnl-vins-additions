/* The tiny json reader of blob/items.c (flat objects; comments allowed after jstrip). */
#pragma once
const char *jfind(const char *j, const char *key);                 /* the value after "key": */
int jint(const char *j, const char *key, int def);                  /* number, "0x.." too */
int jbool(const char *j, const char *key, int def);
int jstr16(const char *j, const char *key, u16 *out, int max);       /* UTF-8 string -> UTF-16; length or -1 */
int jis(const char *j, const char *key, const char *val);
void jstrip(char *t);                                               /* drop // and block comments */
int streq(const char *p, const char *s);                             /* quoted string at p == s, any case */
int name_index(const char *p, const char *const *names, int n);
int jlist(const char *j, const char *key, void (*each)(const char *, void *), void *ctx);
int month_day(const char *p, u8 *md);                                /* "MM-DD" -> month, day */
int rom_list(const char *path, void (*each)(const char *, int), int max);
void *rom_read(const char *path, u32 *holder); void rom_free(u32 *holder);
