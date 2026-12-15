from __future__ import annotations

from pathlib import Path

from constants.date_utils import express_date_to_dbf, express_month_date_range, format_express_pv_date
from constants.routes import (
    ACCOUNT_KA_TAM_ACCRUED,
    ACCOUNT_VAT,
    JOURNAL_DOCSTAT,
    KA_TAM_ACCRUAL_DESC,
    VATREC_PURCHASE,
)
from models.express_company import ExpressCompany
from models.express_vat_record import ExpressVatRecord
from models.journal_voucher import JournalVoucher
from models.ka_tam_form_config import KaTamFormConfig
from models.ka_tam_matched_job import KaTamMatchedJob
from models.ka_tam_row import KaTamRow
from services.express_journal_service import ExpressJournalService
from services.express_vat_service import ExpressVatService
from services.ka_tam_insert_lines_service import jv_ka_tam_accrual, pv_ka_tam
from services.pp30_amount_service import has_amount


class KaTamInsertService:
    @staticmethod
    def december_accruals(
        jobs: list[KaTamMatchedJob], form: KaTamFormConfig
    ) -> list[tuple[ExpressCompany, JournalVoucher]]:
        if not form.period.is_valid or form.period.month != 12:
            return []
        full_year = 2500 + form.period.year
        date = f"31/12/{form.period.year:02d}"
        description = KA_TAM_ACCRUAL_DESC.format(year=full_year)
        totals: dict[Path, tuple[ExpressCompany, float]] = {}
        for job in jobs:
            amount = round(job.row.service_amount, 2)
            if not has_amount(amount):
                continue
            company, current = totals.get(job.company.folder, (job.company, 0.0))
            totals[job.company.folder] = (company, round(current + amount, 2))
        return [
            (company, jv_ka_tam_accrual(amount, date, description))
            for company, amount in totals.values()
        ]

    @staticmethod
    def voucher(row: KaTamRow, form: KaTamFormConfig):
        date = format_express_pv_date(form.pv_date)
        return pv_ka_tam(row, date, form.description)

    @staticmethod
    def posts_service_pv(form: KaTamFormConfig) -> bool:
        return form.period.is_valid and form.period.month != 12

    @staticmethod
    def payable_voucher(row: KaTamRow, form: KaTamFormConfig) -> JournalVoucher | None:
        if not form.period.is_valid or form.period.month != 12:
            return None
        date = format_express_pv_date(form.pv_date)
        return pv_ka_tam(
            row,
            date,
            form.payable_description,
            service_account=ACCOUNT_KA_TAM_ACCRUED,
            vat_account=ACCOUNT_VAT,
        )

    @staticmethod
    def invoice_number(row: KaTamRow) -> str:
        return (row.invoice_number or "").strip().replace("\r", "").replace("\n", "")

    @staticmethod
    def tax_payer_id(form: KaTamFormConfig) -> str:
        return (form.tax_payer_id or "").strip().replace("\r", "").replace("\n", "")

    @staticmethod
    def insert(folder: Path, row: KaTamRow, form: KaTamFormConfig) -> str:
        return KaTamInsertService.insert_voucher(folder, row, form, KaTamInsertService.voucher(row, form))

    @staticmethod
    def insert_voucher(folder: Path, row: KaTamRow, form: KaTamFormConfig, voucher: JournalVoucher) -> str:
        if not voucher.lines:
            return ""
        name = ExpressJournalService.insert(folder, voucher)
        voudat = express_date_to_dbf(form.pv_date)
        period_start, _end = express_month_date_range(form.pv_date)
        ExpressVatService.insert(
            folder,
            ExpressVatRecord(
                vatrec=VATREC_PURCHASE,
                vatprd=express_date_to_dbf(period_start),
                vatdat=voudat,
                docdat=voudat,
                docnum=name,
                refnum=KaTamInsertService.invoice_number(row),
                descrp=voucher.description,
                amt01=round(row.service_amount, 2),
                vat01=round(row.vat_amount, 2),
                taxid=KaTamInsertService.tax_payer_id(form),
                docstat=JOURNAL_DOCSTAT,
            ),
        )
        return name
