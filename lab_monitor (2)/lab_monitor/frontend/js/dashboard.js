/**
 * dashboard.js — Lab Network Monitor
 * Handles: auth guard, system search, chip grid, stats row.
 */

const token = sessionStorage.getItem("lm_token");
if (!token) window.location.href = "login.html";

const admin = JSON.parse(sessionStorage.getItem("lm_admin") || "{}");
const welcomeEl = document.getElementById("welcomeText");
if (welcomeEl) {
  welcomeEl.textContent = admin.full_name
    ? `Signed in as ${admin.full_name}`
    : admin.email
    ? `Signed in as ${admin.email}`
    : "Admin Dashboard";
}

document.getElementById("logoutBtn").addEventListener("click", () => {
  sessionStorage.clear();
  window.location.href = "login.html";
});

const errorBox = document.getElementById("errorBox");
const systemForm = document.getElementById("systemForm");

// ---- Search form submit ----
systemForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const input = document.getElementById("systemNumber").value.trim();
  if (!input) return;

  errorBox.classList.remove("show");
  const btn = document.getElementById("continueBtn");
  const label = document.getElementById("continueBtnLabel");
  btn.disabled = true;
  label.textContent = "Looking up…";

  try {
    const res = await fetch(
      `${API_BASE}/systems/lookup/${encodeURIComponent(input)}`,
      { headers: { Authorization: `Bearer ${token}` } }
    );
    const data = await res.json();
    if (res.status === 401) { sessionStorage.clear(); window.location.href = "login.html"; return; }
    if (!res.ok) throw new Error(data.error || "System not found");

    sessionStorage.setItem("lm_system", data.system_number);
    window.location.href = "details.html";
  } catch (err) {
    errorBox.textContent = "⚠ " + err.message;
    errorBox.classList.add("show");
  } finally {
    btn.disabled = false;
    label.textContent = "View Report →";
  }
});

// ---- Relative time helper ----
function relativeTime(isoString) {
  if (!isoString) return null;
  const d = new Date(isoString);
  const diffMs = Date.now() - d.getTime();
  const diffMin = Math.floor(diffMs / 60000);
  if (diffMin < 1) return "just now";
  if (diffMin < 60) return `${diffMin}m ago`;
  const diffH = Math.floor(diffMin / 60);
  if (diffH < 24) return `${diffH}h ago`;
  const diffD = Math.floor(diffH / 24);
  return `${diffD}d ago`;
}

// ---- Status dot by age ----
function statusDot(lastReported) {
  if (!lastReported) return '<span class="dot dot-red" title="Never reported"></span>';
  const diffH = (Date.now() - new Date(lastReported).getTime()) / 3600000;
  if (diffH < 1) return '<span class="dot dot-green" title="Reported < 1h ago"></span>';
  if (diffH < 24) return '<span class="dot dot-amber" title="Reported < 24h ago"></span>';
  return '<span class="dot dot-red" title="Stale (> 24h)"></span>';
}

// ---- Load systems list ----
async function loadSystems() {
  const chipWrap = document.getElementById("systemChips");
  const countEl = document.getElementById("systemCount");

  try {
    const res = await fetch(`${API_BASE}/systems`, {
      headers: { Authorization: `Bearer ${token}` },
    });
    if (res.status === 401) { sessionStorage.clear(); window.location.href = "login.html"; return; }
    if (!res.ok) throw new Error("Failed to load systems");

    const systems = await res.json();

    // ---- Stats ----
    const total = systems.length;
    const now = Date.now();
    const recentCount = systems.filter(s => s.last_reported && (now - new Date(s.last_reported).getTime()) < 3600000).length;
    const staleCount = systems.filter(s => !s.last_reported || (now - new Date(s.last_reported).getTime()) > 86400000).length;

    document.getElementById("statTotal").textContent = total;
    document.getElementById("statRecent").textContent = recentCount;
    document.getElementById("statStale").textContent = staleCount;
    countEl.textContent = `${total} system${total !== 1 ? "s" : ""} registered`;

    // ---- Chips ----
    if (!total) {
      chipWrap.innerHTML = `<div class="no-systems">No systems registered yet. Run <code>agent.py</code> on a lab machine to add it.</div>`;
      return;
    }

    chipWrap.innerHTML = "";
    systems.forEach((s) => {
      const chip = document.createElement("div");
      chip.className = "sys-chip";
      const rel = relativeTime(s.last_reported);
      chip.innerHTML = `
        <div class="chip-status">${statusDot(s.last_reported)}</div>
        <div class="chip-number">${escHtml(s.system_number)}</div>
        <div class="chip-ip font-mono">${s.ip_address ?? "no IP"}</div>
        <div class="chip-hostname">${s.hostname ? escHtml(s.hostname) : ""}</div>
        ${rel ? `<div class="last-seen">${rel}</div>` : ""}
      `;
      chip.title = `Click to view full report for ${s.system_number}`;
      chip.addEventListener("click", () => {
        sessionStorage.setItem("lm_system", s.system_number);
        window.location.href = "details.html";
      });
      chipWrap.appendChild(chip);
    });
  } catch (err) {
    chipWrap.innerHTML = "";
    countEl.textContent = "Error";
    errorBox.textContent = "⚠ Could not load system list — is the backend running?";
    errorBox.classList.add("show");
    document.getElementById("statTotal").textContent = "—";
    document.getElementById("statRecent").textContent = "—";
    document.getElementById("statStale").textContent = "—";
  }
}

function escHtml(s) {
  const d = document.createElement("div");
  d.textContent = s;
  return d.innerHTML;
}

loadSystems();
