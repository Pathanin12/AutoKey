import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from openpyxl import Workbook

from constants.routes import ACCOUNT_AUDIT, ACCOUNT_AUDIT_PAYABLE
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
    )
    data.update(kwargs)
    return KaSobRow(**data)


def _form(date: str = "31/12/69") -> KaSobFormConfig:
    return KaSobFormConfig(excel_path=Path("book.xlsx"), voucher_date=date)


class KaSobInsertTests(unittest.TestCase):
    def test_jv_uses_typed_date_and_audit_amount(self) -> None:
        voucher = KaSobInsertService.voucher(_row(), _form("31/12/69"))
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

    def test_description_year_follows_the_typed_date(self) -> None:
        self.assertEqual(_form("15/01/70").description, "บันทึกค่าสอบบัญชีค้างจ่าย ปี 2570")
        self.assertEqual(_form("31/12/68").match_year, 68)

    def test_date_must_be_complete(self) -> None:
        errors = KaSobFormConfig(excel_path=Path("/no.xlsx"), voucher_date="31/12").validate()
        self.assertTrue(any("วันที่" in item for item in errors))


class KaSobExcelTests(unittest.TestCase):
    def test_reads_legal_name_and_audit_column(self) -> None:
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "ค่าสอบ.xlsx"
            book = Workbook()
            sheet = book.active
            sheet.append((None,))
            sheet.append(("NO.", "acct", "นิติบุคคล", "นิติบุคคล", "เดือน", "audit", "NEW TAX ID", "ค่างบการเงิน", "ค่าสอบบัญชี"))
            sheet.append((1, "new", "ที.เจ แอนด์ เจ.ที", "ที.เจ แอนด์ เจ.ที", "2569", "k gift", "0145560000743", 10000, 3000))
            sheet.append((2, "new", "ห้างอื่น", "ห้างอื่น", "2569", "", "", 0, 0))
            book.save(path)
            rows = KaSobExcelService.load_rows(path)
        self.assertEqual([(row.legal_name, row.audit_amount) for row in rows], [("ที.เจ แอนด์ เจ.ที", 3000.0), ("ห้างอื่น", 0.0)])

    @unittest.skipUnless(SAMPLE_BOOK.exists(), "sample ค่าสอบ workbook")
    def test_sample_workbook_row(self) -> None:
        rows = KaSobExcelService.load_rows(SAMPLE_BOOK)
        self.assertEqual(rows[0].legal_name, "ที.เจ แอนด์ เจ.ที")
        self.assertEqual(rows[0].audit_amount, 3000.0)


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
                return_value="JV69120001",
            ) as insert,
        ):
            KaSobMatchRunService.run(
                _form(),
                Path("/tmp/express"),
                on_status=lambda _message: None,
                on_progress=lambda _done, _total: None,
            )
        insert.assert_called_once()
        voucher = pending.call_args.args[1][0]
        self.assertEqual(voucher.voudat_express, "31/12/69")
        self.assertEqual(voucher.description, "บันทึกค่าสอบบัญชีค้างจ่าย ปี 2569")
        self.assertEqual(voucher.lines[0].account, ACCOUNT_AUDIT)
        self.assertEqual(voucher.lines[1].account, ACCOUNT_AUDIT_PAYABLE)
