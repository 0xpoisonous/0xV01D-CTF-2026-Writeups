# Session Hijack of All Trades

**Category:** Web

FieldForge's generic `session_set` AJAX handler lets a low-privileged user set `permissions,51=rw` and open the Reports module. Its intervention-type filter is SQL-injectable; a numeric UNION extracts the flag from `app_config`.

## Files

- [Full writeup](writeup.md)
- [Flag](flag.txt)
- [solve.py](solve.py)
