from __future__ import annotations

from pathlib import Path
from typing import Callable

from constants.routes import UI_TEXT
from models.ka_sob_form_config import KaSobFormConfig
from models.ka_sob_matched_job import KaSobMatchedJob
from services.express_journal_date_service import ExpressJournalDateService
from services.express_shop_index_service import ExpressShopIndexService
from services.ka_sob_excel_service import KaSobExcelService
from services.ka_sob_insert_service import KaSobInsertService
from services.name_match_service import tidy_name
from services.pp30_amount_service import has_amount
from services.pp30_match_service import Pp30MatchService


class KaSobMatchRunService:
    @staticmethod
    def run(
        form_config: KaSobFormConfig,
        express_data_dir: Path,
        *,
        on_status: Callable[[str], None],
        on_progress: Callable[[int, int], None],
        should_stop: Callable[[], bool] | None = None,
    ) -> list[KaSobMatchedJob]:
        rows = KaSobExcelService.load_rows(form_config.excel_path)
        on_status(UI_TEXT["ka_sob_excel_total"].format(count=len(rows)))
        if not rows:
            raise ValueError(UI_TEXT["ka_sob_excel_none"])
        companies = ExpressShopIndexService().load(express_data_dir)
        on_status(UI_TEXT["pp30_shops_total"].format(count=len(companies)))
        if not companies:
            raise ValueError(UI_TEXT["pp30_shops_none"])
        total = len(rows)
        jobs: list[KaSobMatchedJob] = []
        inserted = 0
        for index, row in enumerate(rows, start=1):
            if should_stop and should_stop():
                break
            on_progress(index - 1, total)
            company = Pp30MatchService.match_name(row.legal_name, companies, form_config.match_year)
            if company is None:
                on_status(UI_TEXT["ka_sob_unmatched"].format(name=row.legal_name))
                on_progress(index, total)
                continue
            on_status(
                UI_TEXT["ka_sob_match_log"].format(
                    excel_name=row.legal_name,
                    shop_name=tidy_name(company.shop_name),
                    folder=company.folder.name,
                )
            )
            jobs.append(KaSobMatchedJob(row=row, company=company))
            mode = form_config.mode
            has_jv = mode.include_jv and has_amount(row.audit_amount)
            has_pv = mode.include_misc and (has_amount(row.travel_amount) or has_amount(row.misc_amount))
            has_pay = mode.include_pay and has_amount(row.audit_amount)
            if not has_jv and not has_pv and not has_pay:
                skip_key = "ka_sob_skip_zero_misc_log" if mode.include_misc else "ka_sob_skip_zero_log"
                on_status(UI_TEXT[skip_key].format(name=row.legal_name))
                on_progress(index, total)
                continue
            try:
                if has_jv and _insert_voucher(company, row.legal_name, KaSobInsertService.voucher(row, form_config), on_status):
                    inserted += 1
                if has_pv and _insert_voucher(company, row.legal_name, KaSobInsertService.pv_voucher(row, form_config), on_status):
                    inserted += 1
                if has_pay and _insert_voucher(company, row.legal_name, KaSobInsertService.pay_voucher(row, form_config), on_status):
                    inserted += 1
            except Exception as exc:
                on_status(f"{row.legal_name}: {exc}")
            on_progress(index, total)
        on_status(UI_TEXT["ka_sob_insert_done"].format(inserted=inserted, total=total))
        return jobs


def _insert_voucher(company, name: str, voucher, on_status: Callable[[str], None]) -> bool:
    _ready, skipped = ExpressJournalDateService.pending(company.folder, [voucher])
    for existing_date, detail in skipped:
        on_status(
            UI_TEXT["pp30_skip_date_exists_log"].format(
                name=name,
                date=existing_date,
                detail=detail,
            )
        )
    if not _ready:
        return False
    saved = KaSobInsertService.insert(company.folder, voucher)
    if not saved:
        return False
    on_status(UI_TEXT["ka_sob_insert_log"].format(shop=tidy_name(company.shop_name), detail=saved))
    return True
