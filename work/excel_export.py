"""
Excel export for the Work tab — one continuous sheet, not one page per
section: a Section header row, then each of its Sub Splits as a sub-header,
then each billing block's own column headers and rows, then a totals row,
and on to the next Sub Split / Section. Matches the on-screen nesting order
(Section -> Sub Split -> Block -> rows) per the client's own description:
"header name and table results, then subsection header table results and
continue."
"""

from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter

SECTION_FONT = Font(bold=True, size=13)
SUBSPLIT_FONT = Font(bold=True, size=11)
BLOCK_FONT = Font(italic=True, size=10)
HEADER_FONT = Font(bold=True)
META_FONT = Font(size=9, italic=True)


def _write_block(ws, row, block):
    ws.cell(row=row, column=1, value=f'{block.get_block_type_display()} — {block.template_name}').font = BLOCK_FONT
    row += 1
    for col_idx, col_name in enumerate(block.columns, start=1):
        ws.cell(row=row, column=col_idx, value=col_name).font = HEADER_FONT
    row += 1
    for billing_row in block.rows.all():
        for col_idx, col_name in enumerate(block.columns, start=1):
            ws.cell(row=row, column=col_idx, value=billing_row.values.get(col_name, ''))
        row += 1
    ws.cell(row=row, column=1, value=f'{block.get_block_type_display()} total').font = HEADER_FONT
    ws.cell(row=row, column=2, value=float(block.total))
    return row + 2


def _write_subsplit(ws, row, sub):
    ws.cell(row=row, column=1, value=sub.name).font = SUBSPLIT_FONT
    ws.cell(row=row, column=2, value=f'{sub.percent}% — ₹{sub.amount} (spent ₹{sub.spent})').font = META_FONT
    row += 1
    for block in sub.billing_blocks.all():
        row = _write_block(ws, row, block)
    return row


def _write_section(ws, row, section):
    ws.cell(row=row, column=1, value=section.name).font = SECTION_FONT
    ws.cell(row=row, column=2, value=f'{section.percent}% — ₹{section.amount} (spent ₹{section.spent})').font = META_FONT
    row += 1
    for sub in section.subsplits.all():
        row = _write_subsplit(ws, row, sub)
    return row + 1


def _autofit(ws, min_width=10, max_width=40):
    widths = {}
    for row in ws.iter_rows():
        for cell in row:
            if cell.value is None:
                continue
            widths[cell.column] = max(widths.get(cell.column, 0), len(str(cell.value)))
    for col_idx, width in widths.items():
        ws.column_dimensions[get_column_letter(col_idx)].width = max(min_width, min(width + 2, max_width))


def build_section_workbook(section):
    wb = Workbook()
    ws = wb.active
    ws.title = section.name[:31] or 'Section'
    _write_section(ws, 1, section)
    _autofit(ws)
    return wb


def build_project_workbook(project):
    wb = Workbook()
    ws = wb.active
    ws.title = 'Export'
    ws.cell(row=1, column=1, value=project.name).font = Font(bold=True, size=15)
    ws.cell(row=2, column=1, value=f'Total budget: ₹{project.total_budget}').font = META_FONT
    row = 4
    multi_phase = project.phases.count() > 1
    for phase in project.phases.all():
        if multi_phase:
            ws.cell(row=row, column=1, value=phase.name).font = Font(bold=True, size=14)
            ws.cell(row=row, column=2, value=f'{phase.percent}% — ₹{phase.amount} (spent ₹{phase.spent})').font = META_FONT
            row += 1
        for section in phase.sections.all():
            row = _write_section(ws, row, section)
    _autofit(ws)
    return wb
