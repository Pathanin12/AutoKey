from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class KaSobRow:
    row_number: int
    sequence: int
    sheet_name: str
    legal_name: str
    audit_amount: float
    travel_amount: float = 0.0
    misc_amount: float = 0.0
