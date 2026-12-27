# PennyWise — Personal Expense Tracker & Budget Manager

A private, offline desktop finance app built in Python. Record daily income and expenses, organise them into
categories, set monthly category budgets, track savings, and turn your numbers into interactive dashboards,
monthly/yearly reports and exports.

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB) ![Tkinter](https://img.shields.io/badge/UI-Tkinter-1E293B) ![Pandas](https://img.shields.io/badge/Analytics-Pandas-150792) ![Matplotlib](https://img.shields.io/badge/Charts-Matplotlib-1156A3)

---

## Features

| Feature | Where it lives |
|---|---|
| Record daily income and expenses (add, edit, delete, duplicate-free IDs, validation) | **Transactions**, `+ Add transaction` button anywhere |
| Categorise spending and income, customise names and colours | **Categories** |
| Set monthly budgets per category, copy last month's budgets, track limits | **Budgets** |
| Total income, total expenses, net savings and savings rate | **Dashboard**, **Reports** |
| Category-wise expenditure with shares, rankings and progress bars | **Dashboard** donut, **Budgets**, **Reports** |
| Monthly and yearly reports with highlights, tables and insight notes | **Reports** → Monthly / Yearly |
| Charts: 6-month cash flow, spending donut, daily spending trend, category bars, yearly cash flow with net-savings line | **Dashboard**, **Reports** |
| Standalone HTML reports with embedded charts, CSV reports, CSV transaction exports, JSON backups | **Reports** export buttons, **Settings**, **Transactions** |
| Search, type/category/month filters, multi-currency display, local JSON persistence with automatic backup | **Transactions**, **Settings** |

---

## Quick start

```powershell
cd expense-tracker
python -m pip install -r requirements.txt
python app.py
```

On first launch, PennyWise creates `data/finance_data.json` and loads six months of realistic sample data so
every chart and report is populated. Use **Settings → Clear all data** to start fresh, or launch with `--empty`:

```powershell
python app.py --empty                        # empty ledger on first launch
python app.py --data C:\my\finance.json      # custom data file
```

You can also set the `PENNYWISE_DATA` environment variable to point to a different JSON file.

### Requirements

- Python 3.10+ with Tkinter (included in the standard Python installer on Windows)
- `pandas` and `matplotlib` (install via `requirements.txt`)

---

## Using the app

- **Dashboard** — four KPI cards with month-over-month deltas, a 6-month income/expense chart, a category donut,
  recent activity and a budget snapshot. Use the month arrows or month menu in the top bar to change periods.
- **Transactions** — search by description, category, method or amount; filter by type, category and month;
  double-click a row (or press **Enter**) to edit; press **Delete** to remove a selected entry; export the current
  filtered view as CSV.
- **Budgets** — overall monthly budget ring and progress bar, per-category limits with **On track / Near limit /
  At limit / Over budget** statuses, one-click edit/delete, **Copy last month**, and a list of unbudgeted spending
  with `+` buttons to budget those categories.
- **Reports** — switch between **Monthly** and **Yearly**, navigate periods, review KPI cards, charts, insights
  and tables, then export the report as **CSV** or a self-contained **HTML** document (charts embedded as PNGs,
  ready to print or share).
- **Categories** — add, rename and recolour categories; in-use categories cannot be deleted until the records
  referencing them are reassigned.
- **Settings** — switch currency (USD, EUR, GBP, INR, JPY, AUD, CAD), export/import JSON backups, open the data
  folder, reload sample data or clear all transactions and budgets.

**Dialog shortcuts:** `Enter` submits, `Esc` cancels.

---

## Data safety

- The ledger is a single human-readable JSON file (`data/finance_data.json` by default).
- Every save is **atomic**: written to a `.tmp` file first, then swapped into place.
- Before each save, the previous valid file is rotated to `finance_data.json.bak`.
- If the main file ever becomes unreadable or invalid, PennyWise restores the automatic backup and notifies you.
- **Settings → Export backup** produces a portable JSON snapshot; **Import backup** validates a file before
  replacing anything and rolls back if writing fails.

---

## Project layout

```text
expense-tracker/
├── app.py                    # entry point (CLI flags, DPI awareness, error handling)
├── requirements.txt
├── README.md
├── pennywise/
│   ├── application.py        # main window, sidebar, header, page registry, toasts
│   ├── manager.py            # FinanceManager: validation, OOP CRUD, persistence, imports
│   ├── models.py             # Transaction, Category, Budget dataclasses
│   ├── storage.py            # atomic JSON store, defaults, categories, currencies
│   ├── sample_data.py        # deterministic six-month demo generator
│   ├── dates.py              # month/date helpers
│   ├── formatting.py         # money and percentage formatting
│   ├── analytics.py          # pandas DataFrames, summaries, budgets, filters
│   ├── reports.py            # monthly/yearly report builders, CSV/HTML exporters
│   ├── charts.py             # Matplotlib figure builders (Tk & PNG/HTML ready)
│   ├── theme.py              # palette, fonts, MDL2 icons, ttk styles
│   ├── widgets.py            # rounded cards, buttons, charts host, progress bars, scroll areas
│   ├── dialogs.py            # transaction, category, budget, confirm and alert modals
│   └── views/                # dashboard, transactions, budgets, reports, categories, settings
└── tests/
    ├── test_manager.py       # CRUD, validation, rollback, backup/recovery, demo data
    ├── test_analytics.py     # pandas summaries, breakdowns, budgets, filters
    ├── test_charts.py        # every chart builder + PNG output
    └── test_reports.py       # monthly/yearly reports, CSV/HTML exports, escaping
```

Python concepts used throughout: **lists** (transactions, categories, budgets), **dictionaries** (settings,
category colour maps, summaries), **functions** and **list comprehensions** (analytics, chart preparation),
**lambda** (callbacks, formatting, sorted keys), **OOP** (dataclasses, `FinanceManager`, widget classes, views),
**datetime** (month windows, day pacing, report periods), **file handling** (atomic JSON, CSV, HTML, backup/restore),
**Pandas** (grouping, filtering, pivoting monthly/yearly cash flow and category shares) and **Matplotlib**
(embedded interactive Tk charts and exported report graphics).

---

## Project report PDF

`PennyWise_Project_Report.pdf` is a 10-page illustrated report covering the features, screenshots, architecture,
and how each required Python topic (lists, dictionaries, functions, loops, comprehensions, lambda, OOP,
datetime, file handling, Pandas and Matplotlib) was used. To regenerate it after editing screenshots or code:

```powershell
python -m pip install reportlab
python docs/build_project_report.py
```

---

## Run the tests

```powershell
python -m unittest discover -s tests -v
```

All 39 unit tests run in about a second using temporary files and the Agg Matplotlib backend.
