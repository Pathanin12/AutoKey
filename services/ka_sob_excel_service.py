from __future__ import annotations

from pathlib import Path

from openpyxl import load_workbook

from models.ka_sob_row import KaSobRow
from models.ka_sob_sheet_map import KaSobSheetMap

_LEGAL = ("นิติบุคคล",)
_AUDIT = ("ค่าสอบบัญชี",)
_TRAVEL = ("ค่าเดินทาง",)
_MISC = ("ค่าใช้จ่ายเบ็ดเตล็ด",)


class KaSobExcelService:
    @staticmethod
    def load_rows(excel_path: Path) -> list[KaSobRow]:
        workbook = load_workbook(excel_path, read_only=True, data_only=True)
        try:
            sheet = workbook[workbook.sheetnames[0]]
            preview: list[tuple] = []
            rows: list[tuple] = []
            for index, raw in enumerate(sheet.iter_rows(values_only=True)):
                values = tuple(raw)
                rows.append(values)
                if index < 8:
                    preview.append(values)
            column_map = detect_column_map(preview)
            parsed: list[KaSobRow] = []
            for excel_row, raw_values in enumerate(rows[column_map.data_start_row :], start=column_map.data_start_row + 1):
                row = _parse_row(raw_values, column_map, excel_row, sheet.title)
                if row is not None:
                    parsed.append(row)
            return parsed
        finally:
            workbook.close()


def detect_column_map(preview_rows: list[tuple]) -> KaSobSheetMap:
    best: tuple[int, int, list[str]] | None = None
    for index, raw in enumerate(preview_rows[:8]):
        headers = [_cell_text(value) for value in raw]
        score = 0
        if _find_header(headers, _LEGAL) is not None:
            score += 2
        if _find_header(headers, _AUDIT) is not None:
            score += 2
        if best is None or score > best[0]:
            best = (score, index, headers)
    if best is None or best[0] < 4:
        raise ValueError("ไม่พบหัวคอลัมน์ นิติบุคคล / ค่าสอบบัญชี ในไฟล์ Excel")
    header_row = best[1]
    headers = best[2]
    legal_name = _find_header(headers, _LEGAL)
    audit_amount = _find_header(headers, _AUDIT)
    travel_amount = _find_header(headers, _TRAVEL)
    misc_amount = _find_header(headers, _MISC)
    missing = [
        label
        for label, found in (
            ("นิติบุคคล", legal_name),
            ("ค่าสอบบัญชี", audit_amount),
            ("ค่าเดินทาง", travel_amount),
            ("ค่าใช้จ่ายเบ็ดเตล็ด", misc_amount),
        )
        if found is None
    ]
    if missing:
        raise ValueError("ไม่พบคอลัมน์: " + ", ".join(missing))
    assert legal_name is not None and audit_amount is not None
    assert travel_amount is not None and misc_amount is not None
    data_start_row = header_row + 1
    while data_start_row < len(preview_rows) and not _is_sequence_cell(
        preview_rows[data_start_row][0] if preview_rows[data_start_row] else None
    ):
        data_start_row += 1
    return KaSobSheetMap(
        header_row=header_row,
        data_start_row=data_start_row,
        legal_name=legal_name,
        audit_amount=audit_amount,
        travel_amount=travel_amount,
        misc_amount=misc_amount,
    )


def _parse_row(
    raw_values: tuple,
    column_map: KaSobSheetMap,
    excel_row_number: int,
    sheet_name: str,
) -> KaSobRow | None:
    sequence = _parse_sequence(raw_values)
    if sequence is None:
        return None
    legal_name = _to_text(_cell_at(raw_values, column_map.legal_name))
    if not legal_name:
        return None
    return KaSobRow(
        row_number=excel_row_number,
        sequence=sequence,
        sheet_name=sheet_name,
        legal_name=legal_name,
        audit_amount=_to_float(_cell_at(raw_values, column_map.audit_amount)),
        travel_amount=_to_float(_cell_at(raw_values, column_map.travel_amount)),
        misc_amount=_to_float(_cell_at(raw_values, column_map.misc_amount)),
    )


def _cell_text(value) -> str:
    if value is None:
        return ""
    text = str(value).strip()
    if not text or text.lower() == "nan":
        return ""
    return " ".join(text.lower().split())


def _find_header(headers: list[str], names: tuple[str, ...]) -> int | None:
    for name in names:
        if name in headers:
            return headers.index(name)
    return None


def _is_sequence_cell(value) -> bool:
    return _parse_sequence((value,)) is not None


def _parse_sequence(raw_values: tuple) -> int | None:
    if not raw_values:
        return None
    first = raw_values[0]
    if first is None:
        return None
    try:
        return int(float(first))
    except (TypeError, ValueError):
        return None


def _cell_at(raw_values: tuple, index: int):
    if index < 0 or index >= len(raw_values):
        return None
    return raw_values[index]


def _to_float(value) -> float:
    if value is None:
        return 0.0
    if isinstance(value, str):
        value = value.strip().replace(",", "")
        if not value:
            return 0.0
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _to_text(value) -> str:
    if value is None:
        return ""
    text = str(value).strip()
    if text.lower() in {"xx", "nan", "no", "acct"}:
        return ""
    return text
