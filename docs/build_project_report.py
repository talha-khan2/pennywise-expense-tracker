"""Generate the PennyWise Project 11 PDF report with ReportLab.

Run from the project folder:
    python docs/build_project_report.py
"""

from __future__ import annotations

from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    HRFlowable,
    Image,
    KeepTogether,
    PageBreak,
    Paragraph,
    Preformatted,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

ROOT = Path(__file__).resolve().parent.parent
SHOTS = ROOT / "docs" / "screenshots"
OUTPUT = ROOT / "PennyWise_Project_Report.pdf"

# --- Palette (matches the application UI) --------------------------------
NAVY = colors.HexColor("#0F172A")
SLATE = colors.HexColor("#334155")
MUTED = colors.HexColor("#64748B")
INDIGO = colors.HexColor("#4F46E5")
INDIGO_SOFT = colors.HexColor("#EEF2FF")
GREEN = colors.HexColor("#059669")
GREEN_SOFT = colors.HexColor("#ECFDF5")
AMBER = colors.HexColor("#D97706")
AMBER_SOFT = colors.HexColor("#FFFBEB")
RED = colors.HexColor("#E11D48")
RED_SOFT = colors.HexColor("#FFF1F2")
BORDER = colors.HexColor("#E6EAF2")
SOFT = colors.HexColor("#F8FAFC")
WHITE = colors.white

# --- Fonts ----------------------------------------------------------------
FONTS = Path(r"C:\Windows\Fonts")
pdfmetrics.registerFont(TTFont("SegoeUI", str(FONTS / "segoeui.ttf")))
pdfmetrics.registerFont(TTFont("SegoeUIBold", str(FONTS / "segoeuib.ttf")))
pdfmetrics.registerFont(TTFont("Consolas", str(FONTS / "consola.ttf")))

PAGE_W, PAGE_H = A4
MARGIN_X = 42
CONTENT_W = PAGE_W - 2 * MARGIN_X  # 511 pt

S_BODY = ParagraphStyle(
    "body", fontName="SegoeUI", fontSize=9.1, leading=13.2, textColor=SLATE, spaceAfter=6
)
S_H1 = ParagraphStyle(
    "h1", fontName="SegoeUIBold", fontSize=15.5, leading=19, textColor=NAVY, spaceBefore=8, spaceAfter=4
)
S_H2 = ParagraphStyle(
    "h2", fontName="SegoeUIBold", fontSize=11, leading=14, textColor=INDIGO, spaceBefore=10, spaceAfter=4
)
S_H3 = ParagraphStyle(
    "h3", fontName="SegoeUIBold", fontSize=9.5, leading=12.5, textColor=NAVY, spaceBefore=4, spaceAfter=2
)
S_BULLET = ParagraphStyle(
    "bullet", fontName="SegoeUI", fontSize=9.0, leading=12.6, textColor=SLATE,
    leftIndent=15, bulletIndent=3, spaceAfter=3.5
)
S_CELL = ParagraphStyle("cell", fontName="SegoeUI", fontSize=8.2, leading=11.0, textColor=SLATE)
S_CELL_HEAD = ParagraphStyle("cell_head", fontName="SegoeUIBold", fontSize=8.2, leading=11.0, textColor=WHITE)
S_CAPTION = ParagraphStyle("caption", fontName="SegoeUI", fontSize=7.8, leading=10.5, textColor=MUTED, alignment=1)
S_CODE = ParagraphStyle("code", fontName="Consolas", fontSize=7.3, leading=9.8, textColor=NAVY)
S_CALLOUT = ParagraphStyle("callout", fontName="SegoeUI", fontSize=9.0, leading=13.0, textColor=SLATE)
S_CHIP = ParagraphStyle("chip", fontName="SegoeUIBold", fontSize=8.5, leading=11, textColor=NAVY, alignment=1)


# --- Flowable helpers -----------------------------------------------------
def P(text: str, style: ParagraphStyle = S_BODY) -> Paragraph:
    """Escaped body paragraph."""
    return Paragraph(escape(text), style)


def bullet(text: str) -> Paragraph:
    return Paragraph(escape(text), S_BULLET, bulletText="•")


def h1(number: str, title: str) -> list:
    return [
        P(f"{number}. {title}", S_H1),
        HRFlowable(width="100%", thickness=1.4, color=INDIGO, spaceBefore=0, spaceAfter=9),
    ]


def h2(title: str) -> Paragraph:
    return P(title, S_H2)


def callout(text: str, *, bg: colors.Color = INDIGO_SOFT, accent: colors.Color = INDIGO) -> Table:
    table = Table([[P(text, S_CALLOUT)]], colWidths=[CONTENT_W])
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), bg),
                ("LINEBEFORE", (0, 0), (0, -1), 3, accent),
                ("LEFTPADDING", (0, 0), (-1, -1), 12),
                ("RIGHTPADDING", (0, 0), (-1, -1), 12),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    return table


def code_block(code: str, caption: str = "") -> Table:
    flowables = []
    if caption:
        flowables.append(P(caption, S_CAPTION))
        flowables.append(Spacer(1, 3))
    flowables.append(Preformatted(code.strip("\n"), S_CODE))
    table = Table([[flowables]], colWidths=[CONTENT_W])
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), SOFT),
                ("BOX", (0, 0), (-1, -1), 0.5, BORDER),
                ("LINEBEFORE", (0, 0), (0, -1), 2.5, INDIGO),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    return table


def data_table(headers: list[str], rows: list[list[str]], col_widths: list[float]) -> Table:
    data = [[Paragraph(escape(str(cell)), S_CELL_HEAD) for cell in headers]]
    for row in rows:
        data.append([Paragraph(escape(str(cell)), S_CELL) for cell in row])
    table = Table(data, colWidths=col_widths, repeatRows=1)
    style = [
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
        ("TOPPADDING", (0, 0), (-1, -1), 5.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5.5),
        ("LINEBELOW", (0, 0), (-1, 0), 1.2, INDIGO),
        ("LINEBELOW", (0, 1), (-1, -1), 0.4, BORDER),
    ]
    for index in range(1, len(data)):
        if index % 2 == 0:
            style.append(("BACKGROUND", (0, index), (-1, index), SOFT))
    table.setStyle(TableStyle(style))
    return table


def screenshot(filename: str, width: float, caption: str) -> Table:
    path = SHOTS / filename
    height = width * 880 / 1460
    cell = [
        Image(str(path), width=width, height=height),
        Spacer(1, 4),
        P(caption, S_CAPTION),
    ]
    table = Table([[cell]], colWidths=[width + 10])
    table.setStyle(
        TableStyle(
            [
                ("BOX", (0, 0), (-1, -1), 0.6, BORDER),
                ("BACKGROUND", (0, 0), (-1, -1), WHITE),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    return table


def screenshot_pair(left: tuple[str, str], right: tuple[str, str]) -> Table:
    width = 245
    pair = Table(
        [[screenshot(left[0], width, left[1]), screenshot(right[0], width, right[1])]],
        colWidths=[CONTENT_W / 2, CONTENT_W / 2],
    )
    pair.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (0, 0), 0),
                ("RIGHTPADDING", (0, 0), (0, 0), 6),
                ("LEFTPADDING", (1, 0), (1, 0), 6),
                ("RIGHTPADDING", (1, 0), (1, 0), 0),
            ]
        )
    )
    return pair


def concept(title: str, where: str, explanation: str, snippet: str) -> KeepTogether:
    """One Python-topic section, kept together on a single page."""
    return KeepTogether(
        [
            h2(title),
            P(f"Where used: {where}", ParagraphStyle(
                "where", fontName="SegoeUIBold", fontSize=8.4, leading=11.5,
                textColor=GREEN, spaceAfter=3
            )),
            P(explanation),
            code_block(snippet),
            Spacer(1, 4),
        ]
    )


# --- Page decoration ------------------------------------------------------
def cover_decor(canvas, doc) -> None:
    canvas.saveState()
    canvas.setFillColor(NAVY)
    canvas.rect(0, PAGE_H - 258, PAGE_W, 258, stroke=0, fill=1)
    canvas.setFillColor(INDIGO)
    canvas.rect(0, PAGE_H - 263, PAGE_W, 5, stroke=0, fill=1)

    # Logo tile
    canvas.setFillColor(INDIGO)
    canvas.roundRect(42, PAGE_H - 92, 44, 44, 10, stroke=0, fill=1)
    canvas.setFillColor(WHITE)
    canvas.setFont("SegoeUIBold", 22)
    canvas.drawCentredString(64, PAGE_H - 79, "P")

    canvas.setFont("SegoeUIBold", 29)
    canvas.drawString(100, PAGE_H - 74, "PennyWise")
    canvas.setFillColor(colors.HexColor("#A5B4FC"))
    canvas.setFont("SegoeUIBold", 9)
    canvas.drawString(100, PAGE_H - 98, "PROJECT 11  ·  PYTHON PROJECT REPORT")

    canvas.setFillColor(colors.HexColor("#E2E8F0"))
    canvas.setFont("SegoeUI", 12.5)
    canvas.drawString(42, PAGE_H - 148, "Personal Expense Tracker & Budget Manager")

    canvas.setStrokeColor(colors.HexColor("#334155"))
    canvas.setLineWidth(0.8)
    canvas.line(42, PAGE_H - 170, PAGE_W - 42, PAGE_H - 170)

    canvas.setFillColor(colors.HexColor("#94A3B8"))
    canvas.setFont("SegoeUI", 9.2)
    canvas.drawString(42, PAGE_H - 194, "Built with Python, Tkinter, Pandas and Matplotlib  ·  December 27, 2026")

    canvas.setFillColor(colors.HexColor("#172033"))
    canvas.roundRect(42, PAGE_H - 235, 178, 24, 7, stroke=0, fill=1)
    canvas.setFillColor(colors.HexColor("#6EE7B7"))
    canvas.setFont("SegoeUIBold", 8.3)
    canvas.drawString(54, PAGE_H - 227, "OFFLINE  ·  LOCAL JSON  ·  PRIVATE")

    # Footer
    canvas.setFillColor(MUTED)
    canvas.setFont("SegoeUI", 8)
    canvas.drawString(42, 26, "PennyWise Project Report  ·  Python Concepts & Implementation")
    canvas.restoreState()


def page_decor(canvas, doc) -> None:
    canvas.saveState()
    canvas.setStrokeColor(BORDER)
    canvas.setLineWidth(0.6)
    canvas.line(42, PAGE_H - 36, PAGE_W - 42, PAGE_H - 36)
    canvas.setFillColor(MUTED)
    canvas.setFont("SegoeUI", 8)
    canvas.drawString(42, PAGE_H - 31, "PennyWise  ·  Project 11 Report")
    canvas.drawRightString(PAGE_W - 42, PAGE_H - 31, "Personal Expense Tracker & Budget Manager")

    canvas.line(42, 38, PAGE_W - 42, 38)
    canvas.setFont("SegoeUI", 8)
    canvas.drawString(42, 26, "Built with Python, Tkinter, Pandas & Matplotlib")
    canvas.drawRightString(PAGE_W - 42, 26, f"Page {doc.page}")
    canvas.restoreState()


# --- Build the document ---------------------------------------------------
def build() -> Path:
    doc = SimpleDocTemplate(
        str(OUTPUT),
        pagesize=A4,
        leftMargin=MARGIN_X,
        rightMargin=MARGIN_X,
        topMargin=54,
        bottomMargin=52,
        title="PennyWise — Personal Expense Tracker & Budget Manager (Project 11)",
        author="PennyWise",
        subject="Features, architecture and Python concepts used to build the application",
    )
    story: list = []

    # ============================ COVER ===================================
    story.append(Spacer(1, 212))
    story.append(screenshot("dashboard.png", CONTENT_W - 2, "Figure 1 — The PennyWise dashboard with KPIs, cash-flow chart, category donut, recent activity and budget snapshot"))
    story.append(Spacer(1, 14))

    chips = [
        [P("Python 3.12", S_CHIP), P("Tkinter UI", S_CHIP), P("Pandas", S_CHIP)],
        [P("Matplotlib", S_CHIP), P("39 unit tests", S_CHIP), P("Offline JSON + .bak", S_CHIP)],
    ]
    chip_table = Table(chips, colWidths=[CONTENT_W / 3] * 3, rowHeights=[26, 26])
    chip_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), SOFT),
                ("BOX", (0, 0), (-1, -1), 0.6, BORDER),
                ("INNERGRID", (0, 0), (-1, -1), 0.6, BORDER),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )
    story.append(chip_table)
    story.append(Spacer(1, 14))
    story.append(
        P(
            "This report explains what PennyWise does, how the interface is organised, and — topic by topic — "
            "how each required Python concept was used to build a complete, testable desktop finance application. "
            "All money values, charts, reports and backups are produced locally on your computer.",
            S_BODY,
        )
    )
    story.append(PageBreak())

    # ==================== 1. OVERVIEW & 2. FEATURES =======================
    story.extend(h1("1", "Project Overview"))
    story.append(
        P(
            "Project 11 asks for a personal finance application to monitor income, expenses and savings. "
            "PennyWise delivers this as a Tkinter desktop app backed by a validated JSON store, Pandas analytics "
            "and Matplotlib charts. It opens with six months of deterministic sample data so every feature can "
            "be explored immediately, and its data can be cleared or replaced from Settings.",
        )
    )
    story.append(h2("Design goals"))
    for item in [
        "Clarity at a glance — dashboard KPI cards, colour-coded budgets and readable charts.",
        "Correctness — every transaction and budget is validated before it is saved; failed writes roll back.",
        "Safety — atomic JSON saves, automatic .bak rotation and recovery if the main file is damaged.",
        "Portability — standard-library Tkinter UI plus pandas/matplotlib; no accounts, servers or cloud sync.",
        "Testability — 39 unit tests cover CRUD, validation, analytics, charts and CSV/HTML exports.",
    ]:
        story.append(bullet(item))
    story.append(Spacer(1, 6))
    story.append(callout("Tip: the entire application runs offline. Launch with python app.py, or python app.py --empty for a clean ledger.", bg=GREEN_SOFT, accent=GREEN))

    story.extend(h1("2", "Feature Checklist"))
    story.append(
        data_table(
            ["Required feature", "How PennyWise implements it", "UI page / module"],
            [
                ["Record daily income & expenses", "Add/edit/delete entries with date, type, category, amount, description and payment method; strict validation", "Transactions / manager.py"],
                ["Categorise spending", "12 expense + 6 income defaults, custom names & colours, rename propagation, in-use delete protection", "Categories / storage.py"],
                ["Set monthly budgets", "Per-category monthly limits, copy last month, overall progress ring, status pills", "Budgets / budgets.py"],
                ["Calculate total expenses & savings", "Income, expenses, net savings and savings rate with month-over-month deltas", "Dashboard / analytics.py"],
                ["Display category-wise expenditure", "Donut chart with shares, ranked horizontal bars, share table, progress bars", "Dashboard, Reports / charts.py"],
                ["Monthly & yearly reports", "KPI strip, charts, generated insights, category & monthly tables, CSV/HTML export", "Reports / reports.py"],
                ["Visualise spending with charts", "6-month grouped bars, donut, daily area + peak callout, category bars, yearly cash-flow + net line", "charts.py, widgets.py"],
            ],
            [118, 255, 138],
        )
    )
    story.append(PageBreak())

    # ======================== 3. APPLICATION TOUR =========================
    story.extend(h1("3", "Application Walkthrough"))
    story.append(P("Six focused pages share the same navigation sidebar, global month selector and '+ Add transaction' action."))
    story.append(Spacer(1, 6))
    story.append(screenshot_pair(
        ("dashboard.png", "Dashboard — KPIs, cash flow, donut, recent activity, budget snapshot"),
        ("transactions.png", "Transactions — search, filters, ledger, totals and CSV export"),
    ))
    story.append(Spacer(1, 10))
    story.append(screenshot_pair(
        ("budgets.png", "Budgets — overall ring, category limits and unbudgeted spending"),
        ("reports.png", "Reports — monthly metrics, charts, insights and category table"),
    ))
    story.append(Spacer(1, 10))
    story.append(screenshot_pair(
        ("categories.png", "Categories — colour-coded expense & income buckets with usage"),
        ("settings.png", "Settings — currency, JSON backup/import, demo data and about"),
    ))
    story.append(PageBreak())

    # ==================== 4. ARCHITECTURE & DATA FLOW =====================
    story.extend(h1("4", "Architecture & Project Structure"))
    story.append(
        P(
            "The code follows a layered design: the UI never talks directly to the JSON file. Every user action "
            "goes through FinanceManager, which validates inputs, updates in-memory lists and commits atomically "
            "through DataStore. Analytics and chart builders are pure functions so they can be unit-tested "
            "without opening a window."
        )
    )
    story.append(Spacer(1, 4))
    story.append(data_table(
        ["Layer", "Files", "Responsibility"],
        [
            ["Entry & shell", "app.py, pennywise/application.py", "CLI flags, DPI awareness, sidebar, header, month state, page switching, toasts"],
            ["Domain & storage", "models.py, manager.py, storage.py, sample_data.py", "Dataclasses, OOP CRUD/validation, atomic JSON + .bak, demo generator"],
            ["Analytics", "analytics.py, dates.py, formatting.py", "Pandas DataFrames, summaries, budgets, filters, month helpers"],
            ["Visuals", "charts.py, reports.py, theme.py, widgets.py, dialogs.py", "Matplotlib figures, CSV/HTML exports, reusable Tk widgets and modals"],
            ["Views", "views/*.py (6 pages + base.py)", "Dashboard, Transactions, Budgets, Reports, Categories, Settings"],
            ["Tests", "tests/*.py", "39 unittest cases across manager, analytics, charts and reports"],
        ],
        [96, 184, 231],
    ))
    story.append(Spacer(1, 10))
    story.append(h2("Data flow"))
    story.append(data_table(
        ["Step", "Flow"],
        [
            ["1. User action", "Tkinter view / dialog collects form input -> FinanceManager.add_transaction() / set_budget()"],
            ["2. Validation", "Manager checks type, category, date, positive amount and constraints; raises ValueError with a readable message"],
            ["3. Persistence", "DataStore.save() writes .tmp, rotates previous file to .bak, then os.replace() -> finance_data.json"],
            ["4. Refresh", "app.notify_data_changed() refreshes active view and sidebar insight"],
            ["5. Analysis", "Pandas builds DataFrames -> summaries, cash flow, breakdowns, daily series"],
            ["6. Output", "Matplotlib renders Tk charts or PNG bytes -> embedded in standalone HTML / saved CSV"],
        ],
        [100, 411],
    ))
    story.append(Spacer(1, 10))
    story.append(h2("Stored JSON shape"))
    story.append(code_block("""
{
  "version": 1,
  "settings": { "currency": "USD" },
  "categories": [ { "name": "Food & Dining", "type": "expense", "color": "#F97316" } ],
  "transactions": [ { "id": "demo-0001", "date": "2026-12-01", "type": "income",
                      "category": "Salary", "amount": 4800.0,
                      "description": "Monthly salary", "method": "Bank Transfer" } ],
  "budgets": [ { "month": "2026-12", "category": "Groceries", "amount": 580.0 } ]
}
""", "data/finance_data.json — human-readable, portable and backed up automatically"))
    story.append(PageBreak())

    # ================== 5. PYTHON CONCEPTS (DETAILED) =====================
    story.extend(h1("5", "How It Was Made — Python Concepts"))
    story.append(
        P(
            "Each topic below maps directly to real code in the project. Snippets are shortened excerpts from the "
            "source files so you can locate and explain them during a project review."
        )
    )
    story.append(Spacer(1, 4))

    story.append(concept(
        "5.1 Lists",
        "pennywise/manager.py — FinanceManager",
        "The ledger keeps transactions, categories and budgets as Python lists of typed objects. CRUD operations "
        "append, replace or pop elements, and copies of the lists provide safe rollback if a disk write fails.",
        """
# pennywise/manager.py
self._settings: dict[str, Any] = {"currency": "USD"}
self._categories: list[Category] = []
self._transactions: list[Transaction] = []
self._budgets: list[Budget] = []

previous = list(self._transactions)      # snapshot for rollback
self._transactions.append(transaction)   # add new record
try:
    self._commit()
except Exception:
    self._transactions = previous
    raise
""",
    ))

    story.append(concept(
        "5.2 Dictionaries",
        "analytics.py, storage.py, manager.py",
        "Dictionaries hold configuration (currency), lookup tables (category colours, payment currencies), "
        "validation payloads and every computed summary returned to the UI.",
        """
# pennywise/analytics.py — summarize()
return {
    "income": round(income, 2),
    "expenses": round(expenses, 2),
    "savings": round(savings, 2),
    "savings_rate": round(rate, 1),
    "count": int(len(df)),
    "income_count": int(df["type"].eq("income").sum()),
    "expense_count": int(df["type"].eq("expense").sum()),
}

# pennywise/storage.py
CURRENCIES = {"USD": ("$", "US Dollar"), "EUR": ("€", "Euro"), ...}
""",
    ))

    story.append(concept(
        "5.3 Functions",
        "dates.py, analytics.py, dialogs.py, charts.py",
        "Small, single-purpose functions keep date maths, parsing, aggregation and chart construction reusable "
        "and independently testable. Dialogs use functions for submit/cancel callbacks.",
        """
# pennywise/dates.py
def month_bounds(month: str) -> tuple[date, date]:
    first = parse_month(month)
    last_day = calendar.monthrange(first.year, first.month)[1]
    return first, date(first.year, first.month, last_day)

# pennywise/dialogs.py — BaseDialog
def show(self) -> None:
    self.update_idletasks()
    self.geometry(f"{width}x{height}+{x}+{y}")
    self.grab_set()
    self.wait_window(self)
""",
    ))

    story.append(concept(
        "5.4 Loops",
        "analytics.py, sample_data.py, reports.py, views/*",
        "Loops generate every month of a cash-flow series, build six months of demo records, validate lists of "
        "imported objects and render one UI row per category or transaction.",
        """
# pennywise/analytics.py — monthly_cashflow()
rows = []
for month in last_n_months(end_month, count):
    start, _ = month_bounds(month)
    summary = summarize_month(df, month)
    rows.append({
        "month": month, "label": calendar.month_abbr[start.month],
        "income": summary["income"], "expenses": summary["expenses"],
        "savings": summary["savings"],
    })
return pd.DataFrame(rows, columns=[...])
""",
    ))

    story.append(concept(
        "5.5 List & Dictionary Comprehensions",
        "application.py, manager.py, analytics.py, charts.py",
        "Comprehensions concisely build month menus, colour lists, category-type lookup maps and chart slices "
        "from existing sequences.",
        """
# pennywise/application.py — month_menu()
months = self.manager.available_months(extra=[self.selected_month, today_month()])
return [(self.format_month(month), month) for month in months]

# pennywise/manager.py — _validate_transaction()
types = category_types or {item.name: item.type for item in self._categories}

# pennywise/analytics.py — category_breakdown()
grouped["color"] = [colors.get(name, DEFAULT_CATEGORY_COLOR)
                    for name in grouped["category"]]
""",
    ))

    story.append(concept(
        "5.6 Lambda Functions",
        "widgets.py, application.py, charts.py, views/*",
        "Short lambdas wire Tk events to methods, close over loop variables (avoiding late-binding bugs) and "
        "format Matplotlib axis ticks compactly.",
        """
# pennywise/widgets.py — PeriodControl popup menu
for label, value in options:
    menu.add_command(label=label, command=lambda v=value: self._choose(v))

# pennywise/application.py — sidebar navigation
for key, (label, _subtitle, glyph) in PAGE_META.items():
    item = NavItem(sidebar, label, glyph, lambda name=key: self.show_page(name))

# pennywise/charts.py — compact currency axis labels
ax.yaxis.set_major_formatter(
    FuncFormatter(lambda value, _pos: compact_money(value, symbol))
)
""",
    ))

    story.append(concept(
        "5.7 Object-Oriented Programming",
        "models.py, manager.py, widgets.py, application.py, views/*.py",
        "Dataclasses model the domain, FinanceManager encapsulates validation and persistence, custom Tk widget "
        "classes (Card, HoverButton, ProgressBar, ChartHost) provide a consistent design system, and BaseView is "
        "inherited by all six pages.",
        """
# pennywise/models.py
@dataclass
class Transaction:
    id: str
    date: date
    type: str
    category: str
    amount: float
    description: str = ""
    method: str = "Card"
    def to_dict(self) -> dict[str, Any]: ...

# pennywise/manager.py
class FinanceManager:
    def add_transaction(self, date_value, tx_type, category, amount, ...): ...
    def set_budget(self, month, category, amount): ...
    def import_backup(self, path): ...
""",
    ))

    story.append(concept(
        "5.8 datetime & Calendar Logic",
        "dates.py, manager.py, BudgetsView._days_left, reports.py",
        "The datetime module handles transaction dates, month windows, month shifting, day-count pacing, "
        "elapsed days for averages and report timestamps.",
        """
# pennywise/dates.py
def shift_month(month: str, delta: int) -> str:
    first = parse_month(month)
    index = first.year * 12 + (first.month - 1) + delta
    year, month_index = divmod(index, 12)
    return f"{year:04d}-{month_index + 1:02d}"

# pennywise/views/budgets.py — days remaining (incl. today)
if month == current:
    return max(0, (end - today).days + 1)
""",
    ))

    story.append(concept(
        "5.9 File Handling",
        "storage.py, reports.py, manager.py",
        "JSON stores the entire ledger; CSV exports feed spreadsheets; HTML exports embed base64 chart PNGs. "
        "Writes are atomic (.tmp -> os.replace) and the previous valid file is rotated to a .bak copy.",
        """
# pennywise/storage.py — DataStore.save()
with open(self.temp_path, "w", encoding="utf-8", newline="\\n") as handle:
    json.dump(payload, handle, indent=2, ensure_ascii=False)
    handle.write("\\n")
    handle.flush()
    os.fsync(handle.fileno())

if self.path.exists():
    self._read_json(self.path, "data file")     # verify before backup
    shutil.copy2(self.path, self.backup_path)
os.replace(self.temp_path, self.path)
""",
    ))

    story.append(concept(
        "5.10 Pandas for Analytics",
        "analytics.py, reports.py, views/transactions.py",
        "Transactions become a typed DataFrame with a datetime64 date column. groupby/agg produce category "
        "shares, monthly cash flow, yearly overviews, budget progress, daily series and filtered ledger views.",
        """
# pennywise/analytics.py — category_breakdown()
grouped = (
    subset.groupby("category", as_index=False)
    .agg(total=("amount", "sum"), count=("amount", "size"))
    .sort_values(["total", "category"], ascending=[False, True], kind="mergesort")
    .reset_index(drop=True)
)
grand_total = float(grouped["total"].sum())
grouped["share_pct"] = (grouped["total"] / grand_total * 100.0).round(1)
""",
    ))

    story.append(concept(
        "5.11 Matplotlib for Visualisation",
        "charts.py, widgets.py, reports.py",
        "Backend-agnostic Figure objects are styled to match the app palette, embedded in Tkinter with "
        "FigureCanvasTkAgg, and rendered to PNG bytes for self-contained HTML reports.",
        """
# pennywise/charts.py
fig = Figure(figsize=(width, height), dpi=100,
             facecolor=WHITE, layout="constrained")
ax.bar(x - width / 2 - 0.015, income, width=width, color=INCOME)
ax.bar(x + width / 2 + 0.015, expenses, width=width, color=EXPENSE)

# pennywise/widgets.py — ChartHost.show()
self.canvas = FigureCanvasTkAgg(figure, master=self)
self.canvas.get_tk_widget().pack(fill="both", expand=True)
self.canvas.draw_idle()

# pennywise/charts.py — HTML export
fig.savefig(buffer, format="png", dpi=dpi, facecolor=fig.get_facecolor())
""",
    ))
    story.append(Spacer(1, 10))
    story.append(screenshot_pair(
        ("reports_yearly.png", "Yearly report — cash-flow bars + net-savings line"),
        ("dialog_transaction.png", "Add transaction modal — form validation & live totals"),
    ))
    story.append(PageBreak())

    # ================= 6. REPORTS & 7. SAFETY / TESTING ===================
    story.extend(h1("6", "Reports & Exports"))
    story.append(
        P(
            "The Reports page switches between Monthly and Yearly modes. Each report combines a KPI strip, "
            "two charts, written insights from the data and a detail table. Exports use the same report builder "
            "so what you see on screen matches the exported file."
        )
    )
    story.append(data_table(
        ["Export", "Contents", "Where"],
        [
            ["Monthly / Yearly HTML", "Styled, print-friendly HTML with KPI cards, insights, tables and charts embedded as base64 PNGs", "Reports -> Export HTML"],
            ["Monthly / Yearly CSV", "Category totals & shares (monthly) or 12-month income/expenses/savings table (yearly)", "Reports -> Export CSV"],
            ["Filtered transactions CSV", "Date, Type, Category, Description, Method, Amount for the active filters", "Transactions -> Export CSV"],
            ["JSON backup / restore", "Full validated snapshot of settings, categories, transactions and budgets", "Settings -> Export / Import backup"],
        ],
        [126, 285, 100],
    ))
    story.append(Spacer(1, 10))
    story.extend(h1("7", "Validation, Safety & Testing"))
    story.append(h2("Input & data safety"))
    for item in [
        "Transactions require a valid ISO date, known category matching the chosen type, a finite amount > 0.00, and bounded text lengths.",
        "Budgets only accept expense categories and positive limits; deleting a category in use is refused with transaction/budget counts.",
        "Imported backups are parsed and validated completely before replacing current data; any failure leaves existing data untouched.",
        "Every mutation snapshots prior state and rolls back if DataStore.save() raises StorageError.",
        "If the primary JSON is corrupt, PennyWise automatically restores the .bak copy and displays a recovery notice.",
    ]:
        story.append(bullet(item))
    story.append(Spacer(1, 6))
    story.append(h2("Automated & manual verification"))
    story.append(data_table(
        ["Check", "What it verifies"],
        [
            ["tests/test_manager.py", "CRUD, validation errors, rollback on failed save, category rename propagation, budget copy, currency, backup export/import, .bak recovery"],
            ["tests/test_analytics.py", "Typed DataFrames, summaries, month-over-month comparison, breakdowns, budget statuses, daily series, filters"],
            ["tests/test_charts.py", "All chart builders (including empty states) return valid Figures and PNG bytes"],
            ["tests/test_reports.py", "Monthly/yearly reports, insight generation, CSV/HTML output, HTML escaping, currency symbols"],
            ["GUI smoke run", "All six pages, monthly/yearly toggle, modal dialogs, add transaction, filters, month navigation, currency switch"],
        ],
        [156, 355],
    ))
    story.append(Spacer(1, 8))
    story.append(callout("Result: python -m unittest discover -s tests -q -> Ran 39 tests ... OK", bg=GREEN_SOFT, accent=GREEN))
    story.append(PageBreak())

    # ==================== 8. RUNNING & EXTENDING ==========================
    story.extend(h1("8", "How to Run & Extend"))
    story.append(h2("Run the application"))
    story.append(code_block("""
cd expense-tracker
python -m pip install -r requirements.txt
python app.py                        # first launch loads 6 months of sample data
python app.py --empty                # start with an empty ledger
python app.py --data C:\\my\\finance.json   # custom JSON path

# Run the test suite
python -m unittest discover -s tests -v
"""))
    story.append(Spacer(1, 8))
    story.append(h2("Easy extension points"))
    for item in [
        "Add a category in Categories, or add a new colour to CATEGORY_PALETTE in storage.py.",
        "Add a chart by writing a Figure builder in charts.py and calling ChartHost.show() from a view; reuse it in reports.py for HTML exports.",
        "Add a currency to CURRENCIES in storage.py; all formatting follows automatically.",
        "Add a report metric by extending summarize() in analytics.py and a StatCard in views/reports.py.",
        "Change the palette, typography or MDL2 icons centrally in theme.py.",
    ]:
        story.append(bullet(item))
    story.append(Spacer(1, 14))
    story.append(callout(
        "PennyWise is a complete, offline personal finance application built entirely with the Python concepts "
        "listed in Project 11: lists, dictionaries, functions, loops, comprehensions, lambda, OOP, datetime, "
        "file handling, Pandas and Matplotlib.",
        bg=INDIGO_SOFT, accent=INDIGO,
    ))

    doc.build(story, onFirstPage=cover_decor, onLaterPages=page_decor)
    return OUTPUT


if __name__ == "__main__":
    target = build()
    print(f"Created {target} ({target.stat().st_size:,} bytes)")
