'use strict';

// FundScope — Brightwater Analytics portfolio console.
// NOTE (author): this app is deliberately vulnerable. Three planted flaws:
//   flaw 1 — session token used as-is in a SQL `?` placeholder (object => bypass)
//   flaw 2 — upload saved before a refresh that returns early, so cleanup never runs
//   flaw 3 — socket `subscribe` merges attacker JSON with lodash defaultsDeep
//            (CVE-2019-10744), and Db.query requires() a path built from a
//            prototype-pollutable property.

const path = require('path');
const fs = require('fs');
const http = require('http');
const express = require('express');
const fileUpload = require('express-fileupload');
const mysql = require('mysql');
const _ = require('lodash');
const { Server } = require('socket.io');

const APP_ROOT = '/app';
const HOOKS_DIR = path.join(APP_ROOT, 'sql', 'hooks');
const UPLOAD_DIR = path.join(APP_ROOT, '.tmp', 'uploads');
fs.mkdirSync(UPLOAD_DIR, { recursive: true });

const pool = mysql.createPool({
  connectionLimit: 10,
  host: process.env.DB_HOST || 'db',
  port: Number(process.env.DB_PORT || 3306),
  user: process.env.DB_USER || 'fundscope',
  password: process.env.DB_PASSWORD,
  database: process.env.DB_NAME || 'fundscope',
});

// ---- The one database helper every query goes through (the gadget) ---------
const Db = {
  query(sql, params, opts) {
    opts = opts || {};
    // A per-tenant hook is loaded before the query runs. `opts.tenant` is read
    // off a plain object, so a polluted Object.prototype.tenant flows in here
    // for every caller that does not pass its own opts.
    if (opts.tenant) {
      require(path.resolve(HOOKS_DIR, opts.tenant + '.hook.js'));
    }
    return new Promise((resolve, reject) => {
      pool.query(sql, params, (err, rows) => {
        if (err) return reject(err);
        resolve(rows);
      });
    });
  },
};

const app = express();
// Express 4 defaults to the extended ("qs") query parser, so apiToken[token]=1
// parses into an object. Make it explicit so the lab is not stack-dependent.
app.set('query parser', 'extended');
app.set('x-powered-by', false);
app.use(express.json());
app.use(express.urlencoded({ extended: true }));
app.use(fileUpload());

// ---- Client bundle ---------------------------------------------------------
const ASSET_V = Date.now();
app.get('/assets/app.js', (req, res) => {
  res.type('application/javascript');
  res.set('Cache-Control', 'no-store');
  res.sendFile(path.join(APP_ROOT, 'public', 'app.js'));
});

app.get('/assets/stay-cool.png', (req, res) => {
  res.type('image/png');
  res.sendFile(path.join(APP_ROOT, 'public', 'stay-cool.png'));
});

app.get('/', (req, res) => {
  res.set('Cache-Control', 'no-store');
  res.type('html').send(`<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>FundScope — Brightwater Analytics</title>
<script src="/socket.io/socket.io.js"></script>
<script src="/assets/app.js?v=${ASSET_V}" defer></script>
<style>
*{box-sizing:border-box;margin:0}
:root{
  --bg:#0d0f14;--panel:#14171f;--panel2:#1b1f29;--line:#272c38;
  --text:#ece9e3;--muted:#8b8f9c;--faint:#565b68;
  --accent:#e0a526;--accent2:#f0c15a;--accentbg:rgba(224,165,38,.12);
  --pos:#3fb97f;--neg:#e5604d;
  --sans:'Inter',system-ui,-apple-system,sans-serif;
  --disp:'Space Grotesk',var(--sans);
  --mono:'IBM Plex Mono',ui-monospace,monospace}
html,body{height:100%}
body{background:var(--bg);color:var(--text);font-family:var(--sans);font-size:14px;line-height:1.5;-webkit-font-smoothing:antialiased}
:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
.mk{display:grid;place-items:center;border-radius:9px;
  background:linear-gradient(135deg,var(--accent),#b97e12);box-shadow:0 2px 12px rgba(224,165,38,.22)}
.mk svg{fill:none;stroke:#1a1205;stroke-width:2.3;stroke-linecap:round;stroke-linejoin:round}
.wm{font-family:var(--disp);font-weight:700;letter-spacing:-.02em;color:var(--text)}
.brand{display:flex;align-items:center;gap:12px}
.brand .mk{width:40px;height:40px}.brand .mk svg{width:21px;height:21px}
.brand .wm{font-size:20px}

/* login */
#login{display:flex;min-height:100vh}
#login[hidden]{display:none}
.lp{flex:0 0 440px;display:flex;flex-direction:column;justify-content:space-between;
  padding:56px 52px;background:radial-gradient(130% 100% at 0 0,#1a1e28,#0d0f14 62%);
  border-right:1px solid var(--line)}
.lp .hero{max-width:28ch}
.lp h1{font-family:var(--disp);font-weight:600;font-size:34px;line-height:1.14;
  letter-spacing:-.02em;margin-bottom:16px}
.lp .hero p{color:var(--muted);font-size:15px;line-height:1.6}
.metrics{display:flex;gap:40px;border-top:1px solid var(--line);padding-top:24px}
.metric .v{font-family:var(--mono);font-size:23px;font-weight:500;font-variant-numeric:tabular-nums}
.metric .k{font-size:12px;color:var(--faint);margin-top:5px;max-width:14ch}
.rp{flex:1;display:grid;place-items:center;padding:40px}
.card{width:100%;max-width:360px}
.card h2{font-family:var(--disp);font-size:23px;font-weight:600;margin-bottom:6px}
.card>p{color:var(--muted);margin-bottom:26px}
label{display:block;font-size:13px;color:var(--muted);margin-bottom:6px}
input{width:100%;background:#0a0c10;border:1px solid var(--line);border-radius:9px;color:var(--text);
  padding:11px 13px;font:inherit;font-size:14.5px;margin-bottom:16px;outline:none;
  transition:border-color .15s,box-shadow .15s}
input:focus{border-color:var(--accent);box-shadow:0 0 0 3px var(--accentbg)}
input::placeholder{color:var(--faint)}
.btn{width:100%;padding:12px;border:0;border-radius:9px;font:inherit;font-weight:600;font-size:14.5px;
  background:linear-gradient(135deg,var(--accent),#c98f16);color:#1a1205;cursor:pointer;transition:filter .15s}
.btn:hover{filter:brightness(1.07)}
.ft{text-align:center;margin-top:24px;font-size:12px;color:var(--faint)}

/* console shell */
#dash{display:none;grid-template-columns:232px 1fr;min-height:100vh}
#dash.on{display:grid}
.side{background:#0a0c10;border-right:1px solid var(--line);display:flex;flex-direction:column;padding:22px 16px;gap:28px}
.side .brand{padding:0 8px}.side .brand .wm{font-size:18px}
.nav{display:flex;flex-direction:column;gap:2px}
.nav a{display:flex;align-items:center;gap:11px;padding:9px 12px;border-radius:8px;
  color:var(--muted);font-weight:500;font-size:13.5px;text-decoration:none}
.nav a.cur{background:var(--accentbg);color:var(--accent2)}
.nav a:hover:not(.cur){background:var(--panel);color:var(--text)}
.nav svg{width:17px;height:17px;fill:none;stroke:currentColor;stroke-width:1.8}
.side .foot{margin-top:auto;font-size:12px;color:var(--faint);padding:0 8px;line-height:1.6}
.main{display:flex;flex-direction:column;min-width:0}
.top{display:flex;align-items:center;gap:18px;padding:18px 28px;border-bottom:1px solid var(--line)}
.top h2{font-family:var(--disp);font-size:18px;font-weight:600;letter-spacing:-.01em}
.top .sub{color:var(--faint);font-size:12.5px;margin-top:2px}
.live{margin-left:auto;display:flex;align-items:center;gap:8px;font-size:12.5px;color:var(--muted);
  padding:6px 12px;border:1px solid var(--line);border-radius:999px;background:var(--panel)}
.dot{width:7px;height:7px;border-radius:50%;background:var(--pos);animation:pulse 2.4s infinite}
@keyframes pulse{0%{box-shadow:0 0 0 0 rgba(63,185,127,.5)}70%{box-shadow:0 0 0 7px rgba(63,185,127,0)}100%{box-shadow:0 0 0 0 rgba(63,185,127,0)}}
.acct{display:flex;align-items:center;gap:10px;font-size:13px;color:var(--muted)}
.av{width:30px;height:30px;border-radius:50%;background:var(--panel2);border:1px solid var(--line);
  display:grid;place-items:center;font-family:var(--mono);font-size:12px;color:var(--accent2)}
.body{padding:24px 28px;display:flex;flex-direction:column;gap:22px;overflow:auto}
.kpis{display:grid;grid-template-columns:repeat(4,1fr);gap:14px}
.kpi{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:16px 18px}
.kpi .k{font-size:12.5px;color:var(--muted)}
.kpi .v{font-family:var(--mono);font-size:26px;font-weight:500;letter-spacing:-.01em;
  margin-top:8px;font-variant-numeric:tabular-nums}
.kpi .d{font-size:12.5px;margin-top:6px;color:var(--faint);font-family:var(--mono)}
.kpi .d.up{color:var(--pos)}.kpi .d.down{color:var(--neg)}
.cols{display:grid;grid-template-columns:1fr 340px;gap:22px;align-items:start}
.rail{display:flex;flex-direction:column;gap:22px}
.panel{background:var(--panel);border:1px solid var(--line);border-radius:12px;overflow:hidden}
.panel>h3{font-family:var(--disp);font-size:14px;font-weight:600;padding:15px 18px;
  border-bottom:1px solid var(--line);display:flex;align-items:center;gap:8px}
.panel>h3 .c{margin-left:auto;font-family:var(--mono);font-size:12px;color:var(--faint);font-weight:400}
table{width:100%;border-collapse:collapse;font-size:13.5px}
thead th{text-align:left;padding:10px 18px;font-size:12px;font-weight:500;color:var(--faint);
  border-bottom:1px solid var(--line)}
th.num,td.num{text-align:right;font-family:var(--mono);font-variant-numeric:tabular-nums}
tbody td{padding:11px 18px;border-bottom:1px solid rgba(39,44,56,.55);color:var(--text)}
tbody tr:last-child td{border-bottom:none}
tbody tr:hover td{background:var(--panel2)}
td .sym{font-family:var(--mono);font-weight:500;color:var(--accent2)}
td.mut,.mut{color:var(--muted)}
.badge{display:inline-flex;align-items:center;gap:6px;font-size:12px;padding:3px 10px;
  border-radius:999px;border:1px solid var(--line);text-transform:capitalize}
.badge::before{content:"";width:6px;height:6px;border-radius:50%;background:currentColor}
.badge.done{color:var(--pos)}.badge.running{color:var(--accent2)}.badge.queued{color:var(--muted)}
tbody:empty::after{content:"No records yet";display:block;padding:18px;color:var(--faint)}
#flagview{display:none}
#dash[data-view="flag"] #flagview{display:block}
#dash[data-view="flag"] .kpis,#dash[data-view="flag"] .cols{display:none}
#dash[data-view="holdings"] .kpis,#dash[data-view="jobs"] .kpis,#dash[data-view="models"] .kpis{display:none}
#dash[data-view="holdings"] .cols,#dash[data-view="jobs"] .cols,#dash[data-view="models"] .cols{grid-template-columns:1fr}
#dash[data-view="holdings"] .rail{display:none}
#dash[data-view="jobs"] #panel-holdings,#dash[data-view="models"] #panel-holdings{display:none}
#dash[data-view="jobs"] #panel-models{display:none}
#dash[data-view="models"] #panel-jobs{display:none}
.memewrap{display:flex;flex-direction:column;align-items:center;gap:18px;padding:30px 0}
.meme{max-width:min(560px,90%);width:100%;height:auto;border-radius:14px;
  border:1px solid var(--line);box-shadow:0 18px 50px rgba(0,0,0,.45)}
@media(prefers-reduced-motion:reduce){*{animation:none!important}}
@media(max-width:1040px){#dash.on{grid-template-columns:1fr}.side{display:none}
  .cols{grid-template-columns:1fr}.kpis{grid-template-columns:repeat(2,1fr)}}
@media(max-width:820px){#login{flex-direction:column}.lp{flex:none;padding:36px 28px}}
</style>
</head>
<body>
<div id="login">
  <aside class="lp">
    <div class="brand">
      <span class="mk"><svg viewBox="0 0 24 24"><polyline points="3 16 9 10 13 14 21 6"/><polyline points="15 6 21 6 21 12"/></svg></span>
      <span class="wm">FundScope</span>
    </div>
    <div class="hero">
      <h1>Your portfolio, as the market moves it.</h1>
      <p>Positions, risk models and overnight jobs for Brightwater Analytics — one console, always current.</p>
    </div>
    <div class="metrics">
      <div class="metric"><div class="v">$4.2B</div><div class="k">Assets under management</div></div>
      <div class="metric"><div class="v">2,418</div><div class="k">Instruments tracked</div></div>
      <div class="metric"><div class="v">99.97%</div><div class="k">Session uptime</div></div>
    </div>
  </aside>
  <main class="rp">
    <div class="card">
      <h2>Sign in</h2>
      <p>Access your portfolio console.</p>
      <form autocomplete="off">
        <label for="em">Work email</label>
        <input id="em" type="email" placeholder="analyst@brightwater.com">
        <label for="pw">Password</label>
        <input id="pw" type="password" placeholder="Enter your password">
        <button class="btn" type="button">Sign in</button>
      </form>
      <div class="ft">Confidential. Brightwater Analytics internal system.</div>
    </div>
  </main>
</div>
<div id="dash" data-view="overview">
  <aside class="side">
    <div class="brand">
      <span class="mk"><svg viewBox="0 0 24 24"><polyline points="3 16 9 10 13 14 21 6"/><polyline points="15 6 21 6 21 12"/></svg></span>
      <span class="wm">FundScope</span>
    </div>
    <nav class="nav">
      <a id="nav-overview" class="cur" href="#"><svg viewBox="0 0 24 24"><rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/></svg>Overview</a>
      <a id="nav-holdings" href="#"><svg viewBox="0 0 24 24"><path d="M12 3 3 8l9 5 9-5-9-5Z"/><path d="M3 16l9 5 9-5"/></svg>Holdings</a>
      <a id="nav-jobs" href="#"><svg viewBox="0 0 24 24"><path d="M3 12h4l2 6 4-14 2 8h6"/></svg>Jobs</a>
      <a id="nav-models" href="#"><svg viewBox="0 0 24 24"><path d="M12 3 3 7.5v9L12 21l9-4.5v-9L12 3Z"/><path d="M3 7.5 12 12l9-4.5"/><path d="M12 12v9"/></svg>Models</a>
      <a id="nav-flag" href="#"><svg viewBox="0 0 24 24"><path d="M5 21V4"/><path d="M5 4h11l-2 4 2 4H5"/></svg>Flag</a>
    </nav>
    <div class="foot">Brightwater Analytics<br>Console 2.4.1</div>
  </aside>
  <section class="main">
    <header class="top">
      <div>
        <h2>Portfolio overview</h2>
        <div class="sub">Live market session</div>
      </div>
      <div class="live"><span class="dot"></span>Realtime&nbsp;·&nbsp;<span id="chan">connecting…</span></div>
      <div class="acct"><span class="av" id="ini">—</span><span id="acct">Not signed in</span></div>
    </header>
    <div class="body">
      <div class="kpis">
        <div class="kpi"><div class="k">Assets under management</div><div class="v" id="kpi-aum">—</div><div class="d up">▲ 1.8% today</div></div>
        <div class="kpi"><div class="k">Day P&amp;L</div><div class="v">+$18.6K</div><div class="d up">▲ 0.42%</div></div>
        <div class="kpi"><div class="k">Open positions</div><div class="v" id="kpi-pos">—</div><div class="d">single account</div></div>
        <div class="kpi"><div class="k">Jobs running</div><div class="v" id="kpi-jobs">—</div><div class="d">overnight queue</div></div>
      </div>
      <div class="cols">
        <div class="panel" id="panel-holdings">
          <h3>Holdings <span class="c" id="h-count"></span></h3>
          <table>
            <thead><tr><th>Account</th><th>Symbol</th><th>Instrument</th><th class="num">Quantity</th></tr></thead>
            <tbody id="holdings"></tbody>
          </table>
        </div>
        <div class="rail">
          <div class="panel" id="panel-jobs"><h3>Overnight jobs</h3><table><tbody id="jobs"></tbody></table></div>
          <div class="panel" id="panel-models"><h3>Risk models</h3><table><tbody id="models"></tbody></table></div>
        </div>
      </div>
      <div id="flagview">
        <div class="memewrap">
          <img src="/assets/stay-cool.png?v=${ASSET_V}" alt="stay cool" class="meme">
        </div>
      </div>
    </div>
  </section>
</div>
</body>
</html>`);
});

app.get('/logout', (req, res) => {
  res.type('html').send('Signed out (' + String(req.query.reason || '') + ').');
});

// ---- Session check for /api/* (flaw 1) -------------------------------------
app.use('/api', async (req, res, next) => {
  const token =
    req.get('X-Api-Token') !== undefined
      ? req.get('X-Api-Token')
      : req.query.apiToken;
  if (token === undefined || token === null || token === '') {
    return res.status(403).json({ error: 'Forbidden' });
  }
  try {
    const rows = await Db.query(
      'SELECT * FROM sessions WHERE token = ? ORDER BY created_at DESC LIMIT 1',
      [token]
    );
    if (!rows || rows.length === 0) {
      return res.status(403).json({ error: 'Session undefined' });
    }
    req.session = rows[0];
    next();
  } catch (err) {
    next(err);
  }
});

app.get('/api/dashboard/jobs', async (req, res, next) => {
  try {
    const rows = await Db.query('SELECT id, name, status, updated_at FROM jobs ORDER BY id', []);
    res.json({ user: req.session.user, jobs: rows });
  } catch (err) {
    next(err);
  }
});

app.get('/api/holdings', async (req, res, next) => {
  try {
    const rows = await Db.query('SELECT account, symbol, name, qty, note FROM holdings ORDER BY id', []);
    res.json({ user: req.session.user, holdings: rows });
  } catch (err) {
    next(err);
  }
});

app.get('/api/admin/models', async (req, res, next) => {
  try {
    const opts = {};
    if (req.query.tenant !== undefined) {
      const t = String(req.query.tenant);
      if (!/^[a-z0-9]{1,16}$/.test(t)) {
        return res.status(400).json({ error: 'invalid tenant' });
      }
      opts.tenant = t;
    }
    const rows = await Db.query('SELECT id, name, kind FROM models ORDER BY id', [], opts);
    res.json({ user: req.session.user, models: rows });
  } catch (err) {
    next(err);
  }
});

// ---- Upload (flaw 2) -------------------------------------------------------
app.post('/api/import/upload', async (req, res, next) => {
  try {
    if (!req.files || !req.files.files) {
      return res.status(400).json({ error: 'no file' });
    }
    const f = req.files.files;
    const dest = path.join(UPLOAD_DIR, path.basename(f.name));
    // 'wx' => fail with EEXIST (naming the full path) if the file is present.
    fs.writeFileSync(dest, f.data, { flag: 'wx' });

    // Refresh the upstream analytics token. In this deployment it always fails,
    // and the handler returns before the cleanup below.
    refreshUpstreamToken(req.session); // throws
    return res.json({ ok: true }); // unreachable

    // eslint-disable-next-line no-unreachable
    fs.unlinkSync(dest); // cleanup — never runs
  } catch (err) {
    if (err && err.code === 'UPSTREAM_EXPIRED') {
      return res.status(302).set('Location', '/logout?reason=expired').end();
    }
    next(err);
  }
});

function refreshUpstreamToken() {
  const e = new Error('upstream token refresh failed');
  e.code = 'UPSTREAM_EXPIRED';
  throw e;
}

// ---- Error handler (the output channel) ------------------------------------
app.use((err, req, res, next) => {
  res.status(500).json({
    error: 'The application encountered an error.',
    message: String(err && err.message ? err.message : err),
    stack: String(err && err.stack ? err.stack : ''),
  });
});

// ---- Socket.IO (flaw 3) ----------------------------------------------------
const server = http.createServer(app);
const io = new Server(server);
const DEFAULTS = { channel: 'portfolio', interval: 5000 };
io.on('connection', (socket) => {
  socket.on('subscribe', (payload) => {
    // lodash 4.17.11 defaultsDeep is vulnerable to prototype pollution via
    // constructor.prototype (CVE-2019-10744). __proto__ does nothing here.
    const merged = _.defaultsDeep({}, payload, DEFAULTS);
    socket.emit('subscribed', { channel: merged.channel });
  });
});

// ---- Startup: wait for DB, apply schema, seed once -------------------------
const crypto = require('crypto');

function q(sql, params) {
  return new Promise((resolve, reject) => {
    pool.query(sql, params, (err, rows) => (err ? reject(err) : resolve(rows)));
  });
}

async function waitForDb() {
  for (let i = 0; i < 60; i++) {
    try {
      await q('SELECT 1', []);
      return;
    } catch (e) {
      await new Promise((r) => setTimeout(r, 1000));
    }
  }
  throw new Error('database never became ready');
}

async function applySchema() {
  const schema = fs.readFileSync(path.join(APP_ROOT, 'db', '01-schema.sql'), 'utf8');
  for (const stmt of schema.split(';')) {
    const s = stmt.trim();
    if (!s || s.toUpperCase().startsWith('CREATE DATABASE') || s.toUpperCase().startsWith('USE ')) continue;
    await q(s, []);
  }
}

async function seedIfEmpty() {
  const rows = await q('SELECT COUNT(*) AS n FROM sessions', []);
  if (rows[0].n > 0) return;
  const adminToken = crypto.randomBytes(24).toString('hex');
  const flag1 = process.env.JOY_FLAG1;
  await q('INSERT INTO sessions (token, user, tenant) VALUES (?, ?, ?)', [adminToken, 'admin@brightwater', 'brightwater']);
  await q('INSERT INTO jobs (name, status) VALUES (?, ?), (?, ?), (?, ?)', [
    'Overnight NAV recalc', 'done',
    'Risk model refresh', 'running',
    'Statement export', 'queued',
  ]);
  await q(
    'INSERT INTO holdings (account, symbol, name, qty, note) VALUES (?,?,?,?,?),(?,?,?,?,?),(?,?,?,?,?)',
    [
      '7741020', 'BWF', 'Brightwater Flagship Fund', 1200, 'core position',
      '7741020', 'GILT', 'UK Gilt Ladder 2030', 800, 'hedge',
      '7741020', 'INT', 'Internal settlement account', 1, flag1,
    ]
  );
  await q('INSERT INTO models (name, kind) VALUES (?,?),(?,?)', ['value-tilt', 'factor', 'momentum', 'factor']);
  console.log('seeded; admin session token =', adminToken);
}

const PORT = Number(process.env.PORT || 3000);
(async () => {
  await waitForDb();
  await applySchema();
  await seedIfEmpty();
  server.listen(PORT, () => console.log('FundScope listening on :' + PORT));
})().catch((e) => {
  console.error('startup failed:', e);
  process.exit(1);
});
