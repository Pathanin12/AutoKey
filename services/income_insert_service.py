from __future__ import annotations

from pathlib import Path

from constants.date_utils import (
    express_date_to_dbf,
    express_month_date_range,
    express_month_year_label,
    format_express_pv_date,
    is_complete_express_date,
)
from constants.routes import (
    ACCOUNT_INCOME,
    INCOME_ACCRUAL_DESC,
    INCOME_INTEREST_ACCRUAL_DESC,
    INCOME_PV_RECEIPT,
    INCOME_PV_TAX,
    INCOME_RV_ADVANCE,
    INCOME_RV_DESC,
    INCOME_RV_GOODS,
    INCOME_RV_RENT,
    INCOME_RV_TAX,
    INCOME_RV_TOPIC_ADVANCE,
    INCOME_RV_TOPIC_GOODS,
    INCOME_RV_TOPIC_RENT,
    INCOME_RV_TOPIC_TAX,
    JOURNAL_DOCSTAT,
    VATREC_SALE,
)
from models.express_company import ExpressCompany
from models.express_vat_record import ExpressVatRecord
from models.income_form_config import IncomeFormConfig
from models.income_form_values import IncomeFormValues
from models.income_matched_job import IncomeMatchedJob
from models.journal_voucher import JournalVoucher
from services.pp30_amount_service import has_amount
from services.express_journal_service import ExpressJournalService
from services.express_vat_service import ExpressVatService
from services.income_insert_lines_service import (
    jv_income_accrual,
    jv_interest_accrual,
    rv_income,
    rv_with_accrued_credit,
)
from services.income_pv_insert_service import IncomePvInsertService


_TOPICS = {
    INCOME_RV_GOODS: INCOME_RV_TOPIC_GOODS,
    INCOME_RV_ADVANCE: INCOME_RV_TOPIC_ADVANCE,
    INCOME_RV_RENT: INCOME_RV_TOPIC_RENT,
}


class IncomeInsertService:
    @staticmethod
    def description(values: IncomeFormValues, form: IncomeFormConfig) -> str:
        if values.kind in (INCOME_PV_TAX, INCOME_PV_RECEIPT):
            return IncomePvInsertService.description(values, form)
        month, year = _rv_month_year(values, form)
        topic = _TOPICS.get(values.kind, INCOME_RV_TOPIC_TAX)
        return INCOME_RV_DESC.format(
            topic=topic,
            month=month,
            year=year,
            branch=values.branch_last5,
        )

    @staticmethod
    def voucher(values: IncomeFormValues, form: IncomeFormConfig):
        if values.kind in (INCOME_PV_TAX, INCOME_PV_RECEIPT):
            return IncomePvInsertService.voucher(values, form)
        date = format_express_pv_date(values.invoice_date) or form.start_date
        return rv_income(values, date, IncomeInsertService.description(values, form))

    @staticmethod
    def gross_income(values: IncomeFormValues) -> float:
        if values.kind != INCOME_RV_TAX:
            return 0.0
        return round(values.total_amount + values.wht_amount - values.vat_amount, 2)

    @staticmethod
    def december_accruals(
        jobs: list[IncomeMatchedJob], form: IncomeFormConfig
    ) -> list[tuple[ExpressCompany, JournalVoucher]]:
        if not is_complete_express_date(form.start_date):
            return []
        month, year = express_month_year_label(form.start_date)
        full_year = _accrual_year(month, year)
        if full_year is None:
            return []
        date = f"31/12/{full_year % 100:02d}"
        description = INCOME_ACCRUAL_DESC.format(year=full_year)
        totals: dict[Path, tuple[ExpressCompany, float]] = {}
        for job in jobs:
            amount = IncomeInsertService.gross_income(job.form_values)
            if not has_amount(amount):
                continue
            company, current = totals.get(job.company.folder, (job.company, 0.0))
            totals[job.company.folder] = (company, round(current + amount, 2))
        return [
            (company, jv_income_accrual(amount, date, description))
            for company, amount in totals.values()
        ]

    @staticmethod
    def goods_total(values: IncomeFormValues) -> float:
        if values.kind != INCOME_RV_GOODS:
            return 0.0
        return round(values.total_amount + values.wht_amount - values.vat_amount, 2)

    @staticmethod
    def february_interest_accruals(
        jobs: list[IncomeMatchedJob], form: IncomeFormConfig
    ) -> list[tuple[ExpressCompany, JournalVoucher]]:
        if not is_complete_express_date(form.start_date):
            return []
        month, year = express_month_year_label(form.start_date)
        if month != 2:
            return []
        full_year = 2500 + int(year) - 1
        date = f"31/12/{full_year % 100:02d}"
        description = INCOME_INTEREST_ACCRUAL_DESC.format(year=full_year)
        totals: dict[Path, tuple[ExpressCompany, float]] = {}
        for job in jobs:
            amount = IncomeInsertService.goods_total(job.form_values)
            if not has_amount(amount):
                continue
            company, current = totals.get(job.company.folder, (job.company, 0.0))
            totals[job.company.folder] = (company, round(current + amount, 2))
        return [
            (company, jv_interest_accrual(amount, date, description))
            for company, amount in totals.values()
        ]

    @staticmethod
    def insert(folder: Path, values: IncomeFormValues, form: IncomeFormConfig) -> str:
        if values.kind in (INCOME_PV_TAX, INCOME_PV_RECEIPT):
            return IncomePvInsertService.insert(folder, values, form)
        voucher = IncomeInsertService.voucher(values, form)
        if not voucher.lines:
            return ""
        if _december_tax(values, form):
            accrued = rv_with_accrued_credit(voucher)
            if accrued is None:
                return ""
            name = ExpressJournalService.insert(folder, accrued)
            _insert_sale_vat(folder, values, voucher, name)
            return name
        name = ExpressJournalService.insert(folder, voucher)
        if values.kind in (INCOME_RV_GOODS, INCOME_RV_ADVANCE, INCOME_RV_RENT):
            return name
        _insert_sale_vat(folder, values, voucher, name)
        return name


def _insert_sale_vat(folder: Path, values: IncomeFormValues, voucher: JournalVoucher, docnum: str) -> None:
    date = voucher.voudat_express
    voudat = express_date_to_dbf(date)
    period_start, _end = express_month_date_range(date)
    rest = next((line.amount for line in voucher.lines if line.account == ACCOUNT_INCOME), 0.0)
    ExpressVatService.insert(
        folder,
        ExpressVatRecord(
            vatrec=VATREC_SALE,
            vatprd=express_date_to_dbf(period_start),
            vatdat=voudat,
            docdat=voudat,
            refnum=values.invoice_number,
            descrp=voucher.description,
            amt01=round(rest or (values.total_amount + values.wht_amount - values.vat_amount), 2),
            vat01=round(values.vat_amount, 2),
            taxid=values.tax_id,
            docstat=JOURNAL_DOCSTAT,
            docnum=docnum,
        ),
    )


def _accrual_year(month: int, year: str) -> int | None:
    if month != 1:
        return None
    return 2500 + int(year) - 1


def _screen_month(form: IncomeFormConfig) -> int | None:
    if not is_complete_express_date(form.start_date):
        return None
    return express_month_year_label(form.start_date)[0]


def _rv_month_year(values: IncomeFormValues, form: IncomeFormConfig) -> tuple[int, str]:
    if values.kind == INCOME_RV_TAX and _screen_month(form) == 1:
        _month, year = express_month_year_label(form.start_date)
        previous = 2500 + int(year) - 1
        return 12, f"{previous % 100:02d}"
    return values.description_month_year(form.start_date)


def _december_tax(values: IncomeFormValues, form: IncomeFormConfig) -> bool:
    return values.kind == INCOME_RV_TAX and _screen_month(form) == 1
