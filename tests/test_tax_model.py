import math
import unittest

from tax_model import (
    ModelAssumptions,
    basic_deduction,
    estimate_foreign_tax_credit,
    progressive_income_tax,
    salary_income_deduction,
)


class TaxModelTests(unittest.TestCase):
    def test_2026_salary_deduction_boundaries(self) -> None:
        self.assertEqual(salary_income_deduction(500_000, 2026), 500_000)
        self.assertEqual(salary_income_deduction(2_200_000, 2026), 740_000)
        self.assertEqual(salary_income_deduction(3_000_000, 2026), 980_000)
        self.assertEqual(salary_income_deduction(10_000_000, 2026), 1_950_000)

    def test_2025_salary_deduction_minimum(self) -> None:
        self.assertEqual(salary_income_deduction(1_900_000, 2025), 650_000)
        self.assertEqual(salary_income_deduction(2_000_000, 2025), 680_000)

    def test_2026_basic_deduction_tiers(self) -> None:
        self.assertEqual(basic_deduction(4_890_000, 2026), 1_040_000)
        self.assertEqual(basic_deduction(4_890_001, 2026), 670_000)
        self.assertEqual(basic_deduction(6_550_001, 2026), 620_000)
        self.assertEqual(basic_deduction(24_250_000, 2026), 320_000)
        self.assertEqual(basic_deduction(25_000_001, 2026), 0)

    def test_progressive_income_tax_table(self) -> None:
        self.assertEqual(progressive_income_tax(1_950_000), 97_500)
        self.assertEqual(progressive_income_tax(3_300_000), 232_500)
        self.assertEqual(progressive_income_tax(10_000_000), 1_764_000)

    def test_credit_is_bounded_by_us_tax(self) -> None:
        assumptions = ModelAssumptions()
        result = estimate_foreign_tax_credit(8_000_000, 1_000_000, assumptions)
        self.assertGreaterEqual(result.recovery_rate, 0)
        self.assertLessEqual(result.recovery_rate, 1)
        self.assertLessEqual(result.estimated_credit, result.us_tax_withheld)
        self.assertAlmostEqual(
            result.estimated_credit + result.unrecovered_tax,
            result.us_tax_withheld,
        )

    def test_foreign_income_ratio_uses_income_not_gross_salary(self) -> None:
        assumptions = ModelAssumptions(
            social_insurance_rate=0,
            social_insurance_cap=0,
        )
        result = estimate_foreign_tax_credit(6_000_000, 1_000_000, assumptions)
        expected = 1_000_000 / (4_360_000 + 1_000_000)
        self.assertTrue(math.isclose(result.foreign_income_ratio, expected))

    def test_zero_dividend_is_safe(self) -> None:
        result = estimate_foreign_tax_credit(6_000_000, 0, ModelAssumptions())
        self.assertEqual(result.us_tax_withheld, 0)
        self.assertEqual(result.estimated_credit, 0)
        self.assertEqual(result.recovery_rate, 0)

    def test_resident_tax_toggle_changes_available_credit(self) -> None:
        with_resident = estimate_foreign_tax_credit(
            5_000_000,
            2_000_000,
            ModelAssumptions(include_resident_tax=True),
        )
        without_resident = estimate_foreign_tax_credit(
            5_000_000,
            2_000_000,
            ModelAssumptions(include_resident_tax=False),
        )
        self.assertGreaterEqual(
            with_resident.estimated_credit,
            without_resident.estimated_credit,
        )


if __name__ == "__main__":
    unittest.main()

