
"""
DIKA JOURNAL - Excel Report Builder
Desain Blue Professional
3 Sheet: Ringkasan, Data Jurnal, Rekap
"""

from collections import Counter, defaultdict
from datetime import datetime
from io import BytesIO

from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.worksheet.table import Table, TableStyleInfo
from openpyxl.utils import get_column_letter
from openpyxl.formatting.rule import DataBarRule


# ============================================================
# KONFIGURASI DESAIN
# ============================================================

NAVY = "203864"
BLUE = "4472C4"
PALE_BLUE = "EAF0F8"
WHITE = "FFFFFF"
DARK = "263238"
MUTED = "526783"
BORDER = "D7E0EA"

MOOD_LABELS = [
    "😊 Bahagia",
    "😐 Biasa saja",
    "😔 Sedih",
    "😡 Marah",
    "😴 Lelah",
    "🤔 Berpikir",
    "🔥 Semangat",
    "❤️ Bersyukur",
    "😰 Cemas",
]

MONTHS_ID = [
    "Januari", "Februari", "Maret", "April",
    "Mei", "Juni", "Juli", "Agustus",
    "September", "Oktober", "November", "Desember"
]


# ============================================================
# HELPER FUNCTIONS
# ============================================================

def _get(item, name, default=None):
    value = getattr(item, name, default)
    return default if value is None else value


def _mood_key(value):
    if not value:
        return "Tidak dicatat"

    value = str(value).strip()

    aliases = {
        "Bahagia": "😊 Bahagia",
        "Biasa saja": "😐 Biasa saja",
        "Sedih": "😔 Sedih",
        "Marah": "😡 Marah",
        "Lelah": "😴 Lelah",
        "Berpikir": "🤔 Berpikir",
        "Semangat": "🔥 Semangat",
        "Bersyukur": "❤️ Bersyukur",
        "Cemas": "😰 Cemas",
    }

    if value in MOOD_LABELS:
        return value

    if value in aliases:
        return aliases[value]

    for label in MOOD_LABELS:
        if value.endswith(label.split(" ", 1)[-1]):
            return label

    return "Lainnya"


def _period_key(value, group_by):
    if value is None:
        return (9999, 99, 99)

    if group_by == "year":
        return (value.year, 0, 0)

    if group_by == "month":
        return (value.year, value.month, 0)

    return (value.year, value.month, value.day)


def _period_label(value, group_by):
    if value is None:
        return "Tanpa tanggal"

    if group_by == "year":
        return str(value.year)

    if group_by == "month":
        return (
            f"{MONTHS_ID[value.month - 1]} "
            f"{value.year}"
        )

    return value.strftime("%d-%m-%Y")


# ============================================================
# STYLE FUNCTIONS
# ============================================================

def _section(ws, cell_range, title):
    ws.merge_cells(cell_range)

    cell = ws[cell_range.split(":")[0]]
    cell.value = title

    cell.fill = PatternFill(
        "solid",
        fgColor=NAVY
    )

    cell.font = Font(
        name="Aptos",
        size=10,
        bold=True,
        color=WHITE
    )

    cell.alignment = Alignment(
        vertical="center"
    )

    ws.row_dimensions[cell.row].height = 22


def _header(ws, row, first_col, last_col):
    for col in range(first_col, last_col + 1):

        cell = ws.cell(row, col)

        cell.fill = PatternFill(
            "solid",
            fgColor=NAVY
        )

        cell.font = Font(
            name="Aptos",
            size=10,
            bold=True,
            color=WHITE
        )

        cell.alignment = Alignment(
            horizontal="center",
            vertical="center",
            wrap_text=True
        )

        cell.border = Border(
            bottom=Side(
                style="medium",
                color=BLUE
            )
        )

    ws.row_dimensions[row].height = 32


def _body(ws, first_row, last_row, first_col, last_col):
    line = Side(
        style="hair",
        color=BORDER
    )

    for row in range(first_row, last_row + 1):

        for col in range(first_col, last_col + 1):

            cell = ws.cell(row, col)

            cell.font = Font(
                name="Aptos",
                size=10,
                color=DARK
            )

            cell.alignment = Alignment(
                vertical="top",
                wrap_text=True
            )

            cell.border = Border(
                bottom=line
            )

            if row % 2 == 0:
                cell.fill = PatternFill(
                    "solid",
                    fgColor=PALE_BLUE
                )


def _kpi(ws, first_col, last_col, label, value, note):

    ws.merge_cells(
        start_row=5,
        start_column=first_col,
        end_row=5,
        end_column=last_col
    )

    ws.merge_cells(
        start_row=6,
        start_column=first_col,
        end_row=7,
        end_column=last_col
    )

    ws.merge_cells(
        start_row=8,
        start_column=first_col,
        end_row=8,
        end_column=last_col
    )

    for row in range(5, 9):

        for col in range(first_col, last_col + 1):

            ws.cell(row, col).fill = PatternFill(
                "solid",
                fgColor=PALE_BLUE
            )

            ws.cell(row, col).border = Border(
                left=Side(style="thin", color=WHITE),
                right=Side(style="thin", color=WHITE),
                top=Side(style="thin", color=WHITE),
                bottom=Side(style="thin", color=WHITE),
            )

    label_cell = ws.cell(5, first_col, label.upper())

    label_cell.font = Font(
        name="Aptos",
        size=9,
        bold=True,
        color=MUTED
    )

    label_cell.alignment = Alignment(
        horizontal="center",
        vertical="center"
    )

    value_cell = ws.cell(6, first_col, value)

    value_cell.font = Font(
        name="Aptos Display",
        size=18,
        bold=True,
        color=NAVY
    )

    value_cell.alignment = Alignment(
        horizontal="center",
        vertical="center",
        wrap_text=True
    )

    note_cell = ws.cell(8, first_col, note)

    note_cell.font = Font(
        name="Aptos",
        size=8,
        color=MUTED
    )

    note_cell.alignment = Alignment(
        horizontal="center",
        vertical="center",
        wrap_text=True
    )


# ============================================================
# MAIN WORKBOOK GENERATOR
# ============================================================

def build_journal_workbook(
    entries,
    start_date=None,
    end_date=None,
    group_by="month"
):
    """
    Membuat workbook Excel tiga sheet:
    1. Ringkasan
    2. Data Jurnal
    3. Rekap

    Mengembalikan objek BytesIO.
    """

    entries = list(entries or [])

    workbook = Workbook()

    summary = workbook.active
    summary.title = "Ringkasan"

    data_ws = workbook.create_sheet("Data Jurnal")
    recap = workbook.create_sheet("Rekap")


    # ========================================================
    # SHEET 1: RINGKASAN
    # ========================================================

    summary.sheet_view.showGridLines = False
    summary.sheet_properties.tabColor = NAVY

    summary.merge_cells("A1:H1")

    summary["A1"] = "DIKA JOURNAL"

    summary["A1"].font = Font(
        name="Aptos Display",
        size=22,
        bold=True,
        color=WHITE
    )

    summary["A1"].alignment = Alignment(
        vertical="center"
    )

    for row in summary["A1:H1"]:
        for cell in row:
            cell.fill = PatternFill(
                "solid",
                fgColor=NAVY
            )

    summary.row_dimensions[1].height = 42

    summary.merge_cells("A2:H2")

    summary["A2"] = (
        "PERSONAL JOURNAL REPORT | "
        "ARSIP DAN ANALISIS JURNAL PRIBADI"
    )

    summary["A2"].font = Font(
        name="Aptos",
        size=10,
        color=MUTED,
        italic=True
    )

    summary.row_dimensions[2].height = 23

    group_names = {
        "day": "Harian",
        "month": "Bulanan",
        "year": "Tahunan"
    }

    summary.merge_cells("A3:H3")

    summary["A3"] = (
        f"Periode: "
        f"{start_date.strftime('%d-%m-%Y') if start_date else 'Semua tanggal'}"
        f" s.d. "
        f"{end_date.strftime('%d-%m-%Y') if end_date else 'Semua tanggal'}"
        f" | Pengelompokan: "
        f"{group_names.get(group_by, 'Bulanan')}"
    )

    summary["A3"].font = Font(
        name="Aptos",
        size=9,
        color=MUTED
    )

    # --------------------------------------------------------
    # HITUNG STATISTIK
    # --------------------------------------------------------

    mood_counts = Counter(
        _mood_key(_get(item, "mood"))
        for item in entries
    )

    category_counts = Counter(
        _get(item, "category") or "Tidak berkategori"
        for item in entries
    )

    physical_count = sum(
        bool(_get(item, "physical_condition"))
        for item in entries
    )

    time_count = sum(
        bool(_get(item, "journal_time"))
        for item in entries
    )

    active_days = len({
        _get(item, "journal_date")
        for item in entries
        if _get(item, "journal_date")
    })

    average = (
        round(len(entries) / active_days, 2)
        if active_days else 0
    )

    dominant = (
        mood_counts.most_common(1)[0][0]
        if mood_counts else "Belum ada data"
    )

    # --------------------------------------------------------
    # KARTU STATISTIK
    # --------------------------------------------------------

    _kpi(
        summary, 1, 2,
        "Total Jurnal",
        len(entries),
        "Catatan dalam periode"
    )

    _kpi(
        summary, 3, 4,
        "Mood Dominan",
        dominant,
        "Suasana hati paling sering"
    )

    _kpi(
        summary, 5, 6,
        "Kategori",
        len(category_counts),
        "Kategori tercatat"
    )

    _kpi(
        summary, 7, 8,
        "Kondisi Fisik",
        physical_count,
        "Jurnal dengan kondisi fisik"
    )

    # --------------------------------------------------------
    # INFORMASI TAMBAHAN
    # --------------------------------------------------------

    _section(
        summary,
        "A10:D10",
        "INFORMASI DAN STATISTIK TAMBAHAN"
    )

    _section(
        summary,
        "E10:H10",
        "RINGKASAN PENCATATAN"
    )

    left_stats = [
        (
            "Tanggal dibuat",
            datetime.now().strftime("%d-%m-%Y %H:%M")
        ),
        ("Total jurnal", len(entries)),
        ("Jurnal dengan jam", time_count),
        ("Hari dengan jurnal", active_days),
        ("Rata-rata jurnal per hari aktif", average),
    ]

    right_stats = [
        (
            "Mood tercatat",
            sum(
                v for k, v in mood_counts.items()
                if k != "Tidak dicatat"
            )
        ),
        (
            "Mood tidak dicatat",
            mood_counts.get("Tidak dicatat", 0)
        ),
        ("Jumlah kategori", len(category_counts)),
        ("Kondisi fisik tercatat", physical_count),
        ("Jam tercatat", time_count),
    ]

    for row, (label, value) in enumerate(
        left_stats,
        start=11
    ):

        summary.cell(row, 1, label)
        summary.cell(row, 2, value)

        summary.merge_cells(
            start_row=row,
            start_column=2,
            end_row=row,
            end_column=4
        )

    for row, (label, value) in enumerate(
        right_stats,
        start=11
    ):

        summary.cell(row, 5, label)
        summary.cell(row, 6, value)

        summary.merge_cells(
            start_row=row,
            start_column=6,
            end_row=row,
            end_column=8
        )

    _body(summary, 11, 15, 1, 8)

    for row in range(11, 16):
        for col in (2, 6):

            summary.cell(row, col).font = Font(
                name="Aptos",
                size=10,
                bold=True,
                color=NAVY
            )

    # --------------------------------------------------------
    # DISTRIBUSI SUASANA HATI
    # --------------------------------------------------------

    _section(
        summary,
        "A17:C17",
        "DISTRIBUSI SUASANA HATI"
    )

    for col, title in enumerate(
        ["Suasana hati", "Jumlah", "Persentase"],
        start=1
    ):
        summary.cell(18, col, title)

    _header(summary, 18, 1, 3)

    mood_order = MOOD_LABELS + [
        "Lainnya",
        "Tidak dicatat"
    ]

    for row, mood in enumerate(
        mood_order,
        start=19
    ):

        count = mood_counts.get(mood, 0)

        summary.cell(row, 1, mood)
        summary.cell(row, 2, count)

        summary.cell(
            row,
            3,
            count / len(entries) if entries else 0
        )

        summary.cell(row, 3).number_format = "0.0%"

    mood_end = 18 + len(mood_order)

    _body(
        summary,
        19,
        mood_end,
        1,
        3
    )

    # --------------------------------------------------------
    # DISTRIBUSI KATEGORI
    # --------------------------------------------------------

    _section(
        summary,
        "E17:G17",
        "DISTRIBUSI KATEGORI"
    )

    for col, title in enumerate(
        ["Kategori", "Jumlah", "Persentase"],
        start=5
    ):
        summary.cell(18, col, title)

    _header(summary, 18, 5, 7)

    category_rows = (
        category_counts.most_common()
        or [("Belum ada data", 0)]
    )

    for row, (category, count) in enumerate(
        category_rows,
        start=19
    ):

        summary.cell(row, 5, category)
        summary.cell(row, 6, count)

        summary.cell(
            row,
            7,
            count / len(entries) if entries else 0
        )

        summary.cell(row, 7).number_format = "0.0%"

    category_end = 18 + len(category_rows)

    _body(
        summary,
        19,
        category_end,
        5,
        7
    )

    # --------------------------------------------------------
    # GRAFIK DISTRIBUSI MOOD
    # --------------------------------------------------------

    mood_chart = BarChart()

    mood_chart.type = "bar"
    mood_chart.style = 10

    mood_chart.title = "Distribusi Suasana Hati"
    mood_chart.y_axis.title = "Suasana hati"
    mood_chart.x_axis.title = "Jumlah jurnal"

    mood_chart.height = 8
    mood_chart.width = 15
    mood_chart.legend = None

    mood_chart.add_data(
        Reference(
            summary,
            min_col=2,
            min_row=18,
            max_row=mood_end
        ),
        titles_from_data=True
    )

    mood_chart.set_categories(
        Reference(
            summary,
            min_col=1,
            min_row=19,
            max_row=mood_end
        )
    )

    summary.add_chart(
        mood_chart,
        "A32"
    )


    # ========================================================
    # SHEET 2: DATA JURNAL
    # ========================================================

    data_ws.sheet_view.showGridLines = False
    data_ws.sheet_properties.tabColor = BLUE
    data_ws.sheet_view.zoomScale = 85

    data_ws.freeze_panes = "D2"

    data_ws.sheet_properties.pageSetUpPr.fitToPage = True
    data_ws.page_setup.orientation = "landscape"
    data_ws.page_setup.fitToWidth = 1
    data_ws.page_setup.fitToHeight = 0

    data_ws.print_title_rows = "1:1"

    data_ws.page_margins.left = 0.25
    data_ws.page_margins.right = 0.25

    headers = [
        "No.",
        "Tanggal",
        "Jam",
        "Judul",
        "Isi Jurnal",
        "Kategori",
        "Suasana Hati",
        "Kondisi Fisik",
        "Tag"
    ]

    data_ws.append(headers)

    for number, item in enumerate(
        entries,
        start=1
    ):

        journal_time = _get(
            item,
            "journal_time"
        )

        data_ws.append([
            number,
            _get(item, "journal_date"),
            (
                journal_time.strftime("%H:%M")
                if journal_time else ""
            ),
            _get(item, "title", "") or "",
            _get(item, "content", "") or "",
            _get(item, "category", "") or "",
            _get(item, "mood", "") or "",
            _get(item, "physical_condition", "") or "",
            _get(item, "tags", "") or "",
        ])

    _header(
        data_ws,
        1,
        1,
        9
    )

    if entries:

        _body(
            data_ws,
            2,
            data_ws.max_row,
            1,
            9
        )

        table = Table(
            displayName="JournalData",
            ref=f"A1:I{data_ws.max_row}"
        )

        table.tableStyleInfo = TableStyleInfo(
            name="TableStyleMedium2",
            showFirstColumn=False,
            showLastColumn=False,
            showRowStripes=True,
            showColumnStripes=False
        )

        data_ws.add_table(table)

    else:

        data_ws["A2"] = (
            "Belum ada jurnal pada periode yang dipilih."
        )

        data_ws.merge_cells("A2:I2")

        data_ws["A2"].font = Font(
            name="Aptos",
            italic=True,
            color=MUTED
        )

    # --------------------------------------------------------
    # LEBAR KOLOM
    # --------------------------------------------------------

    widths = {
        "A": 7,
        "B": 14,
        "C": 10,
        "D": 28,
        "E": 62,
        "F": 19,
        "G": 21,
        "H": 23,
        "I": 24,
    }

    for col, width in widths.items():
        data_ws.column_dimensions[col].width = width

    # --------------------------------------------------------
    # FORMAT TANGGAL DAN TINGGI BARIS
    # --------------------------------------------------------

    for row in range(2, data_ws.max_row + 1):

        data_ws.cell(
            row,
            2
        ).number_format = "DD MMM YYYY"

        content = str(
            data_ws.cell(row, 5).value or ""
        )

        title = str(
            data_ws.cell(row, 4).value or ""
        )

        lines = max(
            1,
            min(
                8,
                (max(len(content), len(title)) // 85) + 1
            )
        )

        data_ws.row_dimensions[row].height = max(
            30,
            lines * 18
        )

        for col in (1, 2, 3):

            data_ws.cell(row, col).alignment = Alignment(
                horizontal="center",
                vertical="top"
            )

    data_ws.auto_filter.ref = (
        f"A1:I{data_ws.max_row}"
    )

    data_ws.print_area = (
        f"A1:I{max(2, data_ws.max_row)}"
    )


    # ========================================================
    # SHEET 3: REKAP
    # ========================================================

    recap.sheet_view.showGridLines = False
    recap.sheet_properties.tabColor = "8FAADC"
    recap.sheet_view.zoomScale = 85

    recap.freeze_panes = "C2"

    recap.sheet_properties.pageSetUpPr.fitToPage = True
    recap.page_setup.orientation = "landscape"
    recap.page_setup.fitToWidth = 1
    recap.page_setup.fitToHeight = 0

    recap.print_title_rows = "1:1"

    recap_headers = [
        "Periode",
        "Jumlah Jurnal",
        *MOOD_LABELS,
        "Mood lainnya / tidak dicatat",
        "Kondisi fisik tercatat",
        "Mood dominan",
        "Persentase mood dominan",
    ]

    recap.append(recap_headers)

    grouped = defaultdict(
        lambda: {
            "total": 0,
            "moods": Counter(),
            "physical": 0,
            "label": ""
        }
    )

    for item in entries:

        journal_date = _get(
            item,
            "journal_date"
        )

        group = grouped[
            _period_key(journal_date, group_by)
        ]

        group["label"] = _period_label(
            journal_date,
            group_by
        )

        group["total"] += 1

        group["moods"][
            _mood_key(_get(item, "mood"))
        ] += 1

        group["physical"] += bool(
            _get(item, "physical_condition")
        )

    for key in sorted(grouped):

        group = grouped[key]

        values = [
            group["label"],
            group["total"]
        ]

        values.extend(
            group["moods"].get(mood, 0)
            for mood in MOOD_LABELS
        )

        other = (
            group["moods"].get("Lainnya", 0)
            + group["moods"].get("Tidak dicatat", 0)
        )

        values.extend([
            other,
            group["physical"]
        ])

        dominant_mood, dominant_count = (
            group["moods"].most_common(1)[0]
        )

        values.extend([
            dominant_mood,
            (
                dominant_count / group["total"]
                if group["total"] else 0
            )
        ])

        recap.append(values)

    _header(
        recap,
        1,
        1,
        len(recap_headers)
    )

    if recap.max_row >= 2:

        _body(
            recap,
            2,
            recap.max_row,
            1,
            len(recap_headers)
        )

        table = Table(
            displayName="JournalRecap",
            ref=f"A1:O{recap.max_row}"
        )

        table.tableStyleInfo = TableStyleInfo(
            name="TableStyleMedium2",
            showFirstColumn=False,
            showLastColumn=False,
            showRowStripes=True,
            showColumnStripes=False
        )

        recap.add_table(table)

        for row in range(2, recap.max_row + 1):

            recap.cell(
                row,
                15
            ).number_format = "0.0%"

            recap.conditional_formatting.add(
                f"B{row}",
                DataBarRule(
                    start_type="num",
                    start_value=0,
                    end_type="max",
                    color=BLUE,
                    showValue=True
                )
            )

    else:

        recap["A2"] = (
            "Belum ada jurnal pada periode yang dipilih."
        )

        recap.merge_cells("A2:O2")

        recap["A2"].font = Font(
            name="Aptos",
            italic=True,
            color=MUTED
        )

    recap_widths = {
        "A": 19,
        "B": 14,
        "L": 25,
        "M": 22,
        "N": 25,
        "O": 21
    }

    for col in range(3, 12):

        recap_widths[
            get_column_letter(col)
        ] = 17

    for col, width in recap_widths.items():

        recap.column_dimensions[col].width = width


    # ========================================================
    # GRAFIK PERKEMBANGAN JURNAL
    # ========================================================

    if recap.max_row >= 2:

        trend_chart = LineChart()

        trend_chart.style = 13

        trend_chart.title = (
            "Perkembangan Jumlah Jurnal"
        )

        trend_chart.y_axis.title = "Jumlah jurnal"
        trend_chart.x_axis.title = "Periode"

        trend_chart.height = 8
        trend_chart.width = 15
        trend_chart.legend = None

        trend_chart.add_data(
            Reference(
                recap,
                min_col=2,
                min_row=1,
                max_row=recap.max_row
            ),
            titles_from_data=True
        )

        trend_chart.set_categories(
            Reference(
                recap,
                min_col=1,
                min_row=2,
                max_row=recap.max_row
            )
        )

        summary.add_chart(
            trend_chart,
            "I32"
        )


    # ========================================================
    # FINAL WORKBOOK FORMATTING
    # ========================================================

    for ws in workbook.worksheets:

        ws.sheet_view.showGridLines = False

        ws.sheet_properties.pageSetUpPr.fitToPage = True

        ws.page_margins.left = 0.3
        ws.page_margins.right = 0.3
        ws.page_margins.top = 0.5
        ws.page_margins.bottom = 0.5

    for col in range(1, 9):

        summary.column_dimensions[
            get_column_letter(col)
        ].width = 18

    summary.column_dimensions["A"].width = 27
    summary.column_dimensions["E"].width = 25
    summary.column_dimensions["I"].width = 3

    summary.freeze_panes = "A5"

    summary.page_setup.orientation = "landscape"
    summary.page_setup.fitToWidth = 1
    summary.page_setup.fitToHeight = 0

    summary.print_area = "A1:X52"


    # ========================================================
    # GENERATE XLSX
    # ========================================================

    output = BytesIO()

    workbook.save(output)

    output.seek(0)

    return output
