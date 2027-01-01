# Joyride

**Category:** Web

FundScope has two flags and three chained bugs: a `qs` object makes the MySQL token lookup return the admin session, an upload survives a failed token refresh, and lodash `defaultsDeep` prototype pollution turns the uploaded `.hook.js` into a required file that leaks `/flag.txt` in a 500 response.

## Files

- [Full writeup](writeup.md)
- [Flags](flag.txt)
- [solve.mjs](solve.mjs) — Node 22+ exploit for a fresh instance
- [server.js](server.js) — leaked `/app/server.js` used to confirm the chain
- [flag2.hook.js](flag2.hook.js) — hook uploaded in the accepted run
- [flag2-leak.json](flag2-leak.json) — raw 500 response with the second flag
