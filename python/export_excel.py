"""Day 6 (part 1): export the programme indicators to an Excel workbook.

Reads the clean tables of the working database and writes reports/aquagen_indicators.xlsx:

    Summary           key indicators (calculated with formulas from the other sheets)
    By generation     weight, length and condition factor per generation, with a chart
    Top sire families the ten sires with the heaviest offspring in generation 1
    Data quality      rows received vs loaded, and problems found by each check
    Issues detail     every problem with its file and line, to send back to the source

Numbers that can be calculated from other cells are written as Excel formulas, so the workbook
recalculates by itself if someone edits a value.

Run python/promote.py first.

Usage:
    python python/export_excel.py
"""

from pathlib import Path

import duckdb
from openpyxl import Workbook
from openpyxl.chart import LineChart, Reference
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parents[1]
WAREHOUSE = ROOT / "data" / "warehouse.duckdb"
SQL_FILE = ROOT / "sql" / "09_analysis_dataset.sql"
OUTPUT = ROOT / "reports" / "aquagen_indicators.xlsx"

FAMILY_GENERATION = 1   # generation whose sire families are compared
FAMILY_MIN_OFFSPRING = 10
TOP_FAMILIES = 10

# ---- Styles ------------------------------------------------------------------------------
FONT = "Arial"
TITLE = Font(name=FONT, size=14, bold=True)
NOTE = Font(name=FONT, size=9, italic=True, color="666666")
BODY = Font(name=FONT, size=10)
BOLD = Font(name=FONT, size=10, bold=True)
HEADER_FONT = Font(name=FONT, size=10, bold=True, color="FFFFFF")
HEADER_FILL = PatternFill("solid", start_color="1F4E79")
TOTAL_FILL = PatternFill("solid", start_color="DDEBF7")
THIN = Side(style="thin", color="BFBFBF")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)

COUNT = "#,##0"
ONE_DECIMAL = "#,##0.0"
TWO_DECIMALS = "0.00"
PERCENT = "0.0%"
SIGNED = "+0.0;-0.0;0.0"


def title(ws, text, note=None):
    ws["A1"] = text
    ws["A1"].font = TITLE
    if note:
        ws["A2"] = note
        ws["A2"].font = NOTE


def header(ws, row, labels):
    for col, label in enumerate(labels, start=1):
        cell = ws.cell(row=row, column=col, value=label)
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.border = BORDER
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[row].height = 32


def put(ws, row, col, value, fmt=None, bold=False, fill=None, align=None):
    cell = ws.cell(row=row, column=col, value=value)
    cell.font = BOLD if bold else BODY
    cell.border = BORDER
    if fmt:
        cell.number_format = fmt
    if fill:
        cell.fill = fill
    if align:
        cell.alignment = Alignment(horizontal=align)
    return cell


def widths(ws, sizes):
    for col, size in enumerate(sizes, start=1):
        ws.column_dimensions[get_column_letter(col)].width = size


# ---- Data --------------------------------------------------------------------------------
def load_data(con):
    con.execute(SQL_FILE.read_text())
    by_generation = con.execute(
        """
        SELECT generation, COUNT(*) AS animals, COUNT(body_weight_g) AS weighed,
               AVG(body_weight_g) AS mean_weight, STDDEV(body_weight_g) AS sd_weight,
               AVG(body_length_cm) AS mean_length, AVG(fulton_k) AS mean_k
        FROM v_analysis_animals GROUP BY generation ORDER BY generation
        """
    ).fetchall()
    families = con.execute(
        f"""
        SELECT sire_id, COUNT(body_weight_g) AS offspring, AVG(body_weight_g) AS mean_weight
        FROM v_analysis_animals
        WHERE generation = {FAMILY_GENERATION} AND sire_id IS NOT NULL AND body_weight_g IS NOT NULL
        GROUP BY sire_id HAVING COUNT(body_weight_g) >= {FAMILY_MIN_OFFSPRING}
        ORDER BY mean_weight DESC LIMIT {TOP_FAMILIES}
        """
    ).fetchall()
    row_counts = con.execute("SELECT table_name, received, loaded FROM v_row_counts").fetchall()
    issues_by_check = con.execute(
        "SELECT check_name, source_file, action, n_issues FROM v_dq_summary ORDER BY n_issues DESC, check_name"
    ).fetchall()
    issues_detail = con.execute(
        """
        SELECT issue_id, check_name, source_file, source_line, record_key, column_name, detail, action
        FROM dq_issues ORDER BY source_file, source_line, check_name
        """
    ).fetchall()
    genotyped = con.execute("SELECT SUM(genotyped) FROM v_analysis_animals").fetchone()[0]
    return by_generation, families, row_counts, issues_by_check, issues_detail, genotyped


# ---- Sheets ------------------------------------------------------------------------------
def sheet_by_generation(wb, rows):
    ws = wb.create_sheet("By generation")
    title(ws, "Indicators by generation", "Weight and length are measured at about 18 months of age.")
    header(ws, 4, ["Generation", "Animals", "Weighed", "Weighed (%)", "Mean weight (g)",
                   "SD weight (g)", "Mean length (cm)", "Condition factor K",
                   "Gain vs previous generation (g)"])
    first = 5
    for i, (gen, animals, weighed, mean_w, sd_w, mean_l, mean_k) in enumerate(rows):
        r = first + i
        put(ws, r, 1, gen, "0", align="center")
        put(ws, r, 2, animals, COUNT)
        put(ws, r, 3, weighed, COUNT)
        put(ws, r, 4, f"=C{r}/B{r}", PERCENT)
        put(ws, r, 5, mean_w, ONE_DECIMAL)
        put(ws, r, 6, sd_w, ONE_DECIMAL)
        put(ws, r, 7, mean_l, ONE_DECIMAL)
        put(ws, r, 8, mean_k, TWO_DECIMALS)
        put(ws, r, 9, f"=E{r}-E{r - 1}" if i > 0 else None, SIGNED)
    last = first + len(rows) - 1
    ws["A" + str(last + 2)] = (
        "Condition factor K = 100 x weight (g) / length (cm)^3. Gain = difference in mean weight "
        "between a generation and the one before it."
    )
    ws["A" + str(last + 2)].font = NOTE
    widths(ws, [12, 10, 10, 12, 14, 13, 15, 14, 18])
    ws.freeze_panes = "A5"

    chart = LineChart()
    chart.title = "Mean body weight by generation"
    chart.y_axis.title = "Body weight (g)"
    chart.x_axis.title = "Generation"
    chart.add_data(Reference(ws, min_col=5, min_row=4, max_row=last), titles_from_data=True)
    chart.set_categories(Reference(ws, min_col=1, min_row=first, max_row=last))
    chart.legend = None
    series = chart.series[0]
    series.graphicalProperties.line.solidFill = "257DE0"
    series.graphicalProperties.line.width = 22000
    series.smooth = False
    series.marker.symbol = "circle"
    series.marker.size = 8
    series.marker.graphicalProperties.solidFill = "257DE0"
    series.marker.graphicalProperties.line.solidFill = "257DE0"
    chart.roundedCorners = False
    chart.title.overlay = False
    chart.x_axis.title.overlay = False
    chart.y_axis.title.overlay = False
    chart.x_axis.delete = False
    chart.y_axis.delete = False
    chart.height, chart.width = 8, 14
    ws.add_chart(chart, "K4")
    return first, last


def sheet_families(wb, rows, by_gen_first, by_gen_last):
    ws = wb.create_sheet("Top sire families")
    title(ws, f"Top {TOP_FAMILIES} sire families, generation {FAMILY_GENERATION}",
          f"Sires with at least {FAMILY_MIN_OFFSPRING} weighed offspring, ranked by mean offspring weight.")
    ws["A3"] = "Generation compared:"
    ws["A3"].font = BOLD
    put(ws, 3, 2, FAMILY_GENERATION, "0", align="center")
    ws["C3"] = "(the list below was built for this generation)"
    ws["C3"].font = NOTE
    header(ws, 5, ["Sire id", "Weighed offspring", "Mean offspring weight (g)",
                   "Generation mean (g)", "Difference (g)", "Difference (%)"])
    gen_range = f"'By generation'!$A${by_gen_first}:$A${by_gen_last}"
    mean_range = f"'By generation'!$E${by_gen_first}:$E${by_gen_last}"
    for i, (sire, offspring, mean_w) in enumerate(rows):
        r = 6 + i
        put(ws, r, 1, sire, "0", align="center")
        put(ws, r, 2, offspring, COUNT)
        put(ws, r, 3, mean_w, ONE_DECIMAL)
        put(ws, r, 4, f"=INDEX({mean_range},MATCH($B$3,{gen_range},0))", ONE_DECIMAL)
        put(ws, r, 5, f"=C{r}-D{r}", SIGNED)
        put(ws, r, 6, f"=E{r}/D{r}", PERCENT)
    note_row = 6 + len(rows) + 1
    ws[f"A{note_row}"] = ("Family means mix genetics with chance and batch effects. This is a first look, "
                          "not a genetic evaluation.")
    ws[f"A{note_row}"].font = NOTE
    widths(ws, [10, 18, 24, 18, 15, 15])
    ws.freeze_panes = "A6"


def sheet_quality(wb, row_counts, issues_by_check):
    ws = wb.create_sheet("Data quality")
    title(ws, "Data quality", "What arrived, what was loaded, and what the checks found.")
    header(ws, 4, ["Table", "Rows received", "Rows loaded", "Not loaded", "Loaded (%)"])
    first = 5
    for i, (name, received, loaded) in enumerate(row_counts):
        r = first + i
        put(ws, r, 1, name)
        put(ws, r, 2, received, COUNT)
        put(ws, r, 3, loaded, COUNT)
        put(ws, r, 4, f"=B{r}-C{r}", COUNT)
        put(ws, r, 5, f"=C{r}/B{r}", PERCENT)
    last = first + len(row_counts) - 1
    total = last + 1
    put(ws, total, 1, "Total", bold=True, fill=TOTAL_FILL)
    for col, letter in [(2, "B"), (3, "C"), (4, "D")]:
        put(ws, total, col, f"=SUM({letter}{first}:{letter}{last})", COUNT, bold=True, fill=TOTAL_FILL)
    put(ws, total, 5, f"=C{total}/B{total}", PERCENT, bold=True, fill=TOTAL_FILL)

    start = total + 3
    ws[f"A{start - 1}"] = "Problems found by each check"
    ws[f"A{start - 1}"].font = BOLD
    header(ws, start, ["Check", "Source file", "Action", "Problems"])
    for i, (check, file_name, action, n) in enumerate(issues_by_check):
        r = start + 1 + i
        put(ws, r, 1, check)
        put(ws, r, 2, file_name)
        put(ws, r, 3, action)
        put(ws, r, 4, n, COUNT)
    last_issue = start + len(issues_by_check)
    put(ws, last_issue + 1, 1, "Total", bold=True, fill=TOTAL_FILL)
    put(ws, last_issue + 1, 2, None, fill=TOTAL_FILL)
    put(ws, last_issue + 1, 3, None, fill=TOTAL_FILL)
    put(ws, last_issue + 1, 4, f"=SUM(D{start + 1}:D{last_issue})", COUNT, bold=True, fill=TOTAL_FILL)
    note = last_issue + 3
    ws[f"A{note}"] = ("Actions: fix = corrected automatically; set_null = wrong value left empty; "
                      "quarantine = row not loaded; drop_duplicate = repeated row removed.")
    ws[f"A{note}"].font = NOTE
    widths(ws, [28, 24, 16, 14, 12])
    return total


def sheet_issues(wb, rows):
    ws = wb.create_sheet("Issues detail")
    labels = ["Issue", "Check", "Source file", "Line", "Record", "Column", "Detail", "Action"]
    header(ws, 1, labels)
    for i, row in enumerate(rows):
        for col, value in enumerate(row, start=1):
            cell = ws.cell(row=2 + i, column=col, value=value)
            cell.font = BODY
    widths(ws, [8, 26, 24, 8, 16, 14, 60, 15])
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(labels))}{len(rows) + 1}"


def sheet_summary(wb, genotyped, by_gen_first, by_gen_last, quality_total_row):
    ws = wb.active
    ws.title = "Summary"
    title(ws, "Breeding programme: key indicators",
          "Gilthead sea bream, simulated data. Values are formulas on the other sheets, except where noted.")
    header(ws, 4, ["Indicator", "Value", "Note"])
    g = "'By generation'!"
    rng = lambda col: f"{g}{col}{by_gen_first}:{col}{by_gen_last}"
    items = [
        ("Animals in the database", f"=SUM({rng('B')})", COUNT, ""),
        ("Generations", f"=COUNT({rng('A')})", "0", ""),
        ("Animals with a weight record", f"=SUM({rng('C')})", COUNT, ""),
        ("Weighed animals (%)", "=B7/B5", PERCENT, "Weighed / animals"),
        ("Animals with a DNA sample", genotyped, COUNT, "From the database"),
        ("Genotyped animals (%)", "=B9/B5", PERCENT, "Genotyped / animals"),
        ("Mean weight, last generation (g)", f"={g}E{by_gen_last}", ONE_DECIMAL, ""),
        ("Weight gain per generation (g)",
         f"=({g}E{by_gen_last}-{g}E{by_gen_first})/(B6-1)", ONE_DECIMAL,
         "(Last mean - first mean) / (generations - 1)"),
        ("Rows loaded (%)", f"='Data quality'!E{quality_total_row}", PERCENT,
         "Rows loaded / rows received, all tables"),
    ]
    for i, (label, value, fmt, note) in enumerate(items):
        r = 5 + i
        put(ws, r, 1, label)
        put(ws, r, 2, value, fmt)
        c = put(ws, r, 3, note)
        c.font = NOTE
    widths(ws, [38, 16, 48])


def main():
    if not WAREHOUSE.exists():
        raise SystemExit("Run first: python python/load_staging.py")
    con = duckdb.connect(str(WAREHOUSE))
    tables = {r[0] for r in con.execute("SHOW TABLES").fetchall()}
    if "dq_issues" not in tables or con.execute("SELECT COUNT(*) FROM animals").fetchone()[0] == 0:
        raise SystemExit("Run first: python python/validate.py and python python/promote.py")

    by_generation, families, row_counts, issues_by_check, issues_detail, genotyped = load_data(con)
    con.close()

    wb = Workbook()
    first, last = sheet_by_generation(wb, by_generation)
    sheet_families(wb, families, first, last)
    total_row = sheet_quality(wb, row_counts, issues_by_check)
    sheet_issues(wb, issues_detail)
    sheet_summary(wb, genotyped, first, last, total_row)  # uses the default first sheet
    for ws in wb.worksheets:  # print each sheet on one page wide, landscape
        ws.page_setup.orientation = "landscape"
        ws.page_setup.fitToWidth = 1
        ws.page_setup.fitToHeight = 0
        ws.sheet_properties.pageSetUpPr.fitToPage = True
    wb.calculation.fullCalcOnLoad = True   # Excel and LibreOffice calculate the formulas on opening

    OUTPUT.parent.mkdir(exist_ok=True)
    wb.save(OUTPUT)
    print(f"Workbook written to {OUTPUT.relative_to(ROOT)}")
    print("Sheets: " + ", ".join(wb.sheetnames))


if __name__ == "__main__":
    main()
