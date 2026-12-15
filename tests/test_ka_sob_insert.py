import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from openpyxl import Workbook

from constants.routes import (
    ACCOUNT_AUDIT,
    ACCOUNT_AUDIT_PAYABLE,
    ACCOUNT_CASH,
    ACCOUNT_MISC,
    ACCOUNT_TRAVEL,
    ACCOUNT_WT,
)
from models.express_company import ExpressCompany
from models.ka_sob_form_config import KaSobFormConfig
from models.ka_sob_row import KaSobRow
from services.ka_sob_excel_service import KaSobExcelService
from services.ka_sob_insert_service import KaSobInsertService
from services.ka_sob_match_run_service import KaSobMatchRunService

SAMPLE_BOOK = Path("/Users/pathanin/Downloads/ค่าสอบ.xlsx")


def _row(**kwargs) -> KaSobRow:
    data = dict(
        row_number=3,
        sequence=1,
        sheet_name="audit 2026",
        legal_name="ที.เจ แอนด์ เจ.ที",
        audit_amount=3000.0,
        travel_amount=4200.0,
        misc_amount=2800.0,
    )
    data.update(kwargs)
    return KaSobRow(**data)


def _form(jv_date: str = "31/12/69", pv_date: str = "15/01/70") -> KaSobFormConfig:
    return KaSobFormConfig(excel_path=Path("book.xlsx"), jv_date=jv_date, pv_date=pv_date)


class KaSobInsertTests(unittest.TestCase):
    def test_jv_uses_typed_date_and_audit_amount(self) -> None:
        voucher = KaSobInsertService.voucher(_row(), _form("31/12/69", "15/01/70"))
        self.assertEqual(voucher.jnltyp, "00")
        self.assertEqual(voucher.prefix, "JV")
        self.assertEqual(voucher.voudat_express, "31/12/69")
        self.assertEqual(voucher.description, "บันทึกค่าสอบบัญชีค้างจ่าย ปี 2569")
        self.assertEqual(
            [(line.account, line.amount, line.is_credit) for line in voucher.lines],
            [
                (ACCOUNT_AUDIT, 3000.0, False),
                (ACCOUNT_AUDIT_PAYABLE, 3000.0, True),
            ],
        )

    def test_pv_uses_pv_date_and_year_from_jv(self) -> None:
        voucher = KaSobInsertService.pv_voucher(_row(), _form("31/12/69", "15/01/70"))
        self.assertEqual(voucher.jnltyp, "01")
        self.assertEqual(voucher.prefix, "PV")
        self.assertEqual(voucher.voudat_express, "15/01/70")
        self.assertEqual(voucher.description, "ค่าใช้จ่ายเดินทางและยานพาหนะ ปี 2569")
        self.assertEqual(
            [(line.account, line.amount, line.is_credit) for line in voucher.lines],
            [
                (ACCOUNT_TRAVEL, 4200.0, False),
                (ACCOUNT_MISC, 2800.0, False),
                (ACCOUNT_CASH, 7000.0, True),
            ],
        )
        travel_only = KaSobInsertService.pv_voucher(_row(misc_amount=0), _form())
        self.assertEqual(
            [(line.account, line.amount, line.is_credit) for line in travel_only.lines],
            [
                (ACCOUNT_TRAVEL, 4200.0, False),
                (ACCOUNT_CASH, 4200.0, True),
            ],
        )

    def test_payment_pv_withholds_three_percent_of_audit(self) -> None:
        voucher = KaSobInsertService.pay_voucher(_row(), _form("31/12/69", "15/01/70"))
        self.assertEqual(voucher.jnltyp, "01")
        self.assertEqual(voucher.prefix, "PV")
        self.assertEqual(voucher.voudat_express, "15/01/70")
        self.assertEqual(voucher.description, "จ่ายค่าสอบบัญชีค้างจ่าย ปี 2570")
        self.assertEqual(
            [(line.account, line.amount, line.is_credit) for line in voucher.lines],
            [
                (ACCOUNT_AUDIT_PAYABLE, 3000.0, False),
                (ACCOUNT_WT, 90.0, True),
                (ACCOUNT_CASH, 2910.0, True),
            ],
        )
        odd = KaSobInsertService.pay_voucher(_row(audit_amount=100.33), _form())
        self.assertEqual(
            [(line.account, line.amount, line.is_credit) for line in odd.lines],
            [
                (ACCOUNT_AUDIT_PAYABLE, 100.33, False),
                (ACCOUNT_WT, 3.01, True),
                (ACCOUNT_CASH, 97.32, True),
            ],
        )

    def test_description_year_follows_the_jv_date(self) -> None:
        form = _form("31/12/68", "15/01/70")
        self.assertEqual(form.description, "บันทึกค่าสอบบัญชีค้างจ่าย ปี 2568")
        self.assertEqual(form.pv_description, "ค่าใช้จ่ายเดินทางและยานพาหนะ ปี 2568")
        self.assertEqual(form.match_year, 68)

    def test_date_must_be_complete(self) -> None:
        errors = KaSobFormConfig(excel_path=Path("/no.xlsx"), jv_date="31/12", pv_date="").validate()
        self.assertTrue(any("JV" in item for item in errors))
        self.assertTrue(any("PV" in item for item in errors))


class KaSobExcelTests(unittest.TestCase):
    def test_reads_legal_name_and_audit_column(self) -> None:
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "ค่าสอบ.xlsx"
            book = Workbook()
            sheet = book.active
            sheet.append((None,))
            sheet.append(("NO.", "acct", "นิติบุคคล", "นิติบุคคล", "เดือน", "audit", "NEW TAX ID", "ค่างบการเงิน", "ค่าสอบบัญชี", "ค่าเดินทาง ", "ค่าใช้จ่ายเบ็ดเตล็ด"))
            sheet.append((1, "new", "ที.เจ แอนด์ เจ.ที", "ที.เจ แอนด์ เจ.ที", "2569", "k gift", "0145560000743", 10000, 3000, 4200, 2800))
            sheet.append((2, "new", "ห้างอื่น", "ห้างอื่น", "2569", "", "", 0, 0, 0, 0))
            book.save(path)
            rows = KaSobExcelService.load_rows(path)
        self.assertEqual(
            [(row.legal_name, row.audit_amount, row.travel_amount, row.misc_amount) for row in rows],
            [("ที.เจ แอนด์ เจ.ที", 3000.0, 4200.0, 2800.0), ("ห้างอื่น", 0.0, 0.0, 0.0)],
        )

    @unittest.skipUnless(SAMPLE_BOOK.exists(), "sample ค่าสอบ workbook")
    def test_sample_workbook_row(self) -> None:
        rows = KaSobExcelService.load_rows(SAMPLE_BOOK)
        self.assertEqual(rows[0].legal_name, "ที.เจ แอนด์ เจ.ที")
        self.assertEqual(rows[0].audit_amount, 3000.0)
        self.assertEqual(rows[0].travel_amount, 4200.0)
        self.assertEqual(rows[0].misc_amount, 2800.0)


class KaSobRunTests(unittest.TestCase):
    def test_inserts_jv_without_vat_popup(self) -> None:
        company = ExpressCompany(folder=Path("/tmp/shop"), shop_name="ที.เจ แอนด์ เจ.ที")
        row = _row()
        with (
            mock.patch("services.ka_sob_match_run_service.KaSobExcelService.load_rows", return_value=[row]),
            mock.patch(
                "services.ka_sob_match_run_service.ExpressShopIndexService.load",
                return_value=[company],
            ),
            mock.patch(
                "services.ka_sob_match_run_service.ExpressJournalDateService.pending",
                return_value=([object()], []),
            ) as pending,
            mock.patch(
                "services.ka_sob_match_run_service.KaSobInsertService.insert",
                side_effect=["JV69120001", "PV70010001", "PV70010002"],
            ) as insert,
        ):
            KaSobMatchRunService.run(
                _form(),
                Path("/tmp/express"),
                on_status=lambda _message: None,
                on_progress=lambda _done, _total: None,
            )
        self.assertEqual(insert.call_count, 3)
        jv = pending.call_args_list[0].args[1][0]
        pv = pending.call_args_list[1].args[1][0]
        pay = pending.call_args_list[2].args[1][0]
        self.assertEqual(jv.voudat_express, "31/12/69")
        self.assertEqual(jv.description, "บันทึกค่าสอบบัญชีค้างจ่าย ปี 2569")
        self.assertEqual(jv.lines[0].account, ACCOUNT_AUDIT)
        self.assertEqual(pv.voudat_express, "15/01/70")
        self.assertEqual(pv.description, "ค่าใช้จ่ายเดินทางและยานพาหนะ ปี 2569")
        self.assertEqual(pv.lines[0].account, ACCOUNT_TRAVEL)
        self.assertEqual(pv.lines[1].account, ACCOUNT_MISC)
        self.assertEqual(pv.lines[2].account, ACCOUNT_CASH)
        self.assertEqual(pay.voudat_express, "15/01/70")
        self.assertEqual(pay.description, "จ่ายค่าสอบบัญชีค้างจ่าย ปี 2570")
        self.assertEqual(pay.lines[0].account, ACCOUNT_AUDIT_PAYABLE)
        self.assertEqual(pay.lines[0].amount, 3000.0)
        self.assertEqual(pay.lines[1].account, ACCOUNT_WT)
        self.assertEqual(pay.lines[1].amount, 90.0)
        self.assertEqual(pay.lines[2].account, ACCOUNT_CASH)
        self.assertEqual(pay.lines[2].amount, 2910.0)
