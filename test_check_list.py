import unittest

from check_list import (
    CheckResult,
    country_registry_check,
    python_syntax_check,
    run_pre_live_feature_check,
    stock_etf_helper_check,
    regression_inventory_check,
    smoke_route_check,
    module_size_check,
    chart_browser_runtime_check,
    country_dropdown_runtime_check,
)


class CheckListTests(unittest.TestCase):
    def test_python_syntax_gate_passes(self):
        result = python_syntax_check()
        self.assertTrue(result.passed, result.details)

    def test_country_registry_gate_passes(self):
        result = country_registry_check()
        self.assertTrue(result.passed, result.details)

    def test_stock_etf_helpers_gate_passes(self):
        result = stock_etf_helper_check()
        self.assertTrue(result.passed, result.details)

    def test_regression_inventory_gate_passes(self):
        result = regression_inventory_check()
        self.assertTrue(result.passed, result.details)

    def test_smoke_route_gate_passes(self):
        result = smoke_route_check()
        self.assertTrue(result.passed, result.details)

    def test_module_size_gate_passes(self):
        result = module_size_check()
        self.assertTrue(result.passed, result.details)

    def test_primary_regression_inventory_passes(self):
        result = regression_inventory_check()
        self.assertTrue(result.passed, result.details)

    def test_authentication_route_smoke_passes(self):
        result = smoke_route_check()
        self.assertTrue(result.passed, result.details)

    def test_extra_live_check_runs_only_after_pre_live_passes(self):
        live_runs = []

        def live_check():
            live_runs.append(True)
            return CheckResult("Live smoke", True, "Live check passed.")

        results = run_pre_live_feature_check(
            "Test feature",
            extra_checks=[lambda: CheckResult("Extra gate", True, "Passed.")],
            live_check=live_check,
            raise_on_failure=False,
            include_default_checks=False,
        )

        self.assertTrue(live_runs)
        self.assertTrue(all(result.passed for result in results))

    def test_chart_browser_runtime_contract_passes(self):
        result = chart_browser_runtime_check()
        self.assertTrue(result.passed, result.details)

    def test_country_dropdown_runtime_contract_passes(self):
        result = country_dropdown_runtime_check()
        self.assertTrue(result.passed, result.details)


if __name__ == '__main__':
    unittest.main()
