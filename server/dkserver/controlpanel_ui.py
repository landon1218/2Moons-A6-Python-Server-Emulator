"""Responsive single-page HTML/CSS/JS frontend for the 2Moons Server Control Panel.

Zero external dependencies (works 100% offline/locally). Served directly by controlpanel.py.
"""

PANEL_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>2Moons Server Control Panel</title>
<style>
  :root {
    --bg: #0d1117;
    --bg-elev: #151b23;
    --bg-card: #18202b;
    --bg-hover: #1f2a38;
    --border: #283444;
    --text: #e6edf3;
    --muted: #8b9bb0;
    --accent: #3b82f6;
    --accent-h: #2563eb;
    --green: #22c55e;
    --amber: #f59e0b;
    --red: #ef4444;
    --purple: #a855f7;
    --cyan: #06b6d4;
    --radius: 10px;
    --mono: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    --sans: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
  }
  * { box-sizing: border-box; }
  html, body { margin: 0; padding: 0; height: 100%; background: var(--bg); color: var(--text); font-family: var(--sans); font-size: 14px; }
  button, input, select { font-family: inherit; font-size: 13px; color: var(--text); }
  .app { display: flex; min-height: 100vh; }

  /* Sidebar */
  .sidebar {
    width: 228px; flex-shrink: 0; background: var(--bg-elev);
    border-right: 1px solid var(--border); display: flex; flex-direction: column;
    position: sticky; top: 0; height: 100vh;
  }
  .brand { padding: 18px 16px 14px; border-bottom: 1px solid var(--border); }
  .brand h1 { margin: 0; font-size: 16px; font-weight: 700; letter-spacing: .2px; }
  .brand .sub { margin-top: 4px; font-size: 12px; color: var(--muted); display: flex; align-items: center; gap: 6px; }
  .dot { width: 8px; height: 8px; border-radius: 50%; background: var(--green); display: inline-block; box-shadow: 0 0 8px var(--green); }
  .dot.off { background: var(--red); box-shadow: none; }
  .nav { padding: 10px 8px; flex: 1; overflow-y: auto; display: flex; flex-direction: column; gap: 3px; }
  .nav button {
    display: flex; align-items: center; justify-content: space-between;
    width: 100%; padding: 9px 12px; border: 0; border-radius: 8px;
    background: transparent; color: var(--muted); cursor: pointer; text-align: left;
    font-weight: 500; transition: background .12s, color .12s;
  }
  .nav button:hover { background: var(--bg-hover); color: var(--text); }
  .nav button.active { background: rgba(59,130,246,.16); color: #93c5fd; font-weight: 600; }
  .nav .pill {
    font-size: 11px; padding: 1px 7px; border-radius: 999px;
    background: var(--bg); color: var(--muted); border: 1px solid var(--border);
  }
  .sidebar-foot { padding: 12px 14px; border-top: 1px solid var(--border); font-size: 12px; color: var(--muted); }

  /* Main */
  .main { flex: 1; min-width: 0; display: flex; flex-direction: column; }
  .topbar {
    display: flex; align-items: center; justify-content: space-between; gap: 12px;
    padding: 14px 22px; border-bottom: 1px solid var(--border); background: var(--bg-elev);
    position: sticky; top: 0; z-index: 10;
  }
  .topbar h2 { margin: 0; font-size: 17px; font-weight: 600; }
  .topbar-right { display: flex; align-items: center; gap: 10px; }
  .content { padding: 20px 22px; max-width: 1400px; width: 100%; }

  /* Cards & Grids */
  .grid-4 { display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr)); gap: 14px; margin-bottom: 18px; }
  .grid-2 { display: grid; grid-template-columns: repeat(auto-fit, minmax(340px, 1fr)); gap: 16px; margin-bottom: 18px; }
  .card {
    background: var(--bg-card); border: 1px solid var(--border); border-radius: var(--radius);
    padding: 16px; margin-bottom: 16px;
  }
  .card-hd { display: flex; align-items: center; justify-content: space-between; gap: 10px; margin-bottom: 12px; flex-wrap: wrap; }
  .card-hd h3 { margin: 0; font-size: 14px; font-weight: 600; }
  .kpi-label { font-size: 12px; color: var(--muted); text-transform: uppercase; letter-spacing: .5px; }
  .kpi-val { font-size: 26px; font-weight: 700; margin-top: 6px; }
  .kpi-sub { font-size: 12px; color: var(--muted); margin-top: 4px; }

  /* Buttons & Inputs */
  .btn {
    padding: 7px 12px; border-radius: 7px; border: 1px solid var(--border);
    background: var(--bg-hover); color: var(--text); cursor: pointer; font-weight: 500;
    transition: background .12s, border-color .12s; white-space: nowrap;
  }
  .btn:hover { background: #283648; border-color: #3a4c63; }
  .btn-primary { background: var(--accent); border-color: var(--accent); color: #fff; }
  .btn-primary:hover { background: var(--accent-h); }
  .btn-danger { background: rgba(239,68,68,.15); border-color: rgba(239,68,68,.45); color: #fca5a5; }
  .btn-danger:hover { background: rgba(239,68,68,.28); }
  .btn-ok { background: rgba(34,197,94,.15); border-color: rgba(34,197,94,.45); color: #86efac; }
  .btn-ok:hover { background: rgba(34,197,94,.28); }
  .btn-sm { padding: 4px 9px; font-size: 12px; }
  .input, select {
    background: var(--bg); border: 1px solid var(--border); border-radius: 7px;
    padding: 7px 10px; outline: none;
  }
  .input:focus, select:focus { border-color: var(--accent); }
  .row { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }

  /* Tables */
  .table-wrap { overflow-x: auto; }
  table { width: 100%; border-collapse: collapse; }
  th, td { text-align: left; padding: 9px 10px; border-bottom: 1px solid var(--border); vertical-align: middle; }
  th { font-size: 11px; text-transform: uppercase; letter-spacing: .5px; color: var(--muted); font-weight: 600; }
  tbody tr:hover { background: rgba(255,255,255,.025); }
  .muted { color: var(--muted); }
  .mono { font-family: var(--mono); font-size: 12px; }

  /* Badges */
  .badge {
    display: inline-block; padding: 2px 7px; border-radius: 999px;
    font-size: 11px; font-weight: 600; border: 1px solid transparent;
  }
  .b-green { background: rgba(34,197,94,.15); color: #86efac; border-color: rgba(34,197,94,.3); }
  .b-red { background: rgba(239,68,68,.15); color: #fca5a5; border-color: rgba(239,68,68,.3); }
  .b-amber { background: rgba(245,158,11,.15); color: #fcd34d; border-color: rgba(245,158,11,.3); }
  .b-blue { background: rgba(59,130,246,.16); color: #93c5fd; border-color: rgba(59,130,246,.35); }
  .b-purple { background: rgba(168,85,247,.16); color: #d8b4fe; border-color: rgba(168,85,247,.35); }
  .b-cyan { background: rgba(6,182,212,.16); color: #67e8f9; border-color: rgba(6,182,212,.35); }
  .b-gray { background: rgba(148,163,184,.12); color: #cbd5e1; border-color: rgba(148,163,184,.25); }

  /* Logs */
  .filter-pills { display: flex; gap: 6px; flex-wrap: wrap; margin-bottom: 10px; }
  .fpill {
    padding: 4px 10px; border-radius: 999px; border: 1px solid var(--border);
    background: var(--bg); color: var(--muted); cursor: pointer; font-size: 12px; font-weight: 500;
  }
  .fpill.active { background: var(--accent); border-color: var(--accent); color: #fff; }
  .log-box {
    background: #090d12; border: 1px solid var(--border); border-radius: 8px;
    height: 58vh; min-height: 320px; overflow-y: auto; padding: 8px;
    font-family: var(--mono); font-size: 12px; line-height: 1.55;
  }
  .log-line { display: flex; gap: 8px; padding: 2px 4px; border-radius: 4px; align-items: baseline; }
  .log-line:hover { background: rgba(255,255,255,.04); }
  .log-ts { color: #64748b; flex-shrink: 0; }
  .log-cat { width: 66px; text-align: center; flex-shrink: 0; }
  .log-src { color: #94a3b8; width: 92px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; flex-shrink: 0; }
  .log-msg { white-space: pre-wrap; word-break: break-word; flex: 1; }
  .lvl-WARNING .log-msg { color: #fcd34d; }
  .lvl-ERROR .log-msg, .lvl-CRITICAL .log-msg { color: #fca5a5; }

  /* Events */
  .season-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 10px; }
  .season-btn {
    padding: 12px; border-radius: 9px; border: 1px solid var(--border);
    background: var(--bg); text-align: left; cursor: pointer;
  }
  .season-btn.active { border-color: var(--accent); background: rgba(59,130,246,.14); }
  .season-btn .t { font-weight: 600; font-size: 13px; }
  .season-btn .d { font-size: 11px; color: var(--muted); margin-top: 3px; }
  .ev-item {
    display: flex; align-items: center; justify-content: space-between; gap: 12px;
    padding: 10px 12px; border: 1px solid var(--border); border-radius: 8px; background: var(--bg);
    margin-bottom: 8px;
  }

  /* Modal */
  .modal-bg {
    position: fixed; inset: 0; background: rgba(0,0,0,.65); display: none;
    align-items: center; justify-content: center; z-index: 100; padding: 16px;
  }
  .modal-bg.open { display: flex; }
  .modal {
    background: var(--bg-card); border: 1px solid var(--border); border-radius: 12px;
    width: 100%; max-width: 580px; max-height: 90vh; overflow-y: auto; padding: 18px 20px;
    box-shadow: 0 20px 60px rgba(0,0,0,.6);
  }
  .modal-hd { display: flex; align-items: center; justify-content: space-between; margin-bottom: 14px; }
  .modal-hd h3 { margin: 0; font-size: 16px; }
  .form-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(125px, 1fr)); gap: 10px; }
  .field { display: flex; flex-direction: column; gap: 4px; margin-bottom: 10px; }
  .field label { font-size: 11px; color: var(--muted); text-transform: uppercase; letter-spacing: .4px; }
  .modal-foot { display: flex; justify-content: flex-end; gap: 8px; margin-top: 14px; padding-top: 12px; border-top: 1px solid var(--border); }
  .item-results {
    max-height: 160px; overflow-y: auto; border: 1px solid var(--border); border-radius: 7px;
    background: var(--bg); margin-top: 4px; display: none;
  }
  .item-results.open { display: block; }
  .item-opt { padding: 6px 10px; cursor: pointer; display: flex; justify-content: space-between; font-size: 12px; border-bottom: 1px solid #161f2c; }
  .item-opt:hover { background: var(--bg-hover); }

  /* Item viewer */
  .modal-wide { max-width: 1000px; }
  .iv { display: grid; grid-template-columns: minmax(260px, 1fr) minmax(0, 420px); gap: 20px; align-items: start; }
  .iv h4 { margin: 0 0 8px; font-size: 13px; }
  .iv-tabs { display: flex; gap: 6px; flex-wrap: wrap; margin-bottom: 8px; }
  .iv-tabs button[aria-pressed="true"] { border-color: var(--accent); color: var(--accent); }
  .iv-grid { display: grid; gap: 2px; background: var(--border); border: 1px solid var(--border); border-radius: 6px; padding: 2px; }
  .iv-cell { background: var(--bg); aspect-ratio: 1; min-width: 0; }
  .iv-item { height: 0; min-height: 100%; }
  .iv-item {
    position: relative; z-index: 1; min-width: 0; overflow: hidden; padding: 2px 3px; border-radius: 3px; cursor: pointer; text-align: left;
    background: #1d2a3d; border: 1px solid #33465f; color: var(--text); font: inherit; font-size: 9px; line-height: 1.15; overflow-wrap: anywhere;
  }
  .iv-item:hover, .iv-item:focus-visible, .iv-item.sel { border-color: var(--accent); outline: none; }
  .iv-item b { position: absolute; right: 2px; bottom: 1px; font-size: 10px; background: rgba(0,0,0,.7); padding: 0 3px; border-radius: 3px; }
  .iv-worn { width: 100%; border-collapse: collapse; font-size: 12px; }
  .iv-worn td { padding: 5px 6px; border-bottom: 1px solid var(--border); vertical-align: top; }
  .iv-worn tr { cursor: pointer; }
  .iv-worn tr:hover td { background: var(--bg-hover); }
  .iv-info { margin-top: 12px; padding: 10px 12px; border: 1px solid var(--border); border-radius: 8px; background: var(--bg); font-size: 12px; min-height: 96px; }
  .iv-info ul { margin: 6px 0 0; padding-left: 18px; }
  .g-MAGIC { color: #7dc4ff; } .g-NOBLE { color: #c79bff; } .g-DIVIN { color: #ffd75e; }
  @media (max-width: 820px) { .iv { grid-template-columns: minmax(0, 1fr); } }

  /* Toast */
  .toast {
    position: fixed; right: 20px; bottom: 20px; z-index: 200;
    background: #1e293b; border: 1px solid var(--border); border-left: 4px solid var(--accent);
    padding: 10px 14px; border-radius: 8px; box-shadow: 0 10px 30px rgba(0,0,0,.5);
    max-width: 380px; opacity: 0; transform: translateY(10px); pointer-events: none;
    transition: opacity .18s, transform .18s;
  }
  .toast.show { opacity: 1; transform: translateY(0); }
  .toast.err { border-left-color: var(--red); }
  .toast.ok { border-left-color: var(--green); }

  .tab { display: none; }
  .tab.active { display: block; }
  .mobile-nav { display: none; }

  @media (max-width: 820px) {
    .sidebar { display: none; }
    .mobile-nav { display: flex; gap: 6px; overflow-x: auto; padding: 8px 12px; background: var(--bg-elev); border-bottom: 1px solid var(--border); }
    .content { padding: 14px; }
    .topbar { padding: 12px 14px; }
  }
</style>
</head>
<body>
<div class="app">
  <aside class="sidebar">
    <div class="brand">
      <h1 id="srv-name">2Moons Server</h1>
      <div class="sub"><span class="dot" id="srv-dot"></span><span id="srv-uptime">Connecting...</span></div>
    </div>
    <nav class="nav" id="sidebar-nav">
      <button class="active" data-tab="overview">Overview <span class="pill" id="pill-online">0</span></button>
      <button data-tab="logs">Live Logs <span class="pill" id="pill-logs">0</span></button>
      <button data-tab="players">Players &amp; Chars <span class="pill" id="pill-chars">0</span></button>
      <button data-tab="accounts">Accounts &amp; Bans <span class="pill" id="pill-accs">0</span></button>
      <button data-tab="events">Events &amp; Dead Front</button>
      <button data-tab="guilds">Guilds <span class="pill" id="pill-guilds">0</span></button>
      <button data-tab="rates">Rates &amp; Broadcast</button>
      <button data-tab="gear">Gear Drops</button>
      <button data-tab="formula">Formula.ini</button>
    </nav>
    <div class="sidebar-foot">Local Control Panel &middot; Auto-sync</div>
  </aside>

  <div class="main">
    <div class="mobile-nav" id="mobile-nav"></div>
    <header class="topbar">
      <h2 id="page-title">Overview</h2>
      <div class="topbar-right">
        <span class="muted" id="sync-note" style="font-size:12px;">Live</span>
        <button class="btn btn-sm" onclick="refreshAll()">Refresh</button>
      </div>
    </header>

    <main class="content">
      <!-- OVERVIEW -->
      <section class="tab active" id="tab-overview">
        <div class="grid-4">
          <div class="card"><div class="kpi-label">Online Players</div><div class="kpi-val" id="k-online">0</div><div class="kpi-sub" id="k-maps">0 maps active</div></div>
          <div class="card"><div class="kpi-label">Characters</div><div class="kpi-val" id="k-chars">0</div><div class="kpi-sub" id="k-accs">0 accounts</div></div>
          <div class="card"><div class="kpi-label">Effective Rates</div><div class="kpi-val" id="k-rates">1x</div><div class="kpi-sub" id="k-rates-sub">EXP / Drop / DIL</div></div>
          <div class="card"><div class="kpi-label">Events &amp; Dead Front</div><div class="kpi-val" id="k-season">None</div><div class="kpi-sub" id="k-df">Dead Front: Idle</div></div>
        </div>

        <div class="card">
          <div class="card-hd"><h3>Quick Global Banner Announcement</h3><span class="muted">Scrolls across all online clients</span></div>
          <div class="row">
            <input class="input" id="ov-announce" placeholder="Type server-wide announcement..." style="flex:1; min-width:220px;">
            <button class="btn btn-primary" onclick="sendAnnounce('ov-announce')">Broadcast</button>
          </div>
        </div>

        <div class="card">
          <div class="card-hd">
            <h3>Online Players</h3>
            <button class="btn btn-sm" onclick="switchTab('players')">Manage All Characters</button>
          </div>
          <div class="table-wrap">
            <table>
              <thead><tr><th>Name</th><th>Account</th><th>Class</th><th>Lv</th><th>Map (X,Y)</th><th>DIL</th><th>Actions</th></tr></thead>
              <tbody id="ov-online-body"><tr><td colspan="7" class="muted">No players online.</td></tr></tbody>
            </table>
          </div>
        </div>
      </section>

      <!-- LIVE LOGS -->
      <section class="tab" id="tab-logs">
        <div class="card">
          <div class="card-hd">
            <h3>Live Server Logs</h3>
            <div class="row">
              <button class="btn btn-sm" id="btn-pause" onclick="toggleLogPause()">Pause</button>
              <button class="btn btn-sm btn-danger" onclick="clearLogs()">Clear</button>
            </div>
          </div>
          <div class="filter-pills" id="log-cats"></div>
          <div class="row" style="margin-bottom:10px;">
            <input class="input" id="log-search" placeholder="Search logs (player, packet, command, error)..." style="flex:1; min-width:200px;" oninput="reloadLogs()">
            <select id="log-level" onchange="reloadLogs()">
              <option value="all">All Levels</option>
              <option value="INFO">INFO</option>
              <option value="WARNING">WARNING</option>
              <option value="ERROR">ERROR</option>
            </select>
            <label class="row muted" style="font-size:12px; cursor:pointer;">
              <input type="checkbox" id="log-autoscroll" checked> Auto-scroll
            </label>
          </div>
          <div class="log-box" id="log-box"></div>
        </div>
      </section>

      <!-- PLAYERS -->
      <section class="tab" id="tab-players">
        <div class="card">
          <div class="card-hd">
            <h3>Characters (Online &amp; Offline)</h3>
            <div class="row">
              <input class="input" id="char-search" placeholder="Filter by name, account, class, guild..." oninput="renderChars()" style="width:260px;">
              <label class="row muted" style="font-size:12px; cursor:pointer;">
                <input type="checkbox" id="char-online-only" onchange="renderChars()"> Online only
              </label>
            </div>
          </div>
          <div class="table-wrap">
            <table>
              <thead><tr><th>Status</th><th>Character</th><th>Account</th><th>Class</th><th>Lv</th><th>DIL</th><th>D-Coins</th><th>Map</th><th>Actions</th></tr></thead>
              <tbody id="chars-body"></tbody>
            </table>
          </div>
        </div>
      </section>

      <!-- ACCOUNTS -->
      <section class="tab" id="tab-accounts">
        <div class="card">
          <div class="card-hd">
            <h3>Accounts, GM Roles &amp; Bans</h3>
            <input class="input" id="acc-search" placeholder="Filter accounts..." oninput="renderAccounts()" style="width:220px;">
          </div>
          <div class="table-wrap">
            <table>
              <thead><tr><th>ID</th><th>Account</th><th>Online</th><th>Role</th><th>Status</th><th>Ban Reason</th><th>Actions</th></tr></thead>
              <tbody id="accs-body"></tbody>
            </table>
          </div>
        </div>
      </section>

      <!-- EVENTS & DEAD FRONT -->
      <section class="tab" id="tab-events">
        <div class="grid-2">
          <div class="card">
            <div class="card-hd"><h3>Seasonal Theme</h3><span class="muted">Spawns seasonal NPCs &amp; drops live</span></div>
            <div class="season-grid" id="season-grid"></div>
          </div>
          <div class="card">
            <div class="card-hd"><h3>Dead Front Control</h3><span class="badge b-blue" id="df-phase-badge">IDLE</span></div>
            <p class="muted" id="df-summary" style="margin:0 0 12px;">Loading...</p>
            <div class="row" style="margin-bottom:12px;">
              <button class="btn btn-primary btn-sm" onclick="dfAction('start','announce')">Start (Announce)</button>
              <button class="btn btn-ok btn-sm" onclick="dfAction('start','enter')">Start (Open Gate)</button>
              <button class="btn btn-sm" onclick="dfAction('advance')">Advance Phase</button>
              <button class="btn btn-danger btn-sm" onclick="dfAction('stop')">Stop</button>
            </div>
            <div class="row">
              <span class="muted" style="font-size:12px;">Auto-schedule (minutes, 0 = off):</span>
              <input class="input" type="number" id="df-sched-min" min="0" max="1440" value="0" style="width:90px;">
              <button class="btn btn-sm" onclick="dfSchedule()">Save</button>
            </div>
          </div>
        </div>
        <div class="card">
          <div class="card-hd"><h3>Promotional &amp; Rate Events</h3><span class="muted">Toggle on/off live</span></div>
          <div id="promo-list"></div>
        </div>
        <div class="card">
          <div class="card-hd"><h3>Custom Events</h3>
            <button class="btn btn-sm" onclick="loadEvents(true)">Look for new files</button></div>
          <p class="muted" style="margin:0 0 12px; font-size:12px;">One file is one event. Put it into <code id="ce-folder"></code> and it shows up here.</p>
          <div id="custom-list"></div>
        </div>
      </section>

      <!-- GUILDS -->
      <section class="tab" id="tab-guilds">
        <div class="card">
          <div class="card-hd"><h3>Guilds</h3></div>
          <div class="table-wrap">
            <table>
              <thead><tr><th>ID</th><th>Guild Name</th><th>Level</th><th>Members</th><th>Notice</th><th>Actions</th></tr></thead>
              <tbody id="guilds-body"></tbody>
            </table>
          </div>
        </div>
      </section>

      <!-- RATES & BROADCAST -->
      <section class="tab" id="tab-rates">
        <div class="grid-2">
          <div class="card">
            <div class="card-hd"><h3>Live Server Rates</h3><span class="muted">Applies immediately to all players</span></div>
            <div class="form-grid">
              <div class="field"><label>Base EXP Rate</label><input class="input" type="number" step="0.5" min="0.1" id="r-exp"></div>
              <div class="field"><label>Base Drop Rate</label><input class="input" type="number" step="0.5" min="0.1" id="r-drop"></div>
              <div class="field"><label>Base DIL Rate</label><input class="input" type="number" step="0.5" min="0.1" id="r-dil"></div>
              <div class="field"><label>Monster Damage</label><input class="input" type="number" step="0.1" min="0.05" id="r-dmg"></div>
              <div class="field"><label>Grade / Purchase Points of monsters</label><input class="input" type="number" step="0.5" min="0" id="r-points"></div>
            </div>
            <p class="muted" id="r-effective" style="margin:6px 0 12px; font-size:12px;"></p>
            <button class="btn btn-primary" onclick="saveRates()">Apply Rates</button>
          </div>
          <div class="card">
            <div class="card-hd"><h3>Global Scrolling Banner</h3><span class="muted">Official top-screen notice</span></div>
            <div class="field">
              <label>Message</label>
              <input class="input" id="rb-announce" placeholder="e.g. Double EXP weekend is now active!">
            </div>
            <button class="btn btn-primary" onclick="sendAnnounce('rb-announce')">Send Banner</button>
          </div>
          <div class="card">
            <div class="card-hd"><h3>Name Display</h3><span class="muted">What names say in the game; kept in config.json</span></div>
            <div class="form-grid">
              <div class="field"><label>Level over players</label><select class="input" id="n-level"><option value="false">Hidden</option><option value="true">Shown</option></select></div>
              <div class="field"><label>Rebirth tag over players</label><select class="input" id="n-rebirth"><option value="false">Hidden</option><option value="true">Shown</option></select></div>
              <div class="field"><label>Staff tag over players</label><select class="input" id="n-staff"><option value="false">Hidden</option><option value="true">Shown</option></select></div>
              <div class="field"><label>Rank above the name</label><select class="input" id="n-rank"><option value="true">Shown</option><option value="false">Hidden</option></select></div>
              <div class="field"><label>Special monsters</label><select class="input" id="n-monster_variants"><option value="colour">Colour only</option><option value="text">Words only</option><option value="both">Both</option><option value="off">Neither</option></select></div>
              <div class="field"><label>+12 gear</label><select class="input" id="n-upgrade_colours"><option value="colour">Colour only</option><option value="text">Words only</option><option value="both">Both</option><option value="off">Neither</option></select></div>
            </div>
            <button class="btn btn-primary" onclick="saveNames()">Apply Names</button>
          </div>
          <div class="card">
            <div class="card-hd"><h3>Server Log</h3><span class="muted">Which lines are written; warnings and errors always are. Kept in config.json</span></div>
            <div class="form-grid">
              <div class="field"><label>Skills and attacks</label><select class="input" id="l-skills"><option value="false">Off</option><option value="true">On</option></select></div>
              <div class="field"><label>World: NPCs, shops, warps, deaths</label><select class="input" id="l-world"><option value="false">Off</option><option value="true">On</option></select></div>
              <div class="field"><label>Inventory and loot</label><select class="input" id="l-inventory"><option value="false">Off</option><option value="true">On</option></select></div>
              <div class="field"><label>Quests</label><select class="input" id="l-quests"><option value="false">Off</option><option value="true">On</option></select></div>
              <div class="field"><label>Player bots</label><select class="input" id="l-bots"><option value="false">Off</option><option value="true">On</option></select></div>
              <div class="field"><label>Trades, auctions, upgrades</label><select class="input" id="l-economy"><option value="false">Off</option><option value="true">On</option></select></div>
              <div class="field"><label>Chat</label><select class="input" id="l-chat"><option value="false">Off</option><option value="true">On</option></select></div>
              <div class="field"><label>Write logs/server.log</label><select class="input" id="l-file"><option value="false">Off</option><option value="true">On</option></select></div>
              <div class="field"><label>New file after (MB)</label><input class="input" type="number" min="1" max="2000" id="l-file_mb"></div>
            </div>
            <button class="btn btn-primary" onclick="saveLog()">Apply Log</button>
          </div>
        </div>
      </section>

      <!-- GEAR DROPS -->
      <section class="tab" id="tab-gear">
        <div class="card" style="margin-bottom:14px;">
          <div class="card-hd"><h3>Options and Sockets on Dropped Gear</h3><span class="muted">Saved changes apply to the next drop, no restart</span></div>
          <div class="form-grid">
            <div class="field"><label>Options only (%)</label><input class="input" type="number" step="0.1" min="0" max="100" id="gd-option_chance"></div>
            <div class="field"><label>Sockets only (%)</label><input class="input" type="number" step="0.1" min="0" max="100" id="gd-socket_chance"></div>
            <div class="field"><label>Options and sockets (%)</label><input class="input" type="number" step="0.1" min="0" max="100" id="gd-both_chance"></div>
            <div class="field"><label>Monsters that are variants (%)</label><input class="input" type="number" step="0.5" min="0" max="100" id="gd-variant_chance"></div>
          </div>
          <p class="muted" style="font-size:12px; margin:4px 0 12px;">Share of dropped weapons and armor. Colors by option count: 1-2 Magic (light blue), 3 Noble (violet), 4 Divine Noble (yellow).</p>
          <div class="table-wrap"><table>
            <thead><tr><th>How many, by weight</th><th>1</th><th>2</th><th>3</th><th>4</th></tr></thead>
            <tbody id="gd-counts"></tbody>
          </table></div>
        </div>
        <div class="card" style="margin-bottom:14px;">
          <div class="card-hd"><h3>Elite Monsters</h3></div>
          <div class="table-wrap"><table>
            <thead><tr><th>Elite</th><th>Option / socket chances ×</th><th>Drops +1 / +2 gear (%)</th><th>Of those, +2 (%)</th></tr></thead>
            <tbody id="gd-elites"></tbody>
          </table></div>
        </div>
        <div class="card">
          <div class="card-hd"><h3>Chances for Single Monsters</h3><span class="muted">Blank = the value above</span></div>
          <div style="display:flex; gap:8px; flex-wrap:wrap; margin-bottom:10px;">
            <input class="input" id="gd-find" placeholder="Add a monster: name or ID..." oninput="findGearMonster(this.value)" style="max-width:320px;">
          </div>
          <div id="gd-hits" style="margin-bottom:10px;"></div>
          <div class="table-wrap"><table>
            <thead><tr><th>ID</th><th>Monster</th><th>Options only (%)</th><th>Sockets only (%)</th><th>Both (%)</th><th></th></tr></thead>
            <tbody id="gd-mons"></tbody>
          </table></div>
        </div>
        <div style="display:flex; gap:8px; margin-top:14px;">
          <button class="btn btn-primary" onclick="saveGear()">Save Gear Drops</button>
          <button class="btn" onclick="loadGear()">Discard Edits</button>
          <button class="btn btn-danger" onclick="resetGear()">Reset to Defaults</button>
        </div>
      </section>

      <!-- FORMULA.INI -->
      <section class="tab" id="tab-formula">
        <div class="card">
          <div class="card-hd"><h3>data/share/formula.ini</h3>
            <span class="muted">The game client reads this file at launch: restart the client after saving. Keys marked SERVER are also used by this server immediately.</span></div>
          <div style="display:flex; gap:8px; flex-wrap:wrap; margin-bottom:10px;">
            <input class="input" id="fm-filter" placeholder="Filter keys / descriptions..." oninput="renderFormula()" style="max-width:320px;">
            <button class="btn btn-primary" onclick="saveFormula()">Save Changes</button>
            <button class="btn" onclick="loadFormula()">Discard Edits</button>
            <button class="btn btn-danger" onclick="resetFormula()">Reset All to Defaults</button>
            <span class="muted" id="fm-note" style="align-self:center; font-size:12px;"></span>
          </div>
          <div class="table-wrap">
            <table>
              <thead><tr><th>Key</th><th style="width:130px;">Value</th><th>Default</th><th>What it does</th><th>Raise / lower</th></tr></thead>
              <tbody id="formula-body"></tbody>
            </table>
          </div>
        </div>
      </section>
    </main>
  </div>
</div>

<!-- CHARACTER EDITOR MODAL -->
<div class="modal-bg" id="modal-edit">
  <div class="modal">
    <div class="modal-hd"><h3 id="edit-title">Edit Character</h3><button class="btn btn-sm" onclick="closeModal('modal-edit')">Close</button></div>
    <input type="hidden" id="ed-id">
    <div class="form-grid">
      <div class="field"><label>Level</label><input class="input" type="number" id="ed-level"></div>
      <div class="field"><label>EXP</label><input class="input" type="number" id="ed-exp"></div>
      <div class="field"><label>DIL (Gold)</label><input class="input" type="number" id="ed-money"></div>
      <div class="field"><label>D-Coins</label><input class="input" type="number" id="ed-dcoin"></div>
      <div class="field"><label>STR</label><input class="input" type="number" id="ed-str"></div>
      <div class="field"><label>DEX</label><input class="input" type="number" id="ed-dex"></div>
      <div class="field"><label>CON</label><input class="input" type="number" id="ed-con"></div>
      <div class="field"><label>SPR</label><input class="input" type="number" id="ed-spr"></div>
      <div class="field"><label>Stat Points</label><input class="input" type="number" id="ed-statpoint"></div>
      <div class="field"><label>Skill Points</label><input class="input" type="number" id="ed-skillpoint"></div>
      <div class="field"><label>HP</label><input class="input" type="number" id="ed-hp"></div>
      <div class="field"><label>MP</label><input class="input" type="number" id="ed-mp"></div>
      <div class="field"><label>Map ID</label><input class="input" type="number" id="ed-map"></div>
      <div class="field"><label>Pos X</label><input class="input" type="number" id="ed-x"></div>
      <div class="field"><label>Pos Y</label><input class="input" type="number" id="ed-y"></div>
    </div>
    <div class="field" style="margin-top:6px;">
      <label>Quick Preset Location</label>
      <input class="input" id="ed-preset-q" placeholder="Search name, region, portal or map ID" autocomplete="off" oninput="fillPlaces('ed-preset')" style="margin-bottom:6px;">
      <select id="ed-preset" onchange="applyEditPreset(this.value)" style="width:100%;"></select>
    </div>
    <div class="modal-foot">
      <button class="btn" onclick="closeModal('modal-edit')">Cancel</button>
      <button class="btn btn-primary" onclick="saveCharEdit()">Save Changes</button>
    </div>
  </div>
</div>

<!-- GRANT / ACTION MODAL -->
<div class="modal-bg" id="modal-grant">
  <div class="modal">
    <div class="modal-hd"><h3 id="grant-title">Give Rewards / Actions</h3><button class="btn btn-sm" onclick="closeModal('modal-grant')">Close</button></div>
    <input type="hidden" id="gr-id">
    <div class="grid-2" style="gap:10px; margin-bottom:10px;">
      <div class="field">
        <label>Give EXP</label>
        <div class="row"><input class="input" type="number" id="gr-exp" value="10000" style="flex:1;"><button class="btn btn-primary btn-sm" onclick="doGrant('give_exp','gr-exp')">Give</button></div>
      </div>
      <div class="field">
        <label>Give DIL (Gold)</label>
        <div class="row"><input class="input" type="number" id="gr-money" value="100000" style="flex:1;"><button class="btn btn-primary btn-sm" onclick="doGrant('give_money','gr-money')">Give</button></div>
      </div>
      <div class="field">
        <label>Give D-Coins</label>
        <div class="row"><input class="input" type="number" id="gr-dcoin" value="1000" style="flex:1;"><button class="btn btn-primary btn-sm" onclick="doGrant('give_dcoin','gr-dcoin')">Give</button></div>
      </div>
      <div class="field">
        <label>Quick Teleport</label>
        <input class="input" id="gr-warp-q" placeholder="Search name, region, portal or map ID" autocomplete="off" oninput="fillPlaces('gr-warp')" style="margin-bottom:6px;">
        <div class="row">
          <select id="gr-warp" style="flex:1;min-width:0;"></select>
          <button class="btn btn-sm" onclick="doPresetWarp()">Warp</button>
        </div>
      </div>
    </div>
    <div class="field">
      <label>Give Item (search by ID or name)</label>
      <div class="row">
        <input class="input" id="gr-item" placeholder="Type item name or ID..." style="flex:1;" oninput="searchItemsUI(this.value)">
        <input class="input" type="number" id="gr-count" value="1" min="1" style="width:74px;">
        <button class="btn btn-ok btn-sm" onclick="doGiveItem()">Give Item</button>
      </div>
      <div class="item-results" id="item-results"></div>
    </div>
    <div class="modal-foot">
      <button class="btn btn-ok btn-sm" onclick="doSimpleCharAction('heal')">Heal</button>
      <button class="btn btn-danger btn-sm" onclick="doSimpleCharAction('kick')">Kick Player</button>
      <button class="btn" onclick="closeModal('modal-grant')">Done</button>
    </div>
  </div>
</div>

<!-- BAN MODAL -->
<div class="modal-bg" id="modal-ban">
  <div class="modal" style="max-width:440px;">
    <div class="modal-hd"><h3 id="ban-title">Ban Account</h3><button class="btn btn-sm" onclick="closeModal('modal-ban')">Close</button></div>
    <input type="hidden" id="ban-aid">
    <div class="field">
      <label>Ban Reason</label>
      <input class="input" id="ban-reason" placeholder="Reason shown to player and recorded in DB">
    </div>
    <p class="muted" style="font-size:12px;">Online sessions for this account will be kicked immediately and future logins blocked.</p>
    <div class="modal-foot">
      <button class="btn" onclick="closeModal('modal-ban')">Cancel</button>
      <button class="btn btn-danger" onclick="confirmBan()">Confirm Ban</button>
    </div>
  </div>
</div>

<!-- ITEM VIEWER -->
<div class="modal-bg" id="modal-items">
  <div class="modal modal-wide">
    <div class="modal-hd"><h3 id="iv-title">Items</h3>
      <div class="row"><button class="btn btn-sm" onclick="openItems(iv.id)">Refresh</button><button class="btn btn-sm" onclick="closeModal('modal-items')">Close</button></div></div>
    <div class="iv">
      <div><h4>Equipment</h4><table class="iv-worn"><tbody id="iv-worn"></tbody></table></div>
      <div>
        <div class="iv-tabs" id="iv-tabs"></div>
        <div class="iv-grid" id="iv-grid"></div>
        <div class="iv-info" id="iv-info"></div>
      </div>
    </div>
  </div>
</div>

<div class="toast" id="toast"></div>

<script>
const state = {
  tab: 'overview',
  status: null,
  chars: [],
  accounts: [],
  events: [],
  season: null,
  guilds: [],
  places: [],
  logCat: 'all',
  logPaused: false,
  logLatestId: 0,
  logs: [],
  ratesDirty: false,
  namesDirty: false,
  logDirty: false,
};

const LOG_CATS = [
  ['all', 'All'], ['login', 'Login'], ['combat', 'Combat'], ['economy', 'Economy'],
  ['guild', 'Guild'], ['events', 'Events'], ['chat', 'Chat'], ['system', 'System'], ['errors', 'Errors']
];

const CAT_BADGE = {
  login: 'b-cyan', combat: 'b-amber', economy: 'b-green', guild: 'b-purple',
  events: 'b-blue', chat: 'b-gray', system: 'b-gray', errors: 'b-red'
};

function esc(s) {
  return String(s == null ? '' : s)
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}

function fmtNum(n) { return Number(n || 0).toLocaleString(); }

function fmtUptime(s) {
  s = Number(s || 0);
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), sec = s % 60;
  return (h ? h + 'h ' : '') + m + 'm ' + sec + 's';
}

let toastTimer = null;
function toast(msg, kind = 'ok') {
  const el = document.getElementById('toast');
  el.textContent = msg;
  el.className = 'toast show ' + kind;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.remove('show'), 3200);
}

async function api(method, url, body) {
  const opts = { method, headers: {} };
  if (body !== undefined) {
    opts.headers['Content-Type'] = 'application/json';
    opts.body = JSON.stringify(body);
  }
  const r = await fetch(url, opts);
  const data = await r.json();
  if (!r.ok || data.ok === false) {
    throw new Error(data.error || data.message || ('HTTP ' + r.status));
  }
  return data;
}

function switchTab(tab) {
  state.tab = tab;
  document.querySelectorAll('.tab').forEach(el => el.classList.toggle('active', el.id === 'tab-' + tab));
  document.querySelectorAll('[data-tab]').forEach(el => el.classList.toggle('active', el.dataset.tab === tab));
  const titles = {
    overview: 'Overview', logs: 'Live Server Logs', players: 'Players & Characters',
    accounts: 'Accounts, GM Roles & Bans', events: 'Events & Dead Front',
    guilds: 'Guilds', rates: 'Rates & Broadcast', gear: 'Gear Drops', formula: 'Formula.ini Editor'
  };
  document.getElementById('page-title').textContent = titles[tab] || tab;
  if (tab === 'logs') reloadLogs();
  if (tab === 'events') loadEvents();
  if (tab === 'guilds') loadGuilds();
  if (tab === 'gear') loadGear();
  if (tab === 'formula') loadFormula();
}

// ---------- GEAR DROPS ----------
const GD = ['option_chance', 'socket_chance', 'both_chance'];
let gear = null, gearNames = {}, gearFindTimer = null;
async function loadGear() { showGear(await api('GET', '/api/gear')); }
function showGear(d) {
  if (!d.ok) { toast(d.error || 'Save failed', 'err'); return false; }
  gear = d.config; gearNames = d.names; renderGear(); return true;
}
function gdInput(v, onch, label) {
  return `<input class="input" type="number" step="any" min="0" aria-label="${label}" value="${v ?? ''}" style="max-width:110px;" oninput="${onch}">`;
}
function renderGear() {
  GD.concat('variant_chance').forEach(k => {
    const el = document.getElementById('gd-' + k);
    el.value = gear[k]; el.oninput = () => { gear[k] = el.value; };
  });
  document.getElementById('gd-counts').innerHTML = [['option_count', 'Options'], ['socket_count', 'Sockets']].map(([k, n]) =>
    `<tr><td>${n}</td>` + gear[k].map((w, i) => `<td>${gdInput(w, `gear.${k}[${i}]=this.value`, n + ' ' + (i + 1))}</td>`).join('') + '</tr>').join('');
  document.getElementById('gd-elites').innerHTML = ['copper', 'silver', 'gold'].map(e =>
    `<tr><td style="text-transform:capitalize;">${e}</td>` + ['variants', 'elite_gear', 'elite_plus2'].map(k =>
      `<td>${gdInput(gear[k][e], `gear.${k}.${e}=this.value`, e + ' ' + k)}</td>`).join('') + '</tr>').join('');
  const ids = Object.keys(gear.monsters).sort((a, b) => a - b);
  document.getElementById('gd-mons').innerHTML = ids.length ? ids.map(m => `<tr><td class="mono">${m}</td><td>${esc(gearNames[m] || '')}</td>` +
    GD.map(k => `<td>${gdInput(gear.monsters[m][k], `gear.monsters['${m}'].${k}=this.value`, k + ' ' + m)}</td>`).join('') +
    `<td><button class="btn btn-danger" onclick="delete gear.monsters['${m}']; renderGear()">Remove</button></td></tr>`).join('')
    : '<tr><td colspan="6" class="muted">No monster has its own chances.</td></tr>';
}
function findGearMonster(q) {
  clearTimeout(gearFindTimer);
  gearFindTimer = setTimeout(async () => {
    const hits = q.trim() ? await api('GET', '/api/monsters/search?q=' + encodeURIComponent(q.trim())) : [];
    hits.forEach(h => { gearNames[h.id] = h.name; });
    document.getElementById('gd-hits').innerHTML = hits.slice(0, 12).map(h =>
      `<button class="btn" style="margin:0 6px 6px 0;" onclick="addGearMonster(${h.id})">#${h.id} ${esc(h.name)}</button>`).join('');
  }, 200);
}
function addGearMonster(id) {
  gear.monsters[id] = gear.monsters[id] || {};
  document.getElementById('gd-find').value = ''; document.getElementById('gd-hits').innerHTML = '';
  renderGear();
}
async function saveGear() { if (showGear(await api('POST', '/api/gear', { config: gear }))) toast('Gear drops saved'); }
async function resetGear() {
  if (!confirm('Reset all gear drop settings, including the chances of single monsters?')) return;
  if (showGear(await api('POST', '/api/gear', { reset: true }))) toast('Gear drops reset to defaults');
}

// ---------- FORMULA.INI ----------
let formulaRows = [], formulaEdits = {};
async function loadFormula() {
  const d = await api('GET', '/api/formula');
  formulaRows = d.entries || []; formulaEdits = {};
  renderFormula();
}
function renderFormula() {
  const q = (document.getElementById('fm-filter').value || '').toLowerCase();
  const rows = formulaRows.filter(r => !q || (r.key + ' ' + r.desc + ' ' + r.effect).toLowerCase().includes(q));
  document.getElementById('formula-body').innerHTML = rows.map(r => {
    const v = r.key in formulaEdits ? formulaEdits[r.key] : r.value;
    const changed = r.default != null && String(v) !== String(r.default);
    const input = r.type === 'flag'
      ? `<select class="input" onchange="editFormula('${r.key}', this.value)"><option value="0"${v === '0' ? ' selected' : ''}>0 (off)</option><option value="1"${v === '1' ? ' selected' : ''}>1 (on)</option></select>`
      : `<input class="input" value="${esc(v)}" oninput="editFormula('${r.key}', this.value)">`;
    return `<tr>
      <td class="mono"><strong>${esc(r.key)}</strong>${r.server ? ' <span class="pill" title="' + esc(r.server) + '">SERVER</span>' : ''}<div class="muted" style="font-size:11px;">${r.type}</div></td>
      <td>${input}</td>
      <td class="mono${changed ? '' : ' muted'}">${esc(r.default ?? '')}${changed ? ' <span title="differs from default" style="color:var(--yellow,#e0b000)">&#9679;</span>' : ''}</td>
      <td>${esc(r.desc)}${r.server ? '<div class="muted" style="font-size:11px;">' + esc(r.server) + '</div>' : ''}</td>
      <td class="muted" style="font-size:12px;">${esc(r.effect)}</td>
    </tr>`;
  }).join('');
  const n = Object.keys(formulaEdits).length;
  document.getElementById('fm-note').textContent = n ? n + ' unsaved change' + (n > 1 ? 's' : '') : '';
}
function editFormula(key, val) {
  const row = formulaRows.find(r => r.key === key);
  if (row && String(val) === String(row.value)) delete formulaEdits[key]; else formulaEdits[key] = val;
  const n = Object.keys(formulaEdits).length;
  document.getElementById('fm-note').textContent = n ? n + ' unsaved change' + (n > 1 ? 's' : '') : '';
}
async function saveFormula() {
  if (!Object.keys(formulaEdits).length) { toast('No changes to save'); return; }
  const d = await api('POST', '/api/formula', { changes: formulaEdits });
  if (d.ok) { formulaRows = d.entries; formulaEdits = {}; renderFormula(); toast('Saved: ' + (d.changed.join(', ') || 'no changes') + '. Restart the game client to apply.'); }
  else toast(d.error || 'Save failed', 'err');
}
async function resetFormula() {
  if (!confirm('Reset every formula.ini value to its default (max level 250)?')) return;
  const d = await api('POST', '/api/formula/reset', {});
  if (d.ok) { formulaRows = d.entries; formulaEdits = {}; renderFormula(); toast(d.changed.length ? 'Reset: ' + d.changed.join(', ') : 'Already at defaults'); }
  else toast(d.error || 'Reset failed', 'err');
}

function initNav() {
  const nav = document.getElementById('sidebar-nav');
  const mob = document.getElementById('mobile-nav');
  nav.querySelectorAll('button[data-tab]').forEach(btn => {
    btn.addEventListener('click', () => switchTab(btn.dataset.tab));
    const mb = document.createElement('button');
    mb.className = 'fpill' + (btn.dataset.tab === 'overview' ? ' active' : '');
    mb.dataset.tab = btn.dataset.tab;
    mb.textContent = btn.childNodes[0].textContent.trim();
    mb.addEventListener('click', () => switchTab(btn.dataset.tab));
    mob.appendChild(mb);
  });
  const cats = document.getElementById('log-cats');
  LOG_CATS.forEach(([key, label]) => {
    const b = document.createElement('button');
    b.className = 'fpill' + (key === 'all' ? ' active' : '');
    b.dataset.cat = key;
    b.textContent = label;
    b.onclick = () => {
      state.logCat = key;
      cats.querySelectorAll('.fpill').forEach(x => x.classList.toggle('active', x.dataset.cat === key));
      reloadLogs();
    };
    cats.appendChild(b);
  });
  document.addEventListener('keydown', e => {
    if (e.key === 'Escape') document.querySelectorAll('.modal-bg.open').forEach(m => m.classList.remove('open'));
  });
  document.querySelectorAll('select[id^="n-"]').forEach(e => e.addEventListener('input', () => { state.namesDirty = true; }));
  document.querySelectorAll('[id^="l-"]').forEach(e => e.addEventListener('input', () => { state.logDirty = true; }));
  ['r-exp', 'r-drop', 'r-dil', 'r-dmg', 'r-points'].forEach(id => {
    document.getElementById(id).addEventListener('input', () => { state.ratesDirty = true; });
  });
}

async function loadStatus() {
  const s = await api('GET', '/api/status');
  state.status = s;
  document.getElementById('srv-name').textContent = s.server_name || '2Moons Server';
  document.getElementById('srv-dot').className = 'dot';
  document.getElementById('srv-uptime').textContent = 'Up ' + fmtUptime(s.uptime_s);
  document.getElementById('pill-online').textContent = s.online_count;
  document.getElementById('pill-chars').textContent = s.character_count;
  document.getElementById('pill-accs').textContent = s.account_count;
  document.getElementById('pill-guilds').textContent = s.guild_count;

  document.getElementById('k-online').textContent = s.online_count;
  document.getElementById('k-maps').textContent = (s.loaded_maps || []).length + ' maps loaded';
  document.getElementById('k-chars').textContent = s.character_count;
  document.getElementById('k-accs').textContent = s.account_count + ' accounts · ' + s.guild_count + ' guilds';
  document.getElementById('k-rates').textContent = s.rates.effective_exp + 'x EXP';
  document.getElementById('k-rates-sub').textContent =
    'Drop ' + s.rates.effective_drop + 'x · DIL ' + s.rates.effective_dil + 'x';
  document.getElementById('k-season').textContent = s.season ? s.season.toUpperCase() : 'Default';
  const df = s.deadfront;
  document.getElementById('k-df').textContent = df ? ('Dead Front: ' + (df.phase || 'idle')) : 'Dead Front: N/A';

  if (!state.namesDirty) for (const k in s.names) document.getElementById('n-' + k).value = String(s.names[k]);
  if (!state.logDirty) for (const k in s.log) document.getElementById('l-' + k).value = String(s.log[k]);
  if (!state.ratesDirty) {
    document.getElementById('r-exp').value = s.rates.exp;
    document.getElementById('r-drop').value = s.rates.drop;
    document.getElementById('r-dil').value = s.rates.dil;
    document.getElementById('r-dmg').value = s.rates.dmg;
    document.getElementById('r-points').value = s.rates.points;
  }
  document.getElementById('r-effective').textContent =
    `Effective (including active events): EXP ${s.rates.effective_exp}x · Drop ${s.rates.effective_drop}x · DIL ${s.rates.effective_dil}x`;

  if (df) renderDeadFront(df);
}

async function loadPlaces() {
  const d = await api('GET', '/api/places');
  state.places = d.places || [];
  fillPlaces('ed-preset'); fillPlaces('gr-warp');
}

// A number finds the map with exactly this ID, other text the places whose name, region or portals contain it (or else all of its words).
function findPlaces(query) {
  const q = query.trim().toLowerCase();
  const all = state.places.map((p, i) => [p, i]);
  if (!q) return all;
  if (/^[0-9]+$/.test(q)) return all.filter(([p]) => p.map === Number(q));
  const hits = all.filter(([p]) => p.label.toLowerCase().includes(q));
  return hits.length ? hits : all.filter(([p]) => q.split(/[ ]+/).every(w => p.label.toLowerCase().includes(w)));
}

function fillPlaces(id) {
  const sel = document.getElementById(id), was = sel.value;
  const hits = findPlaces(document.getElementById(id + '-q').value);
  sel.innerHTML = `<option value="">${hits.length ? `-- Choose a location (${hits.length}) --` : 'No matching locations'}</option>` +
    hits.map(([p, i]) => `<option value="${i}">${esc(p.label)}</option>`).join('');
  sel.value = hits.some(([, i]) => String(i) === was) ? was : '';
}

async function loadChars() {
  const d = await api('GET', '/api/characters');
  state.chars = d.characters || [];
  renderChars();
  renderOverviewOnline();
}

function renderOverviewOnline() {
  const online = state.chars.filter(c => c.online);
  const tb = document.getElementById('ov-online-body');
  if (!online.length) {
    tb.innerHTML = '<tr><td colspan="7" class="muted">No players currently online.</td></tr>';
    return;
  }
  tb.innerHTML = online.map(c => `<tr>
    <td><strong>${esc(c.name)}</strong> ${c.gm ? '<span class="badge b-purple">GM</span>' : ''}</td>
    <td class="muted">${esc(c.account_name)}</td>
    <td>${esc(c.class_name)}</td>
    <td>${c.level}</td>
    <td class="mono">${c.map} (${c.x},${c.y})</td>
    <td class="mono">${fmtNum(c.money)}</td>
    <td class="row">
      <button class="btn btn-sm" onclick="openEdit(${c.id})">Edit</button>
      <button class="btn btn-sm" onclick="openItems(${c.id})">Items</button>
      <button class="btn btn-sm btn-primary" onclick="openGrant(${c.id})">Give</button>
      <button class="btn btn-sm btn-ok" onclick="quickCharAction(${c.id},'heal')">Heal</button>
      <button class="btn btn-sm btn-danger" onclick="quickCharAction(${c.id},'kick')">Kick</button>
    </td>
  </tr>`).join('');
}

function renderChars() {
  const q = (document.getElementById('char-search').value || '').toLowerCase();
  const onlyOn = document.getElementById('char-online-only').checked;
  const rows = state.chars.filter(c => {
    if (onlyOn && !c.online) return false;
    if (!q) return true;
    return c.name.toLowerCase().includes(q) || c.account_name.toLowerCase().includes(q)
      || c.class_name.toLowerCase().includes(q) || (c.guild_name || '').toLowerCase().includes(q);
  });
  const tb = document.getElementById('chars-body');
  if (!rows.length) {
    tb.innerHTML = '<tr><td colspan="9" class="muted">No matching characters.</td></tr>';
    return;
  }
  tb.innerHTML = rows.map(c => `<tr>
    <td>${c.online ? '<span class="badge b-green">Online</span>' : '<span class="badge b-gray">Offline</span>'}
        ${c.gm ? ' <span class="badge b-purple">GM</span>' : ''}
        ${c.banned ? ' <span class="badge b-red">Banned</span>' : ''}</td>
    <td><strong>${esc(c.name)}</strong>${c.guild_name ? `<div class="muted" style="font-size:11px;">[${esc(c.guild_name)}]</div>` : ''}</td>
    <td class="muted">${esc(c.account_name)}</td>
    <td>${esc(c.class_name)}</td>
    <td>${c.level}</td>
    <td class="mono">${fmtNum(c.money)}</td>
    <td class="mono">${fmtNum(c.dcoin)}</td>
    <td class="mono">${c.map} (${c.x},${c.y})</td>
    <td class="row">
      <button class="btn btn-sm" onclick="openEdit(${c.id})">Edit</button>
      <button class="btn btn-sm" onclick="openItems(${c.id})">Items</button>
      <button class="btn btn-sm btn-primary" onclick="openGrant(${c.id})">Give / Warp</button>
      ${c.online ? `<button class="btn btn-sm btn-danger" onclick="quickCharAction(${c.id},'kick')">Kick</button>` : ''}
    </td>
  </tr>`).join('');
}

async function loadAccounts() {
  const d = await api('GET', '/api/accounts');
  state.accounts = d.accounts || [];
  renderAccounts();
}

function renderAccounts() {
  const q = (document.getElementById('acc-search').value || '').toLowerCase();
  const rows = state.accounts.filter(a => !q || a.name.toLowerCase().includes(q));
  const tb = document.getElementById('accs-body');
  if (!rows.length) {
    tb.innerHTML = '<tr><td colspan="7" class="muted">No accounts found.</td></tr>';
    return;
  }
  tb.innerHTML = rows.map(a => `<tr>
    <td class="mono">${a.id}</td>
    <td><strong>${esc(a.name)}</strong></td>
    <td>${a.online ? '<span class="badge b-green">Online</span>' : '<span class="badge b-gray">Offline</span>'}</td>
    <td>${a.gm ? `<span class="badge b-purple">${esc(String(a.gm === true ? 'gm' : a.gm).toUpperCase())}</span>` : '<span class="badge b-gray">Player</span>'}</td>
    <td>${a.banned ? '<span class="badge b-red">Banned</span>' : '<span class="badge b-green">Active</span>'}</td>
    <td class="muted">${esc(a.ban_reason || '')}</td>
    <td class="row">
      <select class="btn btn-sm" title="Staff role" onchange="setRole(${a.id}, this.value)">
        ${[['', 'Player'], ['vgm', 'VGM'], ['opr', 'OPR'], ['gm', 'GM'], ['dev', 'DEV']].map(([v, t]) =>
          `<option value="${v}" ${(a.gm === true ? 'gm' : (a.gm || '')) === v ? 'selected' : ''}>${t}</option>`).join('')}
      </select>
      ${a.banned
        ? `<button class="btn btn-sm btn-ok" onclick="unbanAcc(${a.id})">Unban</button>`
        : `<button class="btn btn-sm btn-danger" onclick="openBan(${a.id}, '${esc(a.name)}')">Ban</button>`}
    </td>
  </tr>`).join('');
}

function settingField(key, name, s) {
  const id = `ce-${key}-${name}`, at = `id="${id}" data-ce="${key}" data-set="${name}"`;
  let f;
  if (s.kind === 'choice') f = `<select class="input" ${at}>${s.options.map(o =>
    `<option value="${esc(String(o.value))}" ${String(o.value) === String(s.value) ? 'selected' : ''}>${esc(o.label)}</option>`).join('')}</select>`;
  else if (s.kind === 'flag') f = `<input type="checkbox" ${at} ${s.value ? 'checked' : ''}>`;
  else if (s.kind === 'number') f = `<input class="input" type="number" step="any" min="${s.low ?? ''}" max="${s.high ?? ''}" ${at} value="${s.value}">`;
  else f = `<input class="input" type="text" ${at} value="${esc(String(s.value))}">`;
  return `<label for="${id}" title="${esc(s.help)}" style="display:flex; flex-direction:column; gap:4px; font-size:12px; min-width:150px;">
    <span class="muted">${esc(s.label)}</span>${f}</label>`;
}

function renderCustom(d) {
  document.getElementById('ce-folder').textContent = d.folder || '';
  const box = document.getElementById('custom-list');
  if (box.contains(document.activeElement) && document.activeElement.dataset.ce) return;   // somebody is filling in a setting
  const list = state.events.filter(e => e.kind === 'custom');
  const broken = Object.entries(d.broken || {}).map(([n, e]) => `<div class="ev-item"><div><strong>${esc(n)}</strong>
    <span class="badge b-red">Cannot be loaded</span><div class="muted" style="font-size:12px; margin-top:2px;">${esc(e)}</div></div></div>`).join('');
  box.innerHTML = list.map(e => {
    const fields = Object.entries(e.settings || {}).map(([n, s]) => settingField(e.key, n, s)).join('');
    const acts = e.active ? Object.entries(e.actions || {}).map(([n, l]) =>
      `<button class="btn btn-sm" onclick="eventAction('${e.key}', '${esc(n)}')">${esc(l)}</button>`).join('') : '';
    return `<div class="ev-item" style="flex-direction:column; align-items:stretch; gap:10px;">
      <div style="display:flex; justify-content:space-between; align-items:center; gap:12px;">
        <div><strong>${esc(e.name)}</strong> ${e.active ? '<span class="badge b-green">Active</span>' : '<span class="badge b-gray">Off</span>'}
          <span class="muted" style="font-size:11px;">${esc(e.file || '')}${e.version ? ' v' + esc(e.version) : ''}</span>
          <div class="muted" style="font-size:12px; margin-top:2px;">${esc(e.description)}</div>
          ${e.status ? `<div style="font-size:12px; margin-top:4px;">${esc(e.status)}</div>` : ''}
          ${e.error ? `<div style="font-size:12px; margin-top:4px; color:var(--red);">${esc(e.error)}</div>` : ''}</div>
        <button class="btn btn-sm ${e.active ? 'btn-danger' : 'btn-ok'}" onclick="toggleEvent('${e.key}', ${!e.active})">${e.active ? 'Disable' : 'Enable'}</button>
      </div>
      ${fields ? `<div class="row" style="flex-wrap:wrap; align-items:flex-end; gap:12px;">${fields}
        <button class="btn btn-sm btn-primary" onclick="saveEvent('${e.key}')">Save settings</button></div>` : ''}
      ${acts ? `<div class="row">${acts}</div>` : ''}
    </div>`;
  }).join('') + broken || '<p class="muted">No custom events are installed.</p>';
}

async function saveEvent(key) {
  const values = {};
  document.querySelectorAll(`[data-ce="${key}"]`).forEach(f => { values[f.dataset.set] = f.type === 'checkbox' ? f.checked : f.value; });
  try {
    const r = await api('POST', '/api/events/settings', { key, values });
    toast(r.message || 'Saved');
    if (document.activeElement) document.activeElement.blur();
    await loadEvents();
  } catch (e) { toast(e.message, 'err'); }
}

async function eventAction(key, action) {
  try {
    const r = await api('POST', '/api/events/action', { key, action });
    toast(r.message || 'Done');
    await loadEvents();
  } catch (e) { toast(e.message, 'err'); }
}

async function loadEvents(say) {
  const d = await api('GET', '/api/events');
  if (say === true) toast('Custom events: ' + d.events.filter(e => e.kind === 'custom').length);
  state.season = d.season;
  state.events = d.events || [];
  const seasons = [
    { key: 'none', name: 'Normal / None', desc: 'Standard world with no seasonal theme' },
    ...state.events.filter(e => e.kind === 'seasonal').map(e => ({ key: e.key, name: e.name, desc: e.description }))
  ];
  document.getElementById('season-grid').innerHTML = seasons.map(s => {
    const active = (state.season || 'none') === s.key;
    return `<button class="season-btn ${active ? 'active' : ''}" onclick="setSeason('${s.key}')">
      <div class="t">${esc(s.name)}</div>
      <div class="d">${esc(s.desc)}</div>
    </button>`;
  }).join('');

  renderCustom(d);
  const promos = state.events.filter(e => e.kind !== 'seasonal' && e.kind !== 'custom');
  document.getElementById('promo-list').innerHTML = promos.map(e => `<div class="ev-item">
    <div>
      <strong>${esc(e.name)}</strong> ${e.active ? '<span class="badge b-green">Active</span>' : '<span class="badge b-gray">Off</span>'}
      <div class="muted" style="font-size:12px; margin-top:2px;">${esc(e.description)}</div>
    </div>
    <button class="btn btn-sm ${e.active ? 'btn-danger' : 'btn-ok'}" onclick="toggleEvent('${e.key}', ${!e.active})">
      ${e.active ? 'Disable' : 'Enable'}
    </button>
  </div>`).join('');
}

function renderDeadFront(df) {
  const phase = String(df.phase || 'IDLE').toUpperCase();
  const badge = document.getElementById('df-phase-badge');
  badge.textContent = phase;
  badge.className = 'badge ' + (phase === 'IDLE' ? 'b-gray' : 'b-green');
  const runs = Object.values(df.active_runs || {});
  const runTxt = runs.length
    ? runs.map(r => `${r.tier} W${r.wave}/${r.total_waves} (${r.mobs_left} mobs)`).join(', ')
    : 'No active runs';
  document.getElementById('df-summary').textContent =
    `Remaining: ${df.remaining_s || 0}s · Registered: ${df.registered_count || 0} · ${runTxt}`;
  if (document.activeElement.id !== 'df-sched-min') {
    document.getElementById('df-sched-min').value = df.schedule_minutes || 0;
  }
}

async function loadGuilds() {
  const d = await api('GET', '/api/guilds');
  state.guilds = d.guilds || [];
  const tb = document.getElementById('guilds-body');
  if (!state.guilds.length) {
    tb.innerHTML = '<tr><td colspan="6" class="muted">No guilds exist yet.</td></tr>';
    return;
  }
  tb.innerHTML = state.guilds.map(g => `<tr>
    <td class="mono">${g.id}</td>
    <td><strong>${esc(g.name)}</strong></td>
    <td>${g.level}</td>
    <td>${(g.members || []).length}</td>
    <td class="muted">${esc(g.notice || '')}</td>
    <td><button class="btn btn-sm btn-danger" onclick="disbandGuild(${g.id}, '${esc(g.name)}')">Disband</button></td>
  </tr>`).join('');
}

// ---------- LOGS ----------
async function reloadLogs() {
  state.logLatestId = 0;
  state.logs = [];
  await pollLogs(true);
}

async function pollLogs(reset = false) {
  if (state.logPaused && !reset) return;
  const lvl = document.getElementById('log-level').value;
  const search = document.getElementById('log-search').value;
  const url = `/api/logs?category=${encodeURIComponent(state.logCat)}&level=${encodeURIComponent(lvl)}&search=${encodeURIComponent(search)}&since=${state.logLatestId}&limit=400`;
  const d = await api('GET', url);
  document.getElementById('pill-logs').textContent = d.latest_id || 0;
  if (reset) state.logs = d.logs || [];
  else if (d.logs && d.logs.length) state.logs = state.logs.concat(d.logs).slice(-600);
  state.logLatestId = d.latest_id || state.logLatestId;
  renderLogs();
}

function renderLogs() {
  const box = document.getElementById('log-box');
  if (!state.logs.length) {
    box.innerHTML = '<div class="muted" style="padding:12px;">No log entries match the current filter.</div>';
    return;
  }
  box.innerHTML = state.logs.map(l => `<div class="log-line lvl-${esc(l.level)}">
    <span class="log-ts">${esc(l.ts)}</span>
    <span class="badge log-cat ${CAT_BADGE[l.category] || 'b-gray'}">${esc(l.category)}</span>
    <span class="log-src" title="${esc(l.logger)}">${esc(l.logger)}</span>
    <span class="log-msg">${esc(l.message)}</span>
  </div>`).join('');
  if (document.getElementById('log-autoscroll').checked) {
    box.scrollTop = box.scrollHeight;
  }
}

function toggleLogPause() {
  state.logPaused = !state.logPaused;
  document.getElementById('btn-pause').textContent = state.logPaused ? 'Resume' : 'Pause';
}

async function clearLogs() {
  await api('POST', '/api/logs/clear');
  state.logs = [];
  renderLogs();
  toast('Log buffer cleared');
}

// ---------- ACTIONS ----------
function openModal(id) { document.getElementById(id).classList.add('open'); }
function closeModal(id) { document.getElementById(id).classList.remove('open'); }

function openEdit(cid) {
  const c = state.chars.find(x => x.id === cid);
  if (!c) return;
  document.getElementById('edit-title').textContent = `Edit ${c.name} (${c.class_name})`;
  document.getElementById('ed-id').value = c.id;
  for (const f of ['level','exp','money','dcoin','str','dex','con','spr','statpoint','skillpoint','hp','mp','map','x','y']) {
    document.getElementById('ed-' + f).value = c[f];
  }
  document.getElementById('ed-preset-q').value = '';
  document.getElementById('ed-preset').value = '';
  fillPlaces('ed-preset');
  openModal('modal-edit');
}

function applyEditPreset(idx) {
  if (idx === '') return;
  const p = state.places[Number(idx)];
  if (!p) return;
  document.getElementById('ed-map').value = p.map;
  document.getElementById('ed-x').value = p.x;
  document.getElementById('ed-y').value = p.y;
}

async function saveCharEdit() {
  const cid = document.getElementById('ed-id').value;
  const payload = {};
  for (const f of ['level','exp','money','dcoin','str','dex','con','spr','statpoint','skillpoint','hp','mp','map','x','y']) {
    payload[f] = Number(document.getElementById('ed-' + f).value);
  }
  try {
    await api('POST', `/api/character/${cid}`, payload);
    closeModal('modal-edit');
    toast('Character saved');
    await loadChars();
  } catch (e) { toast(e.message, 'err'); }
}

// ---------- ITEM VIEWER ----------
let iv = null, ivTab = 'bag:0', ivList = [];
const IV_BAGS = [['bag', 'Bag'], ['storage', 'Stash'], ['pet_bag', 'Pet bag']];
async function openItems(cid) {
  try { iv = await api('GET', `/api/character/${cid}/items`); } catch (e) { return toast(e.message, 'err'); }
  ivTab = 'bag:0';
  document.getElementById('iv-title').textContent = `${iv.name}: ${iv.online ? 'online' : 'offline'}, ${fmtNum(iv.money)} DIL, ${fmtNum(iv.storage_money)} DIL in the stash`;
  renderItems();
  openModal('modal-items');
}
function renderItems() {
  const [key, page] = ivTab.split(':'), g = iv[key];
  ivList = [...iv.equipment, ...g.items.filter(i => i.page === Number(page)), ...(iv.cursor ? [iv.cursor] : [])];
  document.getElementById('iv-worn').innerHTML = iv.equipment.map((i, n) => `<tr tabindex="0" onclick="showItem(${n})" onkeydown="if(event.key==='Enter')showItem(${n})">
    <td class="muted">${esc(i.slot)}</td><td class="g-${esc(i.grade)}">${esc(i.name)}${i.count ? ' x' + i.count : ''}</td></tr>`).join('')
    || '<tr><td class="muted">Nothing equipped.</td></tr>';
  document.getElementById('iv-tabs').innerHTML = IV_BAGS.flatMap(([k, label]) => Array.from({ length: iv[k].pages }, (_, p) => {
    const count = iv[k].items.filter(i => i.page === p).length;
    return `<button class="btn btn-sm" aria-pressed="${ivTab === k + ':' + p}" onclick="ivTab='${k}:${p}';renderItems()">${label}${iv[k].pages > 1 ? ' ' + (p + 1) : ''} (${count})</button>`;
  })).join('') + (iv.cursor ? `<button class="btn btn-sm" onclick="showItem(${ivList.length - 1})">On the cursor: ${esc(iv.cursor.name)}</button>` : '');
  const el = document.getElementById('iv-grid');
  el.style.gridTemplateColumns = `repeat(${g.w}, minmax(0, 1fr))`;
  let html = '';
  for (let y = 0; y < g.h; y++) for (let x = 0; x < g.w; x++) html += `<div class="iv-cell" style="grid-area:${y + 1}/${x + 1}"></div>`;
  ivList.forEach((i, n) => {
    if (i.page === undefined) return;
    html += `<button class="iv-item g-${esc(i.grade)}" id="iv-i${n}" title="${esc(i.name)}" style="grid-area:${i.y + 1}/${i.x + 1}/span ${i.h}/span ${i.w}" onclick="showItem(${n})">${esc(i.name)}${i.count ? `<b>${i.count}</b>` : ''}</button>`;
  });
  el.innerHTML = html;
  document.getElementById('iv-info').innerHTML = '<span class="muted">Click an item to see its details.</span>';
}
function showItem(n) {
  const i = ivList[n];
  document.querySelectorAll('.iv-item.sel').forEach(e => e.classList.remove('sel'));
  const cell = document.getElementById('iv-i' + n);
  if (cell) cell.classList.add('sel');
  const line = [`ID ${i.id}`, i.kind, i.level ? `level ${i.level}` : '', i.count ? `${fmtNum(i.count)} pieces` : ''].filter(Boolean).join(', ');
  const list = [...i.sockets.map(s => 'Socket: ' + (s || 'empty')), ...i.options];
  document.getElementById('iv-info').innerHTML = `<strong class="g-${esc(i.grade)}">${esc(i.name)}</strong><div class="muted">${esc(line)}</div>`
    + (list.length ? '<ul>' + list.map(s => `<li>${esc(s)}</li>`).join('') + '</ul>' : '');
}

function openGrant(cid) {
  document.getElementById('gr-warp-q').value = ''; document.getElementById('gr-warp').value = ''; fillPlaces('gr-warp');
  const c = state.chars.find(x => x.id === cid);
  if (!c) return;
  document.getElementById('grant-title').textContent = `Manage ${c.name} (Lv.${c.level})`;
  document.getElementById('gr-id').value = c.id;
  document.getElementById('gr-item').value = '';
  document.getElementById('item-results').classList.remove('open');
  openModal('modal-grant');
}

async function doGrant(action, inputId) {
  const cid = document.getElementById('gr-id').value;
  const amount = Number(document.getElementById(inputId).value || 0);
  try {
    const r = await api('POST', `/api/character/${cid}/action`, { action, amount });
    toast(r.message || 'Done');
    await loadChars();
  } catch (e) { toast(e.message, 'err'); }
}

async function doGiveItem() {
  const cid = document.getElementById('gr-id').value;
  const item = document.getElementById('gr-item').value.trim();
  const count = Number(document.getElementById('gr-count').value || 1);
  if (!item) return toast('Enter an item name or ID', 'err');
  try {
    const r = await api('POST', `/api/character/${cid}/action`, { action: 'give_item', item, count });
    toast(r.message || 'Item given');
    document.getElementById('item-results').classList.remove('open');
  } catch (e) { toast(e.message, 'err'); }
}

let itemTimer = null;
function searchItemsUI(q) {
  clearTimeout(itemTimer);
  const box = document.getElementById('item-results');
  if (!q.trim()) { box.classList.remove('open'); return; }
  itemTimer = setTimeout(async () => {
    try {
      const d = await api('GET', '/api/items/search?q=' + encodeURIComponent(q.trim()));
      const items = d.items || [];
      if (!items.length) { box.classList.remove('open'); return; }
      box.innerHTML = items.map(it => `<div class="item-opt" onclick="pickItem(${it.id})">
        <span><strong>${esc(it.name)}</strong></span>
        <span class="muted mono">#${it.id} · Lv.${it.reqlv}</span>
      </div>`).join('');
      box.classList.add('open');
    } catch (_) {}
  }, 160);
}

function pickItem(id) {
  document.getElementById('gr-item').value = String(id);
  document.getElementById('item-results').classList.remove('open');
}

async function doPresetWarp() {
  const cid = document.getElementById('gr-id').value;
  const pick = document.getElementById('gr-warp').value;
  const p = pick === '' ? null : state.places[Number(pick)];
  if (!p) { toast('Choose a location first', 'err'); return; }
  try {
    const r = await api('POST', `/api/character/${cid}/action`, { action: 'teleport', map: p.map, x: p.x, y: p.y });
    toast(r.message || 'Teleported');
    await loadChars();
  } catch (e) { toast(e.message, 'err'); }
}

async function doSimpleCharAction(action) {
  await quickCharAction(document.getElementById('gr-id').value, action);
}

async function quickCharAction(cid, action) {
  try {
    const r = await api('POST', `/api/character/${cid}/action`, { action });
    toast(r.message || 'Done');
    await loadChars();
  } catch (e) { toast(e.message, 'err'); }
}

function openBan(aid, name) {
  document.getElementById('ban-title').textContent = 'Ban Account: ' + name;
  document.getElementById('ban-aid').value = aid;
  document.getElementById('ban-reason').value = '';
  openModal('modal-ban');
}

async function confirmBan() {
  const aid = document.getElementById('ban-aid').value;
  const reason = document.getElementById('ban-reason').value.trim();
  try {
    const r = await api('POST', `/api/account/${aid}/ban`, { banned: true, reason });
    closeModal('modal-ban');
    toast(`Account banned (kicked ${r.kicked} online session(s))`);
    await Promise.all([loadAccounts(), loadChars()]);
  } catch (e) { toast(e.message, 'err'); }
}

async function unbanAcc(aid) {
  try {
    await api('POST', `/api/account/${aid}/ban`, { banned: false, reason: '' });
    toast('Account unbanned');
    await Promise.all([loadAccounts(), loadChars()]);
  } catch (e) { toast(e.message, 'err'); }
}

async function setRole(aid, role) {
  try {
    await api('POST', `/api/account/${aid}/role`, { role });
    toast(`Account role set to ${role ? role.toUpperCase() : 'Player'}`);
    await Promise.all([loadAccounts(), loadChars()]);
  } catch (e) { toast('Role change failed: ' + e.message, 'err'); }
}
async function toggleGM(aid, gm) {
  try {
    await api('POST', `/api/account/${aid}/gm`, { gm });
    toast(gm ? 'Promoted to GM' : 'Demoted to Player');
    await Promise.all([loadAccounts(), loadChars()]);
  } catch (e) { toast(e.message, 'err'); }
}

async function setSeason(season) {
  try {
    const r = await api('POST', '/api/events/season', { season });
    toast(r.message || 'Season updated');
    await Promise.all([loadEvents(), loadStatus()]);
  } catch (e) { toast(e.message, 'err'); }
}

async function toggleEvent(key, active) {
  try {
    const r = await api('POST', '/api/events/toggle', { key, active });
    toast(r.message || 'Event updated');
    await Promise.all([loadEvents(), loadStatus()]);
  } catch (e) { toast(e.message, 'err'); }
}

async function dfAction(action, phase) {
  try {
    const r = await api('POST', '/api/deadfront/action', { action, phase });
    toast(r.message || 'Dead Front updated');
    if (r.status) renderDeadFront(r.status);
    await loadStatus();
  } catch (e) { toast(e.message, 'err'); }
}

async function dfSchedule() {
  const minutes = Number(document.getElementById('df-sched-min').value || 0);
  try {
    const r = await api('POST', '/api/deadfront/action', { action: 'schedule', minutes });
    toast(r.message || 'Schedule saved');
    if (r.status) renderDeadFront(r.status);
  } catch (e) { toast(e.message, 'err'); }
}

async function disbandGuild(gid, name) {
  if (!confirm(`Disband guild "${name}"? This cannot be undone.`)) return;
  try {
    const r = await api('POST', `/api/guild/${gid}/disband`, {});
    toast(r.message || 'Guild disbanded');
    await Promise.all([loadGuilds(), loadChars(), loadStatus()]);
  } catch (e) { toast(e.message, 'err'); }
}

async function saveNames() {
  try {
    const body = {};
    document.querySelectorAll('select[id^="n-"]').forEach(e => { body[e.id.slice(2)] = e.value; });
    const r = await api('POST', '/api/names', body);
    if (!r.ok) throw new Error(r.error);
    state.namesDirty = false;
    toast('Name display updated');
    await loadStatus();
  } catch (e) { toast(e.message, 'err'); }
}

async function saveLog() {
  try {
    const body = {};
    document.querySelectorAll('[id^="l-"]').forEach(e => { body[e.id.slice(2)] = e.value; });
    const r = await api('POST', '/api/log', body);
    if (!r.ok) throw new Error(r.error);
    state.logDirty = false;
    toast('Server log updated');
    await loadStatus();
  } catch (e) { toast(e.message, 'err'); }
}

async function saveRates() {
  try {
    await api('POST', '/api/rates', {
      exp: Number(document.getElementById('r-exp').value),
      drop: Number(document.getElementById('r-drop').value),
      dil: Number(document.getElementById('r-dil').value),
      dmg: Number(document.getElementById('r-dmg').value),
      points: Number(document.getElementById('r-points').value),
    });
    state.ratesDirty = false;
    toast('Server rates updated');
    await loadStatus();
  } catch (e) { toast(e.message, 'err'); }
}

async function sendAnnounce(inputId) {
  const el = document.getElementById(inputId);
  const text = el.value.trim();
  if (!text) return toast('Enter an announcement first', 'err');
  try {
    const r = await api('POST', '/api/announce', { text });
    el.value = '';
    toast(r.message || 'Announcement sent');
  } catch (e) { toast(e.message, 'err'); }
}

async function refreshAll() {
  try {
    if (!state.places.length) await loadPlaces();      // once: what is typed and chosen in the lists stays
    await Promise.all([loadStatus(), loadChars(), loadAccounts()]);
    if (state.tab === 'events') await loadEvents();
    if (state.tab === 'guilds') await loadGuilds();
    await pollLogs(false);
    document.getElementById('sync-note').textContent = 'Synced ' + new Date().toLocaleTimeString();
  } catch (e) {
    document.getElementById('srv-dot').className = 'dot off';
    document.getElementById('sync-note').textContent = 'Disconnected';
  }
}

initNav();
refreshAll();
setInterval(refreshAll, 2500);
</script>
</body>
</html>
"""
