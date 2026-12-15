import shutil
import unittest
from pathlib import Path
from unittest import mock
from struct import unpack
from tempfile import TemporaryDirectory

from constants.date_utils import is_complete_express_date
from constants.routes import (
    ACCOUNT_CASH,
    ACCOUNT_KA_TAM_ACCRUED,
    ACCOUNT_KA_TAM_VAT,
    ACCOUNT_SERVICE,
    ACCOUNT_VAT,
    ACCOUNT_WT,
    UI_TEXT,
)
from models.express_company import ExpressCompany
from models.ka_tam_matched_job import KaTamMatchedJob
from models.month_year_period import MonthYearPeriod
from models.ka_tam_form_config import KaTamFormConfig
from models.ka_tam_row import KaTamRow
from services.dbf_table_service import DbfTableService
from services.ka_tam_excel_service import KaTamExcelService
from services.ka_tam_insert_lines_service import pv_ka_tam
from services.ka_tam_insert_service import KaTamInsertService
from services.ka_tam_match_run_service import KaTamMatchRunService

SAMPLE_SHOP = Path("/Users/pathanin/Downloads/kachapor 3")


def _row(**kwargs) -> KaTamRow:
    data = dict(
        row_number=2,
        sequence=1,
        sheet_name="sheet",
        legal_name="ห้างทดสอบ",
        service_amount=1200.0,
        vat_amount=84.0,
        wt_amount=36.0,
        invoice_number="NRG2026080001",
        tax_id="0115569014941",
    )
    data.update(kwargs)
    return KaTamRow(**data)


class KaTamInsertLinesTests(unittest.TestCase):
    def test_pv_lines_match_keyed_sample(self) -> None:
        voucher = pv_ka_tam(_row(), "25/07/69", "ค่าทำบัญชี 7/69")
        self.assertEqual(
            [(line.account, line.amount, line.is_credit) for line in voucher.lines],
            [
                (ACCOUNT_SERVICE, 1200.0, False),
                (ACCOUNT_VAT, 84.0, False),
                (ACCOUNT_WT, 36.0, True),
                (ACCOUNT_CASH, 1248.0, True),
            ],
        )

    def test_skip_zero_vat_and_wt(self) -> None:
        voucher = pv_ka_tam(_row(vat_amount=0, wt_amount=0), "25/07/69", "jv")
        self.assertEqual(
            [(line.account, line.amount, line.is_credit) for line in voucher.lines],
            [
                (ACCOUNT_SERVICE, 1200.0, False),
                (ACCOUNT_CASH, 1200.0, True),
            ],
        )

    def test_no_service_is_empty(self) -> None:
        voucher = pv_ka_tam(_row(service_amount=0, vat_amount=0, wt_amount=0), "25/07/69", "jv")
        self.assertEqual(voucher.lines, [])

    def test_invoice_follows_row_sequence(self) -> None:
        form = KaTamFormConfig(
            excel_path=Path("."),
            pv_date="25/07/69",
            period=MonthYearPeriod(month=7, year=69),
            tax_payer_id="0115569014941",
        )
        self.assertEqual(KaTamInsertService.invoice_number(_row()), "NRG2026080001")
        self.assertEqual(KaTamInsertService.invoice_number(_row(invoice_number="NRG2026080002")), "NRG2026080002")
        self.assertEqual(KaTamInsertService.tax_payer_id(form), "0115569014941")
        form.tax_payer_id = ""
        self.assertEqual(KaTamInsertService.tax_payer_id(form), "")
        self.assertNotEqual(KaTamInsertService.tax_payer_id(form), _row().tax_id)

    def test_form_date_must_be_complete(self) -> None:
        self.assertFalse(is_complete_express_date(""))
        errors = KaTamFormConfig(
            excel_path=Path("/no.xlsx"), pv_date="25/07", period=MonthYearPeriod(month=7, year=69)
        ).validate()
        self.assertTrue(any("วันที่" in item for item in errors))

    def test_description_from_month_and_year(self) -> None:
        def description(text: str) -> str:
            return KaTamFormConfig(excel_path=Path("."), pv_date="25/08/69", period=MonthYearPeriod.parse(text)).description

        self.assertEqual(description("08/69"), "บจก.เอ็นอาร์จี แอคเคาท์ ค่าทำบัญชี ด.8/69")
        self.assertEqual(description("07/69"), "บจก.เอ็นอาร์จี แอคเคาท์ ค่าทำบัญชี ด.7/69")
        self.assertEqual(description("12/69"), "บจก.เอ็นอาร์จี แอคเคาท์ ค่าทำบัญชี ด.12/69")
        self.assertEqual(MonthYearPeriod.parse("8/69").label, "08/69")
        self.assertEqual(MonthYearPeriod.parse("0869").label, "08/69")

    def test_period_must_be_selected(self) -> None:
        errors = KaTamFormConfig(
            excel_path=Path("/no.xlsx"), pv_date="25/07/69", period=MonthYearPeriod.parse("")
        ).validate()
        self.assertIn(UI_TEXT["ka_tam_period_invalid"], errors)
        self.assertFalse(MonthYearPeriod.parse("13/69").is_valid)

    def test_december_accrues_service_as_payable(self) -> None:
        company = ExpressCompany(folder=Path("/tmp/shop"), shop_name="ห้างทดสอบ")
        other = ExpressCompany(folder=Path("/tmp/other"), shop_name="ห้างอื่น")

        def job(owner: ExpressCompany, amount: float) -> KaTamMatchedJob:
            return KaTamMatchedJob(row=_row(legal_name=owner.shop_name, service_amount=amount), company=owner)

        jobs = [
            job(company, 1200.0),
            job(company, 300.5),
            job(company, 0.0),
            job(other, 80.0),
        ]
        form = KaTamFormConfig(
            excel_path=Path("."),
            pv_date="15/01/70",
            period=MonthYearPeriod(month=12, year=69),
        )
        december = KaTamInsertService.december_accruals(jobs, form)
        self.assertEqual([item[0].folder.name for item in december], ["shop", "other"])
        voucher = december[0][1]
        self.assertEqual(voucher.jnltyp, "00")
        self.assertEqual(voucher.prefix, "JV")
        self.assertEqual(voucher.voudat_express, "31/12/69")
        self.assertEqual(voucher.description, "บันทึกค่าทำบัญชีค้างจ่าย ปี 2569")
        self.assertEqual(
            [(line.account, line.amount, line.is_credit) for line in voucher.lines],
            [
                (ACCOUNT_SERVICE, 1500.5, False),
                (ACCOUNT_KA_TAM_ACCRUED, 1500.5, True),
            ],
        )
        self.assertEqual(december[1][1].lines[0].amount, 80.0)
        november = KaTamFormConfig(
            excel_path=Path("."),
            pv_date="15/01/70",
            period=MonthYearPeriod(month=11, year=69),
        )
        self.assertEqual(KaTamInsertService.december_accruals(jobs, november), [])

    def test_december_adds_payable_pv_without_replacing_the_original(self) -> None:
        form = KaTamFormConfig(
            excel_path=Path("."),
            pv_date="15/01/70",
            period=MonthYearPeriod(month=12, year=69),
        )
        original = KaTamInsertService.voucher(_row(), form)
        payable = KaTamInsertService.payable_voucher(_row(), form)
        self.assertEqual(
            [(line.account, line.is_credit) for line in original.lines],
            [
                (ACCOUNT_SERVICE, False),
                (ACCOUNT_VAT, False),
                (ACCOUNT_WT, True),
                (ACCOUNT_CASH, True),
            ],
        )
        self.assertEqual(original.description, "บจก.เอ็นอาร์จี แอคเคาท์ ค่าทำบัญชี ด.12/69")
        assert payable is not None
        self.assertEqual(payable.voudat_express, "15/01/70")
        self.assertEqual(payable.description, "บจก.เอ็นอาร์จี แอคเคาท์ ค่าทำบัญชีค้างจ่าย ด.12/69")
        self.assertEqual(payable.prefix, "PV")
        self.assertEqual(
            [(line.account, line.amount, line.is_credit) for line in payable.lines],
            [
                (ACCOUNT_KA_TAM_ACCRUED, 1200.0, False),
                (ACCOUNT_KA_TAM_VAT, 84.0, False),
                (ACCOUNT_WT, 36.0, True),
                (ACCOUNT_CASH, 1248.0, True),
            ],
        )
        november = KaTamFormConfig(
            excel_path=Path("."),
            pv_date="15/01/70",
            period=MonthYearPeriod(month=11, year=69),
        )
        self.assertIsNone(KaTamInsertService.payable_voucher(_row(), november))

    def test_period_mask_while_typing(self) -> None:
        mask = MonthYearPeriod.mask
        self.assertEqual(mask("0"), "0")
        self.assertEqual(mask("08"), "08")
        self.assertEqual(mask("086"), "08/6")
        self.assertEqual(mask("08/69"), "08/69")
        self.assertEqual(mask("08/691"), "08/69")
        self.assertEqual(mask("8"), "08")
        self.assertEqual(mask("1/"), "01")
        self.assertEqual(mask("1/6"), "01/6")
        self.assertEqual(mask("13"), "1")
        self.assertEqual(mask("00"), "0")
        self.assertEqual(mask("ab12"), "12")
        self.assertEqual(mask("08/"), "08")


class KaTamDecemberRunTests(unittest.TestCase):
    def test_month_12_inserts_jv_without_vat_popup(self) -> None:
        company = ExpressCompany(folder=Path("/tmp/shop"), shop_name="ห้างทดสอบ")
        row = _row(legal_name=company.shop_name)
        form = KaTamFormConfig(
            excel_path=Path("book.xlsx"),
            pv_date="15/01/70",
            period=MonthYearPeriod(month=12, year=69),
            tax_payer_id="0115569014941",
        )
        with (
            mock.patch("services.ka_tam_match_run_service.KaTamExcelService.load_rows", return_value=[row]),
            mock.patch(
                "services.ka_tam_match_run_service.ExpressShopIndexService.load",
                return_value=[company],
            ),
            mock.patch(
                "services.ka_tam_match_run_service.ExpressJournalDateService.pending",
                return_value=([object()], []),
            ) as pending,
            mock.patch(
                "services.ka_tam_match_run_service.KaTamInsertService.insert",
                return_value="PV70010001",
            ) as pv_insert,
            mock.patch(
                "services.ka_tam_match_run_service.KaTamInsertService.insert_voucher",
                return_value="PV70010002",
            ) as payable_insert,
            mock.patch(
                "services.ka_tam_match_run_service.ExpressJournalService.insert",
                return_value="JV69120001",
            ) as jv_insert,
        ):
            KaTamMatchRunService.run(
                form,
                Path("/tmp/express"),
                on_status=lambda _message: None,
                on_progress=lambda _done, _total: None,
            )
        pv_insert.assert_called_once()
        payable_insert.assert_called_once()
        payable = pending.call_args_list[1].args[1][0]
        self.assertEqual(payable.description, "บจก.เอ็นอาร์จี แอคเคาท์ ค่าทำบัญชีค้างจ่าย ด.12/69")
        self.assertEqual(payable.lines[0].account, ACCOUNT_KA_TAM_ACCRUED)
        self.assertEqual(payable.lines[1].account, ACCOUNT_KA_TAM_VAT)
        voucher = jv_insert.call_args.args[1]
        self.assertEqual(voucher.voudat_express, "31/12/69")
        self.assertEqual(voucher.description, "บันทึกค่าทำบัญชีค้างจ่าย ปี 2569")
        self.assertEqual(voucher.lines[0].account, ACCOUNT_SERVICE)
        self.assertEqual(voucher.lines[0].amount, 1200.0)
        self.assertEqual(voucher.lines[1].account, ACCOUNT_KA_TAM_ACCRUED)


class KaTamExcelInvoiceTests(unittest.TestCase):
    def test_invoice_comes_from_excel_column(self) -> None:
        from openpyxl import Workbook

        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "ค่าทำ.xlsx"
            book = Workbook()
            sheet = book.active
            sheet.append(("ลำดับ", "นิติบุคคล", "srv", "vat", "wt", "เลขที่ใบกำกับ"))
            sheet.append((1, "ห้างทดสอบ", 1200, 84, 36, "INV-0001"))
            sheet.append((2, "ห้างทดสอบ 2", 500, 35, 15, 2026080002))
            book.save(path)
            rows = KaTamExcelService.load_rows(path)
        self.assertEqual([row.sequence for row in rows], [1, 2])
        self.assertEqual([row.invoice_number for row in rows], ["INV-0001", "2026080002"])


class KaTamLiveInsertTests(unittest.TestCase):
    @unittest.skipUnless(SAMPLE_SHOP.exists(), "sample shop folder")
    def test_insert_writes_pv_and_isvat(self) -> None:
        with TemporaryDirectory() as tmp:
            dest = Path(tmp) / "shop"
            shutil.copytree(SAMPLE_SHOP, dest)
            form = KaTamFormConfig(
                excel_path=Path("."),
                pv_date="25/07/69",
                period=MonthYearPeriod(month=7, year=69),
                tax_payer_id="0115569014941",
            )
            name = KaTamInsertService.insert(dest, _row(tax_id="0123562000773"), form)
            self.assertTrue(name.startswith("PV6907"))
            headers = DbfTableService.read_records(dest / "GLJNL.DBF")
            self.assertEqual(headers[-1]["VOUCHER"], name)
            self.assertEqual(headers[-1]["JNLTYP"], "01")
            items = [row for row in DbfTableService.read_records(dest / "GLJNLIT.DBF") if row["VOUCHER"] == name]
            self.assertEqual([row["ACCNUM"] for row in items], ["5330-05", "1154-00", "2132-02", "1111-00"])
            vat_path = dest / "ISVAT.DBF"
            table = DbfTableService.load(vat_path)
            rec = table.records_blob[(table.nrecords - 1) * table.rec_len : table.nrecords * table.rec_len]
            values = DbfTableService._unpack(table, rec)
            self.assertEqual(values["VATREC"].strip(), "P")
            self.assertEqual(values["DOCNUM"].strip(), name)
            self.assertEqual(values["REFNUM"].strip(), "NRG2026080001")
            self.assertEqual(values["TAXID"].strip(), "0115569014941")
            self.assertEqual(values["VATPRD"].strip(), "20260701")
            amt_off = 1
            for field in table.fields:
                if field.name == "AMT01":
                    raw = rec[amt_off : amt_off + field.length]
                    self.assertEqual(unpack("<d", raw)[0], 1200.0)
                    break
                amt_off += field.length


if __name__ == "__main__":
    unittest.main()
