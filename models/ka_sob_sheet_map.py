from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class KaSobSheetMap:
    header_row: int
    data_start_row: int
    legal_name: int
    audit_amount: int
    travel_amount: int
    misc_amount: int
