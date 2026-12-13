from __future__ import annotations

from pathlib import Path

from constants.date_utils import format_express_pv_date
from models.journal_voucher import JournalVoucher
from models.ka_sob_form_config import KaSobFormConfig
from models.ka_sob_row import KaSobRow
from services.express_journal_service import ExpressJournalService
from services.ka_sob_insert_lines_service import jv_ka_sob


class KaSobInsertService:
    @staticmethod
    def voucher(row: KaSobRow, form: KaSobFormConfig) -> JournalVoucher:
        date = format_express_pv_date(form.voucher_date)
        return jv_ka_sob(row.audit_amount, date, form.description)

    @staticmethod
    def insert(folder: Path, row: KaSobRow, form: KaSobFormConfig) -> str:
        voucher = KaSobInsertService.voucher(row, form)
        if not voucher.lines:
            return ""
        return ExpressJournalService.insert(folder, voucher)
