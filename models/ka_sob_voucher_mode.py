from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class KaSobVoucherMode:
    include_jv: bool = True
    include_misc: bool = False
    include_pay: bool = False

    @staticmethod
    def jv() -> KaSobVoucherMode:
        return KaSobVoucherMode(include_jv=True)

    @staticmethod
    def misc() -> KaSobVoucherMode:
        return KaSobVoucherMode(include_jv=False, include_misc=True)

    @staticmethod
    def pay() -> KaSobVoucherMode:
        return KaSobVoucherMode(include_jv=False, include_pay=True)

    @property
    def is_valid(self) -> bool:
        return self.include_jv or self.include_misc or self.include_pay
