from __future__ import annotations

from constants.routes import (
    ACCOUNT_AUDIT,
    ACCOUNT_AUDIT_PAYABLE,
    JNLTYP_JV,
    VOUCHER_JV_PREFIX,
)
from models.journal_voucher import JournalLine, JournalVoucher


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
