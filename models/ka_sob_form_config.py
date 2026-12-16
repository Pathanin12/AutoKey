from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from constants.date_utils import express_month_year_label, is_complete_express_date
from constants.routes import KA_SOB_DESCRIPTION, KA_SOB_PAY_DESCRIPTION, KA_SOB_PV_DESCRIPTION, UI_TEXT
from models.ka_sob_voucher_mode import KaSobVoucherMode


def _full_year(date: str) -> int:
    _month, year = express_month_year_label(date)
    return 2500 + int(year)


@dataclass
class KaSobFormConfig:
    excel_path: Path
    jv_date: str
    mode: KaSobVoucherMode = field(default_factory=KaSobVoucherMode.jv)

    @property
    def description(self) -> str:
        return KA_SOB_DESCRIPTION.format(year=_full_year(self.jv_date))

    @property
    def pv_description(self) -> str:
        return KA_SOB_PV_DESCRIPTION.format(year=_full_year(self.jv_date))

    @property
    def pay_description(self) -> str:
        return KA_SOB_PAY_DESCRIPTION.format(year=_full_year(self.jv_date))

    @property
    def match_year(self) -> int:
        return _full_year(self.jv_date) % 100

    def validate(self) -> list[str]:
        errors: list[str] = []
        path = self.excel_path.expanduser()
        if not str(path).strip() or not path.exists() or not path.is_file():
            errors.append(UI_TEXT["ka_sob_excel_invalid"])
        if not self.mode.is_valid:
            errors.append(UI_TEXT["ka_sob_mode_invalid"])
        if not is_complete_express_date(self.jv_date):
            errors.append(UI_TEXT["ka_sob_jv_date_invalid"])
        return errors
