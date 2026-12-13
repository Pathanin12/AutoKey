from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from constants.date_utils import express_month_year_label, is_complete_express_date
from constants.routes import KA_SOB_DESCRIPTION, UI_TEXT


@dataclass
class KaSobFormConfig:
    excel_path: Path
    voucher_date: str

    @property
    def description(self) -> str:
        _month, year = express_month_year_label(self.voucher_date)
        return KA_SOB_DESCRIPTION.format(year=2500 + int(year))

    @property
    def match_year(self) -> int:
        _month, year = express_month_year_label(self.voucher_date)
        return int(year)

    def validate(self) -> list[str]:
        errors: list[str] = []
        path = self.excel_path.expanduser()
        if not str(path).strip() or not path.exists() or not path.is_file():
            errors.append(UI_TEXT["ka_sob_excel_invalid"])
        if not is_complete_express_date(self.voucher_date):
            errors.append(UI_TEXT["ka_sob_date_invalid"])
        return errors
