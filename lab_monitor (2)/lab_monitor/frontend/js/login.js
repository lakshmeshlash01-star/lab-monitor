/**
 * login.js — Lab Network Monitor
 * Handles admin authentication against the Flask backend.
 */

const form = document.getElementById("loginForm");
const errorBox = document.getElementById("errorBox");
const loginBtn = document.getElementById("loginBtn");
const btnLabel = document.getElementById("btnLabel");

// Already signed in — jump straight to dashboard
if (sessionStorage.getItem("lm_token")) {
  window.location.href = "dashboard.html";
}

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  errorBox.classList.remove("show");
  loginBtn.disabled = true;
  if (btnLabel) btnLabel.textContent = "Signing in…";

  const email    = document.getElementById("email").value.trim();
  const password = document.getElementById("password").value;

  try {
    const res = await fetch(`${API_BASE}/auth/login`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, password }),
    });

    const data = await res.json();

    if (!res.ok) {
      throw new Error(data.error || "Login failed. Check your email and password.");
    }

    sessionStorage.setItem("lm_token", data.token);
    sessionStorage.setItem("lm_admin", JSON.stringify(data.admin));
    window.location.href = "dashboard.html";

  } catch (err) {
    errorBox.textContent = "⚠ " + err.message;
    errorBox.classList.add("show");
  } finally {
    loginBtn.disabled = false;
    if (btnLabel) btnLabel.textContent = "Sign In →";
  }
});
