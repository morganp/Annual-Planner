#!/usr/bin/env python3
"""
reMarkable Paper Pro – 2026 Planner (Rebuild)

Dependencies:
  pip install reportlab

Output:
  2026_Remarkable_Planner_NAV_rebuild.pdf

Notes:
- Uses TTF font via DEJAVU_TTF (default points to macOS system font).
  Adjust DEJAVU_TTF to a valid .ttf file if needed.
"""

from __future__ import annotations

import os
import calendar
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Dict, List, Tuple

from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    PageTemplate,
    Flowable,
    Paragraph,
    Spacer,
    PageBreak,
    Table,
    TableStyle,
)

# --------------------------
# Config
# --------------------------

OUT_PDF = "2026_Remarkable_Planner_NAV_rebuild.pdf"
DEJAVU_TTF = "/Library/Fonts/Arial Unicode.ttf"  # macOS system font, update if necessary

PAGE_W = 210 * mm
PAGE_H = 280 * mm
PAGE_SIZE = (PAGE_W, PAGE_H)

MARG_L = 10 * mm
MARG_R = 10 * mm
MARG_T = 10 * mm
MARG_B = 10 * mm

YEAR = 2026

# Pastel system (tuned for color e-ink + greyscale)
HEADER = colors.HexColor("#ECECEC")   # soft neutral pastel
WEEKEND = colors.HexColor("#F6F3FB")  # very light lavender
HOLIDAY = colors.HexColor("#E9E1F6")  # slightly stronger tint than weekend
GRID = colors.HexColor("#CFCFCF")
GRID_DAILY = colors.HexColor("#D8D8D8")
NAV_TEXT = colors.HexColor("#6E6E6E")
LINK_TEXT = colors.HexColor("#2F5AA6")  # link color (still readable in greyscale)

# Daily + Extra notes grid: 20 columns x 27 rows (as agreed)
GRID_COLS = 20
GRID_ROWS = 27

# Month calendar week numbering rule:
# "Week 2 starts Saturday 10th January 2026" -> implies Week 1 starts Sat 3 Jan 2026
MONTH_WEEK1_START = date(2026, 1, 3)

# Weekly pages rule:
# Weeks indexed from 0, and we want Week 52 starting Sat 26 Dec 2026
# Easiest: start week 0 at Sat 27 Dec 2025, generate 53 weeks (0..52).
WEEK0_START = date(2025, 12, 27)
WEEK_COUNT = 53  # 0..52


# --------------------------
# East Lothian dates (2026)
# --------------------------
# IMPORTANT: Exclude “last day of school” markers:
# - Fri 13 Feb 2026 (break starts end-of-day) -> NOT shaded
# - Thu 2 Apr 2026 (break starts end-of-day) -> NOT shaded

SCHOOL_DAYS_OFF = set()  # type: set[date]

def add_range(a: date, b: date) -> None:
    d = a
    while d <= b:
        SCHOOL_DAYS_OFF.add(d)
        d += timedelta(days=1)

# Explicit in-service + school closed days in 2026
SCHOOL_DAYS_OFF |= {
    date(2026, 2, 23),  # Staff in-service day 4
    date(2026, 4, 3),   # Good Friday
    date(2026, 4, 6),   # Easter Monday
    date(2026, 5, 4),   # May Day
    date(2026, 5, 18),  # Staff in-service day 5
    date(2026, 8, 10),  # Staff in-service day 1
    date(2026, 8, 11),  # Staff in-service day 2
    date(2026, 9, 11),  # Autumn holiday
    date(2026, 9, 14),  # Autumn holiday
    date(2026, 10, 19), # Staff in-service day 3
}

# Breaks (start from the day AFTER last-day markers)
add_range(date(2026, 2, 14), date(2026, 2, 22))   # Feb break (exclude Fri 13)
add_range(date(2026, 4, 3),  date(2026, 4, 17))   # Easter break (exclude Thu 2; includes Fri 3)
add_range(date(2026, 6, 27), date(2026, 8, 9))    # Summer holiday pupils (staff return 10 Aug)
add_range(date(2026, 12, 19), date(2026, 12, 31)) # Christmas holiday (exclude Fri 18)


# --------------------------
# Helpers
# --------------------------

def month_week_no_for(d: date) -> int:
    """Month view week numbering: Week 1 starts Sat 3 Jan 2026."""
    return 1 + ((d - MONTH_WEEK1_START).days // 7)

def clamp_month_dest(d: date) -> str:
    """Monthly nav clamp: any day before Jan 2026 -> Jan 2026, after Dec 2026 -> Dec 2026."""
    if d < date(2026, 1, 1):
        return "month_1"
    if d > date(2026, 12, 31):
        return "month_12"
    return f"month_{d.month}"

def week_dest(idx: int) -> str:
    return f"week_{idx:02d}"

def day_dest(d: date) -> str:
    return f"day_{d.isoformat()}"

def measure_text(text: str, font: str, size: int) -> float:
    return pdfmetrics.stringWidth(text, font, size)
 
def week_index_for_weekstart(ws: date) -> int:
    """Return week index (0-based) for a given week start date."""
    delta = ws - WEEK0_START
    return delta.days // 7


# --------------------------
# Styles + Fonts
# --------------------------

def register_fonts() -> None:
    if not os.path.exists(DEJAVU_TTF):
        raise FileNotFoundError(
            f"DejaVu font not found at: {DEJAVU_TTF}\n"
            f"Edit DEJAVU_TTF in the script to point to a valid DejaVuSans.ttf."
        )
    pdfmetrics.registerFont(TTFont("DejaVu", DEJAVU_TTF))

styles = getSampleStyleSheet()
styles["Normal"].fontName = "DejaVu"
styles["Title"].fontName = "DejaVu"

COVER_TITLE = ParagraphStyle("cover_title", parent=styles["Title"], fontSize=72, alignment=1)
MONTH_TITLE = ParagraphStyle("month_title", parent=styles["Title"], fontSize=18, spaceAfter=6)
NAV_STYLE = ParagraphStyle("nav_style", parent=styles["Normal"], fontSize=7, textColor=NAV_TEXT)
LINK_CELL = ParagraphStyle("link_cell", parent=styles["Normal"], fontSize=10, textColor=LINK_TEXT)

NOTES_SYMBOLS = ["○","◔","◑","◕","●","□","■","△","▲","◇","◆","＋"]


# --------------------------
# Navigation drawing
# --------------------------

def draw_nav_with_links(canv, x: float, y: float, items: List[Tuple[str, str]],
                        font="DejaVu", size=8, sep=" | ", pad=2) -> None:
    canv.setFont(font, size)
    canv.setFillColor(NAV_TEXT)
    cur = x
    sep_w = measure_text(sep, font, size)
    for i, (label, dest) in enumerate(items):
        lw = measure_text(label, font, size)
        canv.drawString(cur, y, label)
        # Larger invisible tap zone
        canv.linkRect(
            "",
            dest,
            (cur - pad, y - 6, cur + lw + pad, y - 6 + size + 10),
            relative=1,
            thickness=0,
        )
        cur += lw
        if i != len(items) - 1:
            canv.drawString(cur, y, sep)
            cur += sep_w


# --------------------------
# Flowables
# --------------------------

class Bookmark(Flowable):
    """Creates a named destination on the current page."""
    def __init__(self, name: str):
        super().__init__()
        self.name = name

    def wrap(self, aw, ah):
        return (0, 0)

    def draw(self):
        self.canv.bookmarkPage(self.name)


class MonthlyCalendar(Flowable):
    """
    Monthly calendar block with:
    - Week starts Saturday
    - Week number column (clickable full cell) -> weekly page
    - Day cells clickable -> daily page
    - Weekend tint + holiday/inservice tint
    """
    def __init__(
        self,
        year: int,
        month: int,
        width: float,
        height: float,
        weeks: List[List[int]],
        row_week_dest: Dict[int, str],
        day_dest_map: Dict[int, str],
    ):
        super().__init__()
        self.year = year
        self.month = month
        self.width = width
        self.height = height
        self.weeks = weeks
        self.row_week_dest = row_week_dest  # key: row index (1..n)
        self.day_dest_map = day_dest_map    # key: day number (1..31)

    def wrap(self, aw, ah):
        return (self.width, self.height)

    def draw(self):
        c = self.canv
        w = self.width
        cal_h = self.height

        header_h = 7 * mm
        rows = 1 + len(self.weeks)
        row_h = (cal_h - header_h) / (rows - 1)

        wk_w = 10 * mm
        day_w = (w - wk_w) / 7.0

        # Header background
        c.setFillColor(HEADER)
        c.rect(0, cal_h - header_h, w, header_h, stroke=0, fill=1)

        # Weekend tint (Sat + Sun) across body
        body_y0 = cal_h - header_h - (rows - 1) * row_h
        c.setFillColor(WEEKEND)
        c.rect(wk_w, body_y0, day_w * 2, (rows - 1) * row_h, stroke=0, fill=1)

        # Holiday tint
        for r, wk in enumerate(self.weeks, start=1):
            for ci, dnum in enumerate(wk):
                if dnum == 0:
                    continue
                dt = date(self.year, self.month, dnum)
                if dt in SCHOOL_DAYS_OFF:
                    x = wk_w + ci * day_w
                    y = cal_h - header_h - r * row_h
                    c.setFillColor(HOLIDAY)
                    c.rect(x, y, day_w, row_h, stroke=0, fill=1)

        # Grid
        c.setStrokeColor(colors.grey)
        c.setLineWidth(0.25)

        c.rect(0, body_y0, w, header_h + (rows - 1) * row_h, stroke=1, fill=0)
        c.line(wk_w, body_y0, wk_w, cal_h)
        for i in range(1, 8):
            c.line(wk_w + i * day_w, body_y0, wk_w + i * day_w, cal_h)

        c.line(0, cal_h - header_h, w, cal_h - header_h)
        for r in range(1, rows):
            c.line(0, cal_h - header_h - r * row_h, w, cal_h - header_h - r * row_h)

        # Header labels
        c.setFont("DejaVu", 9)
        c.setFillColor(colors.black)
        c.drawCentredString(wk_w / 2, cal_h - header_h + 2, "Wk")
        for i, lab in enumerate(["S", "S", "M", "T", "W", "T", "F"]):
            c.drawCentredString(wk_w + i * day_w + day_w / 2, cal_h - header_h + 2, lab)

        # Week numbers + links; day numbers + links
        for r, wk in enumerate(self.weeks, start=1):
            y = cal_h - header_h - r * row_h
            first = next((d for d in wk if d != 0), None)
            if first:
                wkno = str(month_week_no_for(date(self.year, self.month, first)))
                c.drawCentredString(wk_w / 2, y + row_h - 12, wkno)

                # Full week-number cell clickable
                dest = self.row_week_dest[r]
                c.linkRect("", dest, (0, y, wk_w, y + row_h), relative=1, thickness=0)

            for ci, dnum in enumerate(wk):
                if dnum == 0:
                    continue
                x = wk_w + ci * day_w
                c.drawString(x + 2, y + row_h - 12, str(dnum))

                # Full day cell clickable
                dest = self.day_dest_map[dnum]
                c.linkRect("", dest, (x, y, x + day_w, y + row_h), relative=1, thickness=0)


class WeeklyPage(Flowable):
    """Weekly overview page: 2 rows x 4 cells; day cells clickable to daily pages."""
    def __init__(self, week_idx: int, week_days: List[date], dests: Dict[str, str], day_dests: List[str]):
        super().__init__()
        self.week_idx = week_idx
        self.week_days = week_days
        self.dests = dests
        self.day_dests = day_dests
        self.w = 0
        self.h = 0

    def wrap(self, aw, ah):
        self.w, self.h = aw, ah
        return (aw, ah)

    def draw(self):
        c = self.canv
        w, h = self.w, self.h

        c.setFont("DejaVu", 18)
        c.setFillColor(colors.black)
        c.drawString(0, h - 22, f"Week {self.week_idx}")

        draw_nav_with_links(
            c, 0, h - 38,
            [
                ("Contents", self.dests["contents"]),
                ("Year", self.dests["year"]),
                ("Month", self.dests["month"]),
                ("Week", self.dests["week"]),
                ("Extra Notes", self.dests["notes"]),
            ],
        )

        # Full-page 2x4 layout (within margins)
        top_reserved = 52
        grid_w = w
        grid_h = h - top_reserved
        cw = grid_w / 4.0
        rh = grid_h / 2.0

        c.setStrokeColor(GRID)
        c.setLineWidth(0.6)

        for i in range(8):
            col = i % 4
            row = i // 4
            x0 = col * cw
            y0 = (1 - row) * rh

            bg = None
            if i < 7:
                d = self.week_days[i]
                if d in SCHOOL_DAYS_OFF:
                    bg = HOLIDAY
                elif d.weekday() >= 5:
                    bg = WEEKEND

            if bg:
                c.setFillColor(bg)
                c.rect(x0, y0, cw, rh, stroke=0, fill=1)

            c.setFillColor(colors.white)
            c.rect(x0, y0, cw, rh, stroke=1, fill=0)

            c.setFillColor(colors.black)
            c.setFont("DejaVu", 9)

            label = (
                f"{self.week_days[i].strftime('%A')} {self.week_days[i].strftime('%d %b')}"
                if i < 7 else
                "Long-term goals"
            )
            c.drawString(x0 + 5, y0 + rh - 14, label)

            # Full cell clickable for day cells
            if i < 7:
                c.linkRect("", self.day_dests[i], (x0, y0, x0 + cw, y0 + rh), relative=1, thickness=0)


class DailyPage(Flowable):
    """Daily page: header + 20x27 light grid; weekend background tint."""
    def __init__(self, week_idx: int, day: date, dests: Dict[str, str]):
        super().__init__()
        self.week_idx = week_idx
        self.day = day
        self.dests = dests
        self.w = 0
        self.h = 0

    def wrap(self, aw, ah):
        self.w, self.h = aw, ah
        return (aw, ah)

    def draw(self):
        c = self.canv
        w, h = self.w, self.h

        # Weekend very light background
        if self.day.weekday() >= 5:
            c.setFillColor(WEEKEND)
            c.rect(0, 0, w, h, stroke=0, fill=1)

        header_h = 18 * mm
        grid_h = h - header_h

        # Header text
        c.setFont("DejaVu", 9)
        c.setFillColor(colors.black)
        c.drawString(0, h - 14, f"Week {self.week_idx}")
        c.drawRightString(w, h - 14, self.day.strftime("%A %d %B %Y"))

        # Nav row
        draw_nav_with_links(
            c, 0, h - header_h + 4,
            [
                ("Contents", self.dests["contents"]),
                ("Year", self.dests["year"]),
                ("Month", self.dests["month"]),
                ("Week", self.dests["week"]),
                ("Extra Notes", self.dests["notes"]),
            ],
        )

        # Grid (20 cols x 27 rows)
        cw = w / GRID_COLS
        rh = grid_h / GRID_ROWS

        c.setStrokeColor(GRID_DAILY)
        c.setLineWidth(0.4)
        for i in range(GRID_COLS + 1):
            c.line(i * cw, 0, i * cw, grid_h)
        for j in range(GRID_ROWS + 1):
            c.line(0, j * rh, w, j * rh)


class ExtraNotesGridPage(Flowable):
    """Grid-only page with nav and page number (page number drawn by on_page)."""
    def __init__(self, dests: Dict[str, str]):
        super().__init__()
        self.dests = dests
        self.w = 0
        self.h = 0

    def wrap(self, aw, ah):
        self.w, self.h = aw, ah
        return (aw, ah)

    def draw(self):
        c = self.canv
        w, h = self.w, self.h

        cw = w / GRID_COLS
        rh = h / GRID_ROWS

        c.setStrokeColor(GRID_DAILY)
        c.setLineWidth(0.4)
        for i in range(GRID_COLS + 1):
            c.line(i * cw, 0, i * cw, h)
        for j in range(GRID_ROWS + 1):
            c.line(0, j * rh, w, j * rh)

        draw_nav_with_links(
            c, 0, h - 10,
            [
                ("Contents", self.dests["contents"]),
                ("Year", self.dests["year"]),
                ("Month", self.dests["month"]),
                ("Extra Notes", self.dests["notes"]),
            ],
        )


# --------------------------
# Doc
# --------------------------

class PlannerDoc(BaseDocTemplate):
    def __init__(self, filename: str, **kw):
        super().__init__(filename, **kw)
        self.bookmark_pages: Dict[str, int] = {}

    def afterFlowable(self, flowable):
        if isinstance(flowable, Bookmark):
            self.bookmark_pages[flowable.name] = self.page


def on_page(canvas, doc):
    # Bottom-right page number
    canvas.setFont("DejaVu", 8)
    canvas.drawRightString(PAGE_W - 15 * mm, 10 * mm, str(doc.page))


def build(output_path: str, contents_pages: Dict[str, int] | None = None) -> Dict[str, int]:
    doc = PlannerDoc(
        output_path,
        pagesize=PAGE_SIZE,
        leftMargin=MARG_L,
        rightMargin=MARG_R,
        topMargin=MARG_T,
        bottomMargin=MARG_B,
    )

    frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="F")
    doc.addPageTemplates([PageTemplate(id="T", frames=[frame], onPage=on_page)])

    DEST_CONTENTS = "contents"
    DEST_YEAR = "year"
    DEST_MONTH = lambda m: f"month_{m}"
    DEST_WEEK = lambda w: f"week_{w:02d}"
    DEST_DAY = lambda d: f"day_{d.isoformat()}"
    DEST_NOTES = "extra_notes"

    story: List[Flowable] = []

    # ---------------- Cover ----------------
    story += [
        Spacer(1, 100),
        Paragraph("2026 Planner", COVER_TITLE),
        PageBreak(),
    ]

    # ---------------- Contents (2 pages) ----------------
    story += [Bookmark(DEST_CONTENTS), Paragraph("Contents", styles["Title"])]

    items = [("2026 Overview", DEST_YEAR)] + \
            [(f"{calendar.month_name[m]} 2026", DEST_MONTH(m)) for m in range(1, 13)] + \
            [("Extra Notes", DEST_NOTES)]

    rows = [["Topic", "Page"]]
    for label, dest in items:
        p = str(contents_pages.get(dest, "")) if contents_pages else ""
        rows.append([
            Paragraph(f'<a href="#{dest}">{label}</a>', LINK_CELL),
            Paragraph(f'<a href="#{dest}">{p}</a>', LINK_CELL),
        ])

    while len(rows) < 35:
        rows.append(["", ""])

    t = Table(rows, colWidths=[doc.width * 0.75, doc.width * 0.25])
    t.setStyle(TableStyle([
        ("FONT", (0, 0), (-1, -1), "DejaVu"),
        ("BACKGROUND", (0, 0), (-1, 0), HEADER),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    story += [t, PageBreak()]

    # Second contents page (blank indexing)
    story += [Paragraph("Contents", styles["Title"])]
    blank = [["Topic", "Page"]] + [["", ""] for _ in range(34)]
    t2 = Table(blank, colWidths=[doc.width * 0.75, doc.width * 0.25])
    t2.setStyle(TableStyle([
        ("FONT", (0, 0), (-1, -1), "DejaVu"),
        ("BACKGROUND", (0, 0), (-1, 0), HEADER),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
    ]))
    story += [t2, PageBreak()]

    # ---------------- Year overview (1 page) ----------------
    story += [Bookmark(DEST_YEAR), Paragraph("2026 Overview", styles["Title"])]

    year_cal = calendar.Calendar(calendar.SATURDAY)
    year_rows: List[List[Table]] = []

    for r0 in range(0, 12, 3):
        row_cells = []
        for m in range(r0 + 1, r0 + 4):
            data = [[calendar.month_name[m]], ["S", "S", "M", "T", "W", "T", "F"]]
            for wk in year_cal.monthdayscalendar(YEAR, m):
                data.append(["" if d == 0 else d for d in wk])

            tbl = Table(data, colWidths=[7 * mm] * 7)

            sty = [
                ("FONT", (0, 0), (-1, -1), "DejaVu", 6.5),
                ("SPAN", (0, 0), (-1, 0)),
                ("ALIGN", (0, 0), (-1, 0), "CENTER"),
                ("BACKGROUND", (0, 1), (-1, 1), HEADER),
                ("BACKGROUND", (0, 2), (1, -1), WEEKEND),
                ("GRID", (0, 1), (-1, -1), 0.25, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]

            # Shade holidays/inservice
            for rr in range(2, len(data)):
                for cc in range(7):
                    dnum = data[rr][cc]
                    if dnum != "" and date(YEAR, m, int(dnum)) in SCHOOL_DAYS_OFF:
                        sty.append(("BACKGROUND", (cc, rr), (cc, rr), HOLIDAY))

            tbl.setStyle(TableStyle(sty))
            row_cells.append(tbl)

        year_rows.append(row_cells)

    # Fit 3 across x 4 down
    year_table = Table(
        year_rows,
        colWidths=[doc.width / 3] * 3,
        rowHeights=[(doc.height - 45 * mm) / 4] * 4,
        style=[("VALIGN", (0, 0), (-1, -1), "TOP")],
    )
    story += [year_table, PageBreak()]

    # ---------------- Monthly pages ----------------
    month_cal = calendar.Calendar(calendar.SATURDAY)
    cal_h = doc.height * 0.40

    for m in range(1, 13):
        story += [Bookmark(DEST_MONTH(m)), Paragraph(f"{calendar.month_name[m]} 2026", MONTH_TITLE)]

        weeks = month_cal.monthdayscalendar(YEAR, m)

        # map row (1..n) -> weekly dest
        row_week_dest: Dict[int, str] = {}
        for r, wk in enumerate(weeks, start=1):
            if wk[0] != 0:
                ws = date(YEAR, m, wk[0])
            else:
                first = next((d for d in wk if d != 0), 1)
                ci = wk.index(first)
                ws = date(YEAR, m, first) - timedelta(days=ci)
            widx = week_index_for_weekstart(ws)
            row_week_dest[r] = DEST_WEEK(widx)

        # map day number -> day dest
        day_dest_map = {d: DEST_DAY(date(YEAR, m, d)) for d in range(1, calendar.monthrange(YEAR, m)[1] + 1)}

        story += [
            MonthlyCalendar(YEAR, m, doc.width, cal_h, weeks, row_week_dest, day_dest_map),
            Spacer(1, 6),
        ]

        # Notes table (no shading, easy symbols)
        notes = [[NOTES_SYMBOLS[i], ""] for i in range(len(NOTES_SYMBOLS))]
        nt = Table(
            notes,
            colWidths=[10 * mm, doc.width - 10 * mm],
            rowHeights=[(doc.height - cal_h - 26 * mm) / len(NOTES_SYMBOLS)] * len(NOTES_SYMBOLS),
        )
        nt.setStyle(TableStyle([
            ("FONT", (0, 0), (-1, -1), "DejaVu", 11),
            ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ]))
        story += [nt, Spacer(1, 4)]

        # Footer nav (text links are ok; actual tap zones on daily/weekly are drawn)
        story += [
            Paragraph(
                f'<a href="#{DEST_CONTENTS}">Contents</a> | '
                f'<a href="#{DEST_YEAR}">Year</a> | '
                f'<a href="#{DEST_MONTH(m)}">Month</a> | '
                f'<a href="#{DEST_NOTES}">Extra Notes</a>',
                NAV_STYLE,
            ),
            PageBreak(),
        ]

    # ---------------- Weekly + Daily pages ----------------
    iso_weeks: List[List[date]] = [
        [WEEK0_START + timedelta(days=7 * w + i) for i in range(7)]
        for w in range(WEEK_COUNT)
    ]

    for idx, wk in enumerate(iso_weeks):
        wk_dest = DEST_WEEK(idx)
        day_dests = [DEST_DAY(d) for d in wk]
        wk_month_dest = clamp_month_dest(wk[0])

        story += [
            Bookmark(wk_dest),
            WeeklyPage(
                idx,
                wk,
                dests={
                    "contents": DEST_CONTENTS,
                    "year": DEST_YEAR,
                    "month": wk_month_dest,
                    "week": wk_dest,
                    "notes": DEST_NOTES,
                },
                day_dests=day_dests,
            ),
            PageBreak(),
        ]

        for d in wk:
            story += [
                Bookmark(DEST_DAY(d)),
                DailyPage(
                    idx,
                    d,
                    dests={
                        "contents": DEST_CONTENTS,
                        "year": DEST_YEAR,
                        "month": clamp_month_dest(d),
                        "week": wk_dest,
                        "notes": DEST_NOTES,
                    },
                ),
                PageBreak(),
            ]

    # ---------------- Extra Notes ----------------
    story += [
        Bookmark(DEST_NOTES),
        Spacer(1, 120),
        Paragraph("Extra Notes", ParagraphStyle("en", parent=styles["Title"], fontSize=28, alignment=1)),
        Paragraph(
            f'<a href="#{DEST_CONTENTS}">Contents</a> | '
            f'<a href="#{DEST_YEAR}">Year</a> | '
            f'<a href="#month_1">Month</a> | '
            f'<a href="#{DEST_NOTES}">Extra Notes</a>',
            NAV_STYLE,
        ),
        PageBreak(),
    ]

    for _ in range(100):
        story += [
            ExtraNotesGridPage({"contents": DEST_CONTENTS, "year": DEST_YEAR, "month": "month_1", "notes": DEST_NOTES}),
            PageBreak(),
        ]

    doc.build(story)
    return doc.bookmark_pages


def main():
    register_fonts()

    # 2-pass build so the contents page numbers are correct:
    tmp = "_tmp_pass1.pdf"
    if os.path.exists(tmp):
        os.remove(tmp)
    if os.path.exists(OUT_PDF):
        os.remove(OUT_PDF)

    pages = build(tmp, contents_pages=None)
    contents_pages = {k: pages.get(k, "") for k in (["year", "extra_notes"] + [f"month_{m}" for m in range(1, 13)])}

    build(OUT_PDF, contents_pages=contents_pages)

    try:
        os.remove(tmp)
    except OSError:
        pass

    print(f"✅ Wrote: {OUT_PDF}")


if __name__ == "__main__":
    main()
