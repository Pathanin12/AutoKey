from __future__ import annotations

from constants.routes import (
    ACCOUNT_AUDIT,
    ACCOUNT_AUDIT_PAYABLE,
    ACCOUNT_CASH,
    ACCOUNT_MISC,
    ACCOUNT_TRAVEL,
    ACCOUNT_WT,
    JNLTYP_JV,
    JNLTYP_PV,
    VOUCHER_JV_PREFIX,
    VOUCHER_PV_PREFIX,
)
from models.journal_voucher import JournalLine, JournalVoucher
from services.pp30_amount_service import has_amount


def jv_ka_sob(amount: float, date: str, description: str) -> JournalVoucher:
    money = round(amount, 2)
    return JournalVoucher(
        jnltyp=JNLTYP_JV,
        prefix=VOUCHER_JV_PREFIX,
        voudat_express=date,
        description=description,
        lines=[
            JournalLine(account=ACCOUNT_AUDIT, amount=money, is_credit=False),
            JournalLine(account=ACCOUNT_AUDIT_PAYABLE, amount=money, is_credit=True),
        ],
    )


def pv_ka_sob(travel: float, misc: float, date: str, description: str) -> JournalVoucher:
    debits: list[JournalLine] = []
    if has_amount(travel):
        debits.append(JournalLine(account=ACCOUNT_TRAVEL, amount=round(travel, 2), is_credit=False))
    if has_amount(misc):
        debits.append(JournalLine(account=ACCOUNT_MISC, amount=round(misc, 2), is_credit=False))
    rest = round(sum(line.amount for line in debits), 2)
    lines = list(debits)
    if has_amount(rest):
        lines.append(JournalLine(account=ACCOUNT_CASH, amount=rest, is_credit=True))
    return JournalVoucher(
        jnltyp=JNLTYP_PV,
        prefix=VOUCHER_PV_PREFIX,
        voudat_express=date,
        description=description,
        lines=lines,
    )


def pv_ka_sob_payment(amount: float, date: str, description: str) -> JournalVoucher:
    audit = round(amount, 2)
    withheld = round(audit * 0.03, 2)
    lines: list[JournalLine] = []
    if has_amount(audit):
        lines.append(JournalLine(account=ACCOUNT_AUDIT_PAYABLE, amount=audit, is_credit=False))
    if has_amount(withheld):
        lines.append(JournalLine(account=ACCOUNT_WT, amount=withheld, is_credit=True))
    rest = round(audit - withheld, 2)
    if has_amount(rest):
        lines.append(JournalLine(account=ACCOUNT_CASH, amount=rest, is_credit=True))
    return JournalVoucher(
        jnltyp=JNLTYP_PV,
        prefix=VOUCHER_PV_PREFIX,
        voudat_express=date,
        description=description,
        lines=lines,
    )
