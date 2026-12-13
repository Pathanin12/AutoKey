from __future__ import annotations

from dataclasses import dataclass

from models.express_company import ExpressCompany
from models.ka_sob_row import KaSobRow


@dataclass(frozen=True)
class KaSobMatchedJob:
    row: KaSobRow
    company: ExpressCompany
