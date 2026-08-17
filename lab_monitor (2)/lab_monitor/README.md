# Lab Network Monitoring System

A complete system to track every machine in your lab: who used it, when, and
what's installed on it — with a dark-theme admin dashboard.

## What's Included

```
lab_monitor/
├── backend/          Flask + MySQL API
│   ├── app.py            Main API server
│   ├── db.py              MySQL connection pool
│   ├── config.py          Loads settings from .env
│   ├── schema.sql          Database schema (run this first)
│   ├── create_admin.py     CLI to create your first admin login
│   ├── requirements.txt
│   └── .env.example        Copy to .env and fill in
│
├── agent/             Runs on EACH of your 8-10 lab PCs
│   ├── agent.py            Collects OS/software/login-user data & reports it
│   └── agent_config.json   Per-machine settings (system number, etc.)
│
└── frontend/           Dark-theme admin web UI
    ├── login.html         Admin email + password login
    ├── dashboard.html     Enter/select a system number
    ├── details.html       Choose what data to view (OS / software / logins / all)
    ├── css/style.css
    └── js/ (config.js, login.js, dashboard.js, details.js)
```

## How It Works

1. **Each lab PC** runs `agent.py` on a schedule (e.g. every login, or every
   few hours via Task Scheduler / cron). It collects hardware info, OS info,
   installed software, and the currently logged-in user + login time, then
   POSTs it to your backend.
2. **The backend** stores everything in your **Supabase (PostgreSQL)**
   database, keyed by each machine's unique `system_number` (e.g. `LAB-01`
   ... `LAB-10`).
3. **The admin** logs into the dark-theme dashboard, enters a system number
   or IP address, and picks what to view: OS/hardware, installed software,
   login history, or everything at once (loads automatically).

## Setup Steps

### 1. Create your Supabase project & database
1. Go to [supabase.com](https://supabase.com), create a free project.
2. Open **SQL Editor** in the Supabase dashboard, paste the contents of
   `backend/schema.sql`, and run it. This creates all four tables.
3. Go to **Project Settings → Database → Connection parameters** and note:
   host, port (usually `5432`), user (usually `postgres`), password (the one
   you set when creating the project), and database name (usually `postgres`).

### 2. Backend
```bash
cd backend
python -m venv venv && source venv/bin/activate    # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env      # then edit .env with your Supabase connection details
python create_admin.py    # create your first admin login (email + password)
python app.py             # starts the API on http://localhost:5000
```

### 3. Frontend
No build step needed — it's plain HTML/CSS/JS.
- Open `frontend/js/config.js` and set `API_BASE` to your backend's address
  (e.g. `http://192.168.1.50:5000/api` if the backend runs on another machine).
- Serve the `frontend/` folder with any static server, e.g.:
  ```bash
  cd frontend
  python -m http.server 8080
  ```
- Visit `http://localhost:8080/login.html`

### 4. Agent (install on each of the 8-10 lab machines)
```bash
cd agent
pip install psutil requests
```
Edit `agent_config.json` on each machine:
```json
{
  "system_number": "LAB-01",
  "location": "Lab Room A - Bench 1",
  "backend_url": "http://YOUR_SERVER_IP:5000",
  "agent_api_key": "same value as AGENT_API_KEY in backend/.env"
}
```
Then schedule it to run automatically:
- **Windows:** Task Scheduler → trigger "At log on" and/or every few hours →
  action: `python C:\path\to\agent.py`
- **Linux:** cron, e.g. `*/30 * * * * /usr/bin/python3 /path/to/agent.py`

Give each of your 8-10 machines a distinct `system_number` (LAB-01 … LAB-10).

## Security Notes Before Going Live
- Change every placeholder secret in `backend/.env` (`JWT_SECRET`,
  `AGENT_API_KEY`) and in each machine's `agent_config.json`.
- Run the backend behind HTTPS if it's reachable outside your lab's local
  network (e.g. via a reverse proxy like nginx + Let's Encrypt).
- Restrict `CORS` in `app.py` to your actual frontend origin instead of `*`
  once you're done testing.
- Since this logs individual users' login times, tell lab users their
  activity and installed software are monitored (a short notice or login
  banner is standard practice).

## Extending This
- Add a `location` filter or search bar on the dashboard.
- Add CSV/PDF export buttons on the details page.
- Add a background job that flags newly-installed software so you get an
  alert instead of having to check manually.
- Add "logout" tracking by having the agent detect session end (more complex
  — requires an OS-level hook rather than a periodic poll).
