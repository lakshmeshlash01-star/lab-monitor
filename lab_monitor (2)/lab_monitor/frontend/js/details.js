/**
 * details.js — Lab Network Monitor
 * Handles: full system report rendering, filter pills, software search/sort,
 *          datetime formatting, auth guard.
 */

const token = sessionStorage.getItem("lm_token");
const systemNumber = sessionStorage.getItem("lm_system");

if (!token) { window.location.href = "login.html"; }
if (!systemNumber) { window.location.href = "dashboard.html"; }

// ---- DOM refs ----
document.getElementById("systemBadge").textContent = systemNumber;
document.getElementById("systemTitle").textContent = `System: ${systemNumber}`;
document.getElementById("pageHeading").textContent = `Report — ${systemNumber}`;

document.getElementById("logoutBtn").addEventListener("click", () => {
  sessionStorage.clear();
  window.location.href = "login.html";
});

document.getElementById("backLink").addEventListener("click", (e) => {
  e.preventDefault();
  window.location.href = "dashboard.html";
});

const resultArea = document.getElementById("resultArea");

// ---- Active filter state ----
let activeFilter = "all";
let cachedData = null;  // cache API response to avoid re-fetching on filter switch

// ---- Filter pill click handlers ----
document.querySelectorAll(".filter-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    activeFilter = btn.dataset.type;
    document.querySelectorAll(".filter-btn").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    if (cachedData) renderView(activeFilter, cachedData);
  });
});

// ---- Helpers ----
function escHtml(s) {
  if (s == null) return "—";
  const d = document.createElement("div");
  d.textContent = String(s);
  return d.innerHTML;
}

function fmtDate(isoStr) {
  if (!isoStr) return "—";
  try {
    const d = new Date(isoStr);
    return d.toLocaleString(undefined, {
      year: "numeric", month: "short", day: "2-digit",
      hour: "2-digit", minute: "2-digit", hour12: true,
    });
  } catch { return isoStr; }
}

function fmtDateShort(isoStr) {
  if (!isoStr) return "—";
  try {
    const d = new Date(isoStr);
    return d.toLocaleString(undefined, {
      month: "short", day: "2-digit",
      hour: "2-digit", minute: "2-digit", hour12: true,
    });
  } catch { return isoStr; }
}

function sessionDuration(loginStr, logoutStr) {
  if (!loginStr || !logoutStr) return null;
  const diffMs = new Date(logoutStr) - new Date(loginStr);
  if (isNaN(diffMs) || diffMs < 0) return null;
  const mins = Math.floor(diffMs / 60000);
  if (mins < 60) return `${mins}m`;
  const h = Math.floor(mins / 60);
  const m = mins % 60;
  return `${h}h ${m}m`;
}

// ---- Render: OS + Hardware ----
function renderOS(sys) {
  const fields = [
    { k: "System Number", v: sys.system_number, mono: false },
    { k: "Hostname", v: sys.hostname },
    { k: "Operating System", v: sys.os_name },
    { k: "OS Version", v: sys.os_version },
    { k: "CPU", v: sys.cpu },
    { k: "RAM", v: sys.ram },
    { k: "Disk", v: sys.disk },
    { k: "IP Address", v: sys.ip_address, mono: true },
    { k: "MAC Address", v: sys.mac_address, mono: true },
    { k: "Location", v: sys.location },
    { k: "Last Reported", v: fmtDate(sys.last_reported) },
  ];
  return `
    <div class="section-card card-blue result-panel">
      <div class="section-card-title">
        <div class="section-icon blue">🖥️</div>
        OS &amp; Hardware
      </div>
      <div class="info-grid">
        ${fields.map(f => `
          <div class="info-item">
            <div class="k">${escHtml(f.k)}</div>
            <div class="v ${f.mono ? "mono" : ""}">${f.v ? escHtml(f.v) : "—"}</div>
          </div>
        `).join("")}
      </div>
    </div>
  `;
}

// ---- Render: Software ----
function renderSoftware(list, searchId = "swSearch") {
  if (!list.length) {
    return `
      <div class="section-card card-purple result-panel">
        <div class="section-card-title">
          <div class="section-icon purple">📦</div>
          Installed Software
          <span class="section-count">0 packages</span>
        </div>
        <div class="empty-state">
          <div class="empty-icon">📦</div>
          <div class="empty-title">No software records</div>
          <div class="empty-sub">The agent hasn't reported software data for this system yet.</div>
        </div>
      </div>`;
  }

  const rows = list.map((s, i) => `
    <tr data-idx="${i}">
      <td title="${escHtml(s.name)}">${escHtml(s.name)}</td>
      <td class="mono">${escHtml(s.version)}</td>
      <td>${escHtml(s.publisher)}</td>
      <td class="mono">${escHtml(s.install_date)}</td>
    </tr>
  `).join("");

  return `
    <div class="section-card card-purple result-panel">
      <div class="section-card-title">
        <div class="section-icon purple">📦</div>
        Installed Software
        <span class="section-count" id="swCount">${list.length} package${list.length !== 1 ? "s" : ""}</span>
      </div>
      <div class="table-controls">
        <input
          type="text"
          class="table-filter-input"
          id="${searchId}"
          placeholder="Filter by name, publisher, version…"
          autocomplete="off"
          spellcheck="false"
        />
        <span class="table-count" id="swFiltered">${list.length} shown</span>
      </div>
      <div class="table-wrap">
        <table id="swTable">
          <thead>
            <tr>
              <th class="sortable" data-col="0">Name</th>
              <th class="sortable" data-col="1">Version</th>
              <th class="sortable" data-col="2">Publisher</th>
              <th class="sortable" data-col="3">Install Date</th>
            </tr>
          </thead>
          <tbody id="swBody">${rows}</tbody>
        </table>
      </div>
    </div>`;
}

// ---- Software live filter + sort ----
function attachSoftwareInteractivity(list, searchId = "swSearch") {
  const input = document.getElementById(searchId);
  const tbody = document.getElementById("swBody");
  const countEl = document.getElementById("swFiltered");
  if (!input || !tbody) return;

  let sortCol = -1, sortDir = 1;

  function applyFilter() {
    const q = input.value.toLowerCase();
    const rows = tbody.querySelectorAll("tr");
    let shown = 0;
    rows.forEach((row) => {
      const text = row.textContent.toLowerCase();
      const match = !q || text.includes(q);
      row.style.display = match ? "" : "none";
      if (match) shown++;
    });
    if (countEl) countEl.textContent = `${shown} shown`;
  }

  input.addEventListener("input", applyFilter);

  // Sort columns
  document.querySelectorAll("#swTable th.sortable").forEach((th) => {
    th.addEventListener("click", () => {
      const col = parseInt(th.dataset.col);
      if (sortCol === col) sortDir = -sortDir;
      else { sortCol = col; sortDir = 1; }

      document.querySelectorAll("#swTable th").forEach(h => {
        h.classList.remove("sort-asc", "sort-desc");
      });
      th.classList.add(sortDir === 1 ? "sort-asc" : "sort-desc");

      const rows = Array.from(tbody.querySelectorAll("tr"));
      rows.sort((a, b) => {
        const aText = a.querySelectorAll("td")[col]?.textContent ?? "";
        const bText = b.querySelectorAll("td")[col]?.textContent ?? "";
        return aText.localeCompare(bText, undefined, { numeric: true }) * sortDir;
      });
      rows.forEach(r => tbody.appendChild(r));
      applyFilter(); // re-apply current filter after sort
    });
  });
}

// ---- Render: Sessions ----
function renderSessions(list) {
  if (!list.length) {
    return `
      <div class="section-card card-green result-panel">
        <div class="section-card-title">
          <div class="section-icon green">👤</div>
          User Login History
          <span class="section-count">0 sessions</span>
        </div>
        <div class="empty-state">
          <div class="empty-icon">🕐</div>
          <div class="empty-title">No login history</div>
          <div class="empty-sub">No user sessions have been recorded for this system yet.</div>
        </div>
      </div>`;
  }

  const rows = list.map(s => {
    const duration = sessionDuration(s.login_time, s.logout_time);
    const stillActive = !s.logout_time;
    return `
      <tr>
        <td><strong>${escHtml(s.username)}</strong></td>
        <td class="mono">${fmtDateShort(s.login_time)}</td>
        <td class="mono">${s.logout_time ? fmtDateShort(s.logout_time) : '<span class="text-green">● Active now</span>'}</td>
        <td class="mono">${duration ? duration : stillActive ? "—" : "—"}</td>
      </tr>
    `;
  }).join("");

  return `
    <div class="section-card card-green result-panel">
      <div class="section-card-title">
        <div class="section-icon green">👤</div>
        User Login History
        <span class="section-count">${list.length} session${list.length !== 1 ? "s" : ""}</span>
      </div>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Username</th>
              <th>Login</th>
              <th>Logout</th>
              <th>Duration</th>
            </tr>
          </thead>
          <tbody>${rows}</tbody>
        </table>
      </div>
    </div>`;
}

// ---- Update top-bar metadata badges ----
function updateMetaBadges(sys) {
  const reportBadge = document.getElementById("reportTimeBadge");
  const ipBadge = document.getElementById("ipBadge");

  if (sys.last_reported) {
    reportBadge.textContent = `Last seen: ${fmtDate(sys.last_reported)}`;
    reportBadge.style.display = "inline-flex";
  }
  if (sys.ip_address) {
    ipBadge.textContent = sys.ip_address;
    ipBadge.style.display = "inline-flex";
  }
  if (sys.system_number) {
    document.getElementById("pageHeading").textContent = `Report — ${sys.system_number}`;
    document.title = `Lab Monitor — ${sys.system_number}`;
  }
}

// ---- Main render dispatcher ----
function renderView(type, data) {
  let html = "";

  if (type === "os") {
    html = renderOS(data.system);
  } else if (type === "software") {
    html = renderSoftware(data.software);
  } else if (type === "sessions") {
    html = renderSessions(data.sessions);
  } else {
    // all — full report
    html = renderOS(data.system) + renderSoftware(data.software, "swSearch") + renderSessions(data.sessions);
  }

  resultArea.innerHTML = html;

  // Attach interactivity after DOM is updated
  if (type === "software" || type === "all") {
    attachSoftwareInteractivity(data.software, "swSearch");
  }
}

// ---- Fetch from API ----
async function fetchAll() {
  // Show loading skeleton while fetching
  resultArea.innerHTML = `
    <div class="section-card card-blue">
      <div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(200px,1fr));gap:12px;">
        ${Array(6).fill('<div class="skeleton-box"></div>').join("")}
      </div>
    </div>
    <div class="section-card card-purple">
      ${Array(4).fill('<div class="skeleton-line"></div>').join("")}
    </div>
  `;

  try {
    const res = await fetch(
      `${API_BASE}/systems/${encodeURIComponent(systemNumber)}/all`,
      { headers: { Authorization: `Bearer ${token}` } }
    );
    if (res.status === 401) { sessionStorage.clear(); window.location.href = "login.html"; return; }
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Failed to load system data");

    cachedData = data;
    updateMetaBadges(data.system);
    renderView(activeFilter, cachedData);

  } catch (err) {
    resultArea.innerHTML = `
      <div class="section-card">
        <div class="error-msg show">⚠ ${escHtml(err.message)}</div>
        <p style="color:#64748b;font-size:13px;margin-top:10px;">
          Make sure the backend is running (<code>python app.py</code>) and your <code>config.js</code> points to it.
        </p>
      </div>`;
  }
}

// ---- Boot ----
fetchAll();
