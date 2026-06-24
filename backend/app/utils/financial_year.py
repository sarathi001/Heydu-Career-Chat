"""Indian financial year calculations (April 1 to March 31)."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class FinancialYear:
    """An Indian financial year identified by its starting calendar year."""
    start_year: int  # e.g., 2025 represents FY 2025-26

    @property
    def end_year(self) -> int:
        return self.start_year + 1

    @property
    def label(self) -> str:
        """Format as 'FY 2025-26'."""
        return f"FY {self.start_year}-{str(self.end_year)[-2:]}"

    @property
    def date_range(self) -> str:
        return f"April {self.start_year} to March {self.end_year}"

    def __str__(self) -> str:
        return self.label


def current_fy(today: date | None = None) -> FinancialYear:
    """The Indian financial year currently in progress on `today`."""
    today = today or date.today()
    start = today.year if today.month >= 4 else today.year - 1
    return FinancialYear(start_year=start)


def previous_fy(today: date | None = None) -> FinancialYear:
    """The most recently completed Indian financial year."""
    return FinancialYear(start_year=current_fy(today).start_year - 1)
