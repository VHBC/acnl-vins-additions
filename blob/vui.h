/* The mod's own menu box (blob/vui.c): pages of rows under a title. */
#ifndef VUI_H
#define VUI_H

typedef struct vui_page {
    const char *title;                               /* the title row (ASCII), unless title_fn gives one */
    void (*title_fn)(u16 *out, int cap);
    int (*count)(void);                              /* rows (asked again after every choice) */
    void (*label)(int i, u16 *out, int cap);         /* row i's text, UTF-16 */
    int (*choose)(int i);                            /* A or a second tap on row i: VUI_STAY / VUI_BACK / VUI_CLOSE */
    void (*leave)(void);                             /* optional: the page is left (B, or VUI_BACK) */
    /* optional extras */
    void (*value)(int i, u16 *out, int cap);         /* row i's value column (right-aligned) */
    int (*adjust)(int i, int dir);                   /* Left / Right (dir -1 / +1) on row i: 1 = changed it (else the
                                                        keys page through the list) */
    int (*enabled)(int i);                           /* 0: row i greyed out, not choosable */
    const struct vui_page *const *tabs;              /* a page of tabs: these pages (their titles name the tabs), */
    int ntabs;                                       /* switched with L / R or a tap; up to 4 */
} vui_page_t;
enum { VUI_STAY, VUI_BACK, VUI_CLOSE };

int  vui_open_page(const vui_page_t *p, int start);  /* show p (a new stack); 0 when the box isn't ready */
void vui_push(const vui_page_t *p, int start);       /* from choose(): go one page deeper (B comes back) */
void vui_status(const char *s);                      /* flash a line in the title row (about 2 s) */
int  vui_is_open(void);
int  vui_row(void);                                  /* the cursor's row */
void vui_put(u16 *out, int cap, const char *s);      /* ASCII -> UTF-16 */
void vui_cat(u16 *out, int cap, const char *s);      /* ... appended */
void vui_cat_n(u16 *out, int cap, int n);            /* a number, appended */

#endif
