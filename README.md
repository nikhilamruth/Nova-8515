# Nova 8515 — A New Way to Move Money

Direct Owner-Operated Finance & Lending Operations Platform (**85:15 Upfront Model · Days & Weeks Repayment Flexibility**).

## Key Features

- **Single Direct Admin Workspace:** Zero multi-role clutter, zero customer portal interference, zero hardcoded demo data. On first launch, you create your own Owner account and set your opening business capital.
- **85:15 Fixed Upfront Model:** Example: For a ₹50,000 loan, 85% (₹42,500) is disbursed directly and 15% (₹7,500) is deducted upfront; ₹50,000 is scheduled for repayment. No flat-rate or reducing-balance interest calculations.
- **Days or Weeks Flexibility:** Schedule repayments in **Days** or **Weeks** (with optional custom 1st-instalment & subsequent-instalment amounts), automatically calculating every due date from the date given to the final completion date. No monthly mode.
- **Person-by-Person Due Date Alerts:** Live due-today, upcoming, and overdue notifications in the header bell and Overview feed.
- **PDF & Excel Generation:** Official PDF Payment Receipts, Loan Schedules, No-Dues Closure Certificates, and PDF/Excel (`.xlsx`) reports.
- **Capital & Cash Flow Ledger:** Tracks Opening/Added Capital, 85% Cash Disbursed, Principal Recovered (recycled), 15% Fee Income, Operating Expenses, and Net Profit.

---

## How to Run (Windows PowerShell)

### 1. Start the Backend (Terminal 1)

```powershell
cd "c:\Users\Amruth\Desktop\Nova 8515\backend"
.\.venv\Scripts\uvicorn.exe app.main:app --reload --host 127.0.0.1 --port 8000
```

### 2. Start the Frontend (Terminal 2)

```powershell
cd "c:\Users\Amruth\Desktop\Nova 8515\frontend"
npm.cmd run dev
```

Open **http://localhost:5174** in your browser. On your first visit, you will see the **Set up your Owner Workspace** screen to create your private admin login and opening capital.

---

## Production Deployment (PostgreSQL)

1. Start PostgreSQL (`docker compose up -d` or managed PostgreSQL 16).
2. Install PostgreSQL driver: `.\.venv\Scripts\pip.exe install "psycopg[binary]>=3.2.0"`.
3. Update `backend/.env` with `APP_ENV=production`, a 64+ character `SECRET_KEY`, and `DATABASE_URL=postgresql+psycopg://...`.
4. Run migrations: `.\.venv\Scripts\alembic.exe upgrade head`.
5. Build frontend: `npm.cmd run build` and serve `frontend/dist` behind Nginx/Caddy over HTTPS.
