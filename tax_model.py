"""Simplified Japanese foreign tax credit model for U.S. dividends.

The model is intentionally transparent and deterministic.  It is suitable for
scenario exploration, not for preparing a tax return.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal


FilingMethod = Literal["comprehensive", "separate"]


@dataclass(frozen=True)
class ModelAssumptions:
    """Inputs that stay fixed while salary and dividends vary."""

    tax_year: Literal[2025, 2026] = 2026
    filing_method: FilingMethod = "separate"
    us_withholding_rate: float = 0.10
    social_insurance_rate: float = 0.145
    social_insurance_cap: float = 2_000_000.0
    other_income_deductions: float = 0.0
    other_tax_credits: float = 0.0
    include_resident_tax: bool = True
    resident_credit_limit_ratio: float = 0.30

    def __post_init__(self) -> None:
        if self.tax_year not in (2025, 2026):
            raise ValueError("tax_year must be 2025 or 2026")
        if self.filing_method not in ("comprehensive", "separate"):
            raise ValueError("unknown filing_method")
        for name in ("us_withholding_rate", "social_insurance_rate"):
            value = getattr(self, name)
            if not 0 <= value <= 1:
                raise ValueError(f"{name} must be between 0 and 1")
        for name in (
            "social_insurance_cap",
            "other_income_deductions",
            "other_tax_credits",
            "resident_credit_limit_ratio",
        ):
            if getattr(self, name) < 0:
                raise ValueError(f"{name} cannot be negative")


@dataclass(frozen=True)
class TaxEstimate:
    gross_salary: float
    gross_us_dividend: float
    salary_income_deduction: float
    salary_income: float
    total_income: float
    basic_deduction: float
    social_insurance_deduction: float
    other_income_deductions: float
    taxable_general_income: float
    taxable_separate_dividend: float
    income_tax_before_other_credits: float
    income_tax_for_limit: float
    reconstruction_tax_for_limit: float
    foreign_income_ratio: float
    us_tax_withheld: float
    national_limit: float
    reconstruction_limit: float
    resident_limit: float
    national_credit: float
    reconstruction_credit: float
    resident_credit: float
    estimated_credit: float
    unrecovered_tax: float
    recovery_rate: float


def salary_income_deduction(gross_salary: float, tax_year: int = 2026) -> float:
    """Approximate the employment income deduction from gross salary.

    The statutory table contains small rounding bands.  For a smooth heatmap,
    this function uses the equivalent continuous formulas, so values around a
    boundary can differ from a filed return by a few thousand yen.
    """

    salary = max(float(gross_salary), 0.0)
    if tax_year == 2026:
        minimum = 740_000.0
        minimum_band_end = 2_200_000.0
    elif tax_year == 2025:
        minimum = 650_000.0
        minimum_band_end = 1_900_000.0
    else:
        raise ValueError("tax_year must be 2025 or 2026")

    if salary <= minimum:
        return salary
    if salary <= minimum_band_end:
        return minimum
    if salary <= 3_600_000:
        return salary * 0.30 + 80_000
    if salary <= 6_600_000:
        return salary * 0.20 + 440_000
    if salary <= 8_500_000:
        return salary * 0.10 + 1_100_000
    return 1_950_000.0


def basic_deduction(total_income: float, tax_year: int = 2026) -> float:
    """Return the national income-tax basic deduction."""

    income = max(float(total_income), 0.0)
    if tax_year == 2026:
        if income <= 4_890_000:
            return 1_040_000.0
        if income <= 6_550_000:
            return 670_000.0
        if income <= 23_500_000:
            return 620_000.0
    elif tax_year == 2025:
        if income <= 1_320_000:
            return 950_000.0
        if income <= 3_360_000:
            return 880_000.0
        if income <= 4_890_000:
            return 680_000.0
        if income <= 6_550_000:
            return 630_000.0
        if income <= 23_500_000:
            return 580_000.0
    else:
        raise ValueError("tax_year must be 2025 or 2026")

    # The phase-out above JPY 23.5m was unchanged by the 2026 reform.
    if income <= 24_000_000:
        return 480_000.0
    if income <= 24_500_000:
        return 320_000.0
    if income <= 25_000_000:
        return 160_000.0
    return 0.0


def floor_to_thousand(amount: float) -> float:
    """Taxable income is generally rounded down to the nearest JPY 1,000."""

    return max(float(amount), 0.0) // 1_000 * 1_000


def progressive_income_tax(taxable_income: float) -> float:
    """National income tax before reconstruction special income tax."""

    taxable = floor_to_thousand(taxable_income)
    if taxable <= 1_949_000:
        return taxable * 0.05
    if taxable <= 3_299_000:
        return taxable * 0.10 - 97_500
    if taxable <= 6_949_000:
        return taxable * 0.20 - 427_500
    if taxable <= 8_999_000:
        return taxable * 0.23 - 636_000
    if taxable <= 17_999_000:
        return taxable * 0.33 - 1_536_000
    if taxable <= 39_999_000:
        return taxable * 0.40 - 2_796_000
    return taxable * 0.45 - 4_796_000


def estimate_foreign_tax_credit(
    gross_salary: float,
    gross_us_dividend: float,
    assumptions: ModelAssumptions,
) -> TaxEstimate:
    """Estimate current-year foreign tax credit and recovery percentage."""

    salary = max(float(gross_salary), 0.0)
    dividend = max(float(gross_us_dividend), 0.0)

    employment_deduction = salary_income_deduction(salary, assumptions.tax_year)
    salary_income = max(salary - employment_deduction, 0.0)
    total_income = salary_income + dividend
    basic = basic_deduction(total_income, assumptions.tax_year)

    estimated_social = salary * assumptions.social_insurance_rate
    if assumptions.social_insurance_cap > 0:
        estimated_social = min(estimated_social, assumptions.social_insurance_cap)

    total_income_deductions = (
        basic + estimated_social + assumptions.other_income_deductions
    )

    if assumptions.filing_method == "comprehensive":
        taxable_general = floor_to_thousand(total_income - total_income_deductions)
        taxable_separate = 0.0
        income_tax_before_credits = progressive_income_tax(taxable_general)
    else:
        # Income deductions are first applied to comprehensive income.  Any
        # unused amount is then applied to the separately taxed dividend.
        taxable_general = floor_to_thousand(
            max(salary_income - total_income_deductions, 0.0)
        )
        unused_deductions = max(total_income_deductions - salary_income, 0.0)
        taxable_separate = floor_to_thousand(max(dividend - unused_deductions, 0.0))
        income_tax_before_credits = (
            progressive_income_tax(taxable_general) + taxable_separate * 0.15
        )

    income_tax_for_limit = max(
        income_tax_before_credits - assumptions.other_tax_credits,
        0.0,
    )
    reconstruction_tax = income_tax_for_limit * 0.021

    foreign_income_ratio = (
        min(dividend, total_income) / total_income if total_income > 0 else 0.0
    )
    us_tax_withheld = dividend * assumptions.us_withholding_rate

    national_limit = income_tax_for_limit * foreign_income_ratio
    reconstruction_limit = reconstruction_tax * foreign_income_ratio
    resident_limit = (
        national_limit * assumptions.resident_credit_limit_ratio
        if assumptions.include_resident_tax
        else 0.0
    )

    national_credit = min(us_tax_withheld, national_limit)
    remaining = max(us_tax_withheld - national_credit, 0.0)
    reconstruction_credit = min(remaining, reconstruction_limit)
    remaining = max(remaining - reconstruction_credit, 0.0)
    resident_credit = min(remaining, resident_limit)

    estimated_credit = national_credit + reconstruction_credit + resident_credit
    unrecovered = max(us_tax_withheld - estimated_credit, 0.0)
    recovery_rate = estimated_credit / us_tax_withheld if us_tax_withheld > 0 else 0.0

    return TaxEstimate(
        gross_salary=salary,
        gross_us_dividend=dividend,
        salary_income_deduction=employment_deduction,
        salary_income=salary_income,
        total_income=total_income,
        basic_deduction=basic,
        social_insurance_deduction=estimated_social,
        other_income_deductions=assumptions.other_income_deductions,
        taxable_general_income=taxable_general,
        taxable_separate_dividend=taxable_separate,
        income_tax_before_other_credits=income_tax_before_credits,
        income_tax_for_limit=income_tax_for_limit,
        reconstruction_tax_for_limit=reconstruction_tax,
        foreign_income_ratio=foreign_income_ratio,
        us_tax_withheld=us_tax_withheld,
        national_limit=national_limit,
        reconstruction_limit=reconstruction_limit,
        resident_limit=resident_limit,
        national_credit=national_credit,
        reconstruction_credit=reconstruction_credit,
        resident_credit=resident_credit,
        estimated_credit=estimated_credit,
        unrecovered_tax=unrecovered,
        recovery_rate=min(max(recovery_rate, 0.0), 1.0),
    )

