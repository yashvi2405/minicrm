# MiniCRM

MiniCRM is a student-enquiry and admissions CRM. Students can send a public
enquiry and, after verifying their email, track matching enquiries. Employees
manage their assigned leads and follow-ups; administrators manage the full
workspace, including team members, lead assignments, imports, and analytics.

The application is a React single-page frontend backed by a FastAPI JSON API.
It currently stores data in SQLite; PostgreSQL and Redis are not part of the
current stack.

## Project structure

```text
crm/
├── backend/
│   ├── app/
│   │   ├── dependencies/    # Database and authenticated-user dependencies
│   │   ├── models/          # SQLAlchemy entities
│   │   ├── routers/         # Auth, leads, employees, analytics, public and student APIs
│   │   ├── schemas/         # Pydantic request and response schemas
│   │   ├── services/        # Shared lead/query logic
│   │   ├── config.py        # Environment-based settings
│   │   ├── create_admin.py  # Interactive administrator creation
│   │   ├── database.py      # SQLite engine and session setup
│   │   ├── main.py          # FastAPI app and frontend hosting
│   │   └── security.py      # Password hashing, cookies and CSRF
│   ├── tests/               # Isolated API and database tests
│   └── requirements.txt     # Python dependencies
├── frontend/
│   ├── public/              # Static assets and synthetic sample CSV
│   ├── src/
│   │   ├── components/      # Shared CRM UI
│   │   ├── pages/           # Landing, staff, enquiry and student portal pages
│   │   ├── App.jsx          # Client routes and staff role redirects
│   │   ├── api.js           # Fetch and CSRF helper
│   │   └── styles.css       # Application styles
│   ├── index.html
│   ├── package.json
│   ├── package-lock.json
│   └── vite.config.js       # Vite development server and API proxy
├── .env.example             # Safe environment-variable template
├── .gitignore
└── README.md
```

At runtime, SQLite creates `minicrm.db` in the project root. Local `.env` files,
databases, virtual environments, dependency folders, and build output are
excluded from Git; use `.env.example` as the template.

## Run locally (PowerShell)

Run commands from the project root so `.env` and the default SQLite database
resolve consistently. Python 3.11+ and Node.js are required.

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r .\backend\requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Set a unique `SECRET_KEY` in `.env`. For local HTTP development, use
`COOKIE_SECURE=false`; set it to `true` behind HTTPS in production. Keep `.env`
private; it is ignored by Git.

Create an administrator interactively if one does not already exist. The
password is entered locally and is not stored in the command:

```powershell
$env:PYTHONPATH = (Resolve-Path .\backend).Path
.\.venv\Scripts\python.exe -m app.create_admin
```

The password must be 12–72 UTF-8 bytes. Alternatively, set both `ADMIN_EMAIL`
and `ADMIN_PASSWORD` in `.env`; a valid pair creates an admin when the API
starts. Bootstrap does not reset the password of an existing account.

### Development mode

Start the API from the project root:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --reload
```

In another terminal, install frontend dependencies and run Vite:

```powershell
Set-Location .\frontend
npm ci
npm run dev
```

Open `http://127.0.0.1:5173`. Vite proxies `/api`, `/health`, and
`/database-health` to FastAPI on port 8000. If testing student email
verification in development, set `PUBLIC_BASE_URL=http://127.0.0.1:5173`.

### Single-server mode

Build the React app, then start FastAPI from the project root:

```powershell
Set-Location .\frontend
npm ci
npm run build
Set-Location ..
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend
```

FastAPI serves the production frontend at `/` and the API at `/api`. The
default single-server URL is `http://127.0.0.1:8000`. Health checks are
available at `/health` and `/database-health`; interactive API documentation
is at `/docs`.

## Application workflow

- **Visitors and students:** the public homepage (`/`) links to **Send an
  enquiry**, **Track your enquiry**, and **Staff sign-in**. A visitor can submit
  the form at `/enquiry` without an account. Each valid submission becomes an
  unassigned `NEW` lead with source `Website enquiry form`.
- **Student tracking:** a student registers with the same email used on the
  enquiry, verifies ownership through a 24-hour email link, then signs in at
  `/student/login`. The portal only returns website enquiries matching that
  verified email. SMTP must be configured for registration and verification.
- **Employees and admins:** staff sign in at `/login`. Employees land on their
  assigned leads and can manage those leads, follow-ups, and interactions.
  Admins land on the dashboard and can view all leads, manage employees, assign
  leads, and access team analytics. Staff accounts are created by an admin;
  there is no public staff sign-up.
- **Lead workflow:** leads move through `NEW → CONTACTED → INTERESTED →
  CONVERTED`, or to `LOST` from an active stage. Terminal stages cannot be
  reopened. The CRM records status and assignment history, supports calls,
  emails and meetings, and tracks pending, completed, cancelled, upcoming, and
  overdue follow-ups.
- **Imports and pipeline:** admins and employees can import CSV files with
  row-level validation and duplicate-email detection, then manage eligible
  leads on the Kanban board. The downloadable synthetic CSV is a sample only;
  it is never imported automatically.

## Dependencies

### Backend

Python 3.11+ packages are pinned in `backend/requirements.txt`:

- **FastAPI** and **Uvicorn** — HTTP API and ASGI server.
- **SQLAlchemy** — ORM; **SQLite** is the current default database.
- **Pydantic** and **email-validator** — request validation and email formats.
- **bcrypt** — password hashing.
- **itsdangerous** — signed session and verification tokens.
- **python-dotenv** — load local `.env` settings.
- **python-multipart** — multipart CSV uploads.
- **pytest** and **httpx** — isolated backend API and database tests.

Email is sent using Python's standard-library SMTP client; there is no email
provider or SMTP credential bundled with the project.

### Frontend

Node.js and npm are required. `frontend/package.json` pins the dependencies:

- **React** and **React DOM** — user interface.
- **React Router** — client-side pages and navigation.
- **Lucide React** — interface icons.
- **Vite** and **@vitejs/plugin-react** — development server and production
  bundling.

To embed the form on another website, replace the example URL with the deployed
MiniCRM domain. This iframe is for submitting enquiries; student tracking and
staff sign-in should open on the MiniCRM domain itself.

```html
<iframe
  src="https://YOUR-MINICRM-DOMAIN/enquiry"
  title="Admissions enquiry form"
  width="100%"
  height="760"
  style="border: 0"
></iframe>
```

Public submissions are validated, screened with a honeypot field, and limited
to five per client address per ten-minute window in each backend process.
Deploy behind HTTPS before sharing the public URL. Use a shared rate-limit
store such as Redis when running multiple backend workers.

Student account registration requires email delivery. Set `PUBLIC_BASE_URL`,
`SMTP_HOST`, and `SMTP_FROM_EMAIL` in `.env`; configure `SMTP_PORT`,
`SMTP_USERNAME`, `SMTP_PASSWORD`, and TLS settings for your provider. Keep
SMTP credentials private and never commit `.env`. Verification links expire
after 24 hours. Students can use the same email address as a previously
submitted public enquiry; only matching website enquiries are shown after
email verification.

## API and security

The API is under `/api`. Obtain a CSRF token from `GET /api/auth/csrf` before
login and include it in `X-CSRF-Token` for state-changing requests. Browser
sessions use signed, HttpOnly, SameSite=Lax cookies. Set `COOKIE_SECURE=true`
when serving over HTTPS.

Main endpoints:

- `POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/auth/me`
- `POST /api/public/enquiries` (public form; no staff account required)
- `POST /api/student/auth/register`, `GET /api/student/auth/verify`,
  `POST /api/student/auth/login`, `POST /api/student/auth/logout`, and
  `GET /api/student/auth/me`
- `GET /api/student/enquiries` for the signed-in student's website enquiries
- `/api/employees` (admin only)
- `/api/leads` for CRUD, search, filters, pagination, status changes,
  assignment, history, interactions, and `POST /api/leads/import` for CSV
  imports (UTF-8, max 500 rows / 2 MB; duplicates and invalid rows are reported)
- `/api/followups` for CRUD, upcoming/overdue views, completion, and cancellation
- `/api/analytics/summary`, `/api/analytics/employees` (admin only), and
  `/api/analytics/dashboard`

Passwords are limited to 72 UTF-8 bytes to respect bcrypt's input limit.
Overlong login attempts are rejected rather than silently truncated.

The Leads page links to a downloadable synthetic CSV at
`/sample-leads.csv`. Importing it creates those sample leads in the signed-in
user's workspace; the app never inserts sample leads automatically.

## Tests

The pytest suite uses an isolated in-memory SQLite database per test:

```powershell
.\.venv\Scripts\python.exe -m pytest .\backend\tests
```

Build the frontend separately:

```powershell
Set-Location .\frontend
npm ci
npm run build
```
