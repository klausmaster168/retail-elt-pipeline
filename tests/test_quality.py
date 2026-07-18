"""Data-quality engine tests — clean data passes, and the checks actually catch
violations when the warehouse is corrupted."""

from __future__ import annotations

from pipeline import quality


def test_clean_pipeline_passes_all_checks(clean_con):
    results = quality.run_checks(clean_con)
    failed = [r.name for r in results if not r.passed]
    assert failed == [], f"unexpected failures on clean data: {failed}"


def test_checks_catch_a_corrupted_fact_row(clean_con):
    # Inject one bad row that breaks several rules at once: a non-existent
    # customer & product, an unaccepted status, and negative revenue.
    clean_con.execute(
        """
        INSERT INTO fact_sales VALUES
        ('BAD-1', 999001, 999999, 999999, DATE '2025-01-01', 'weird', 1,
         10.0, 0.0, -5.0, 3.0, -8.0)
        """
    )
    by_name = {r.name: r for r in quality.run_checks(clean_con)}

    assert not by_name["fact_customer_ref_integrity"].passed
    assert not by_name["fact_product_ref_integrity"].passed
    assert not by_name["fact_status_accepted_values"].passed
    assert not by_name["fact_net_revenue_non_negative"].passed
    assert not by_name["fact_reconciles_to_source"].passed
    # A rule the bad row does not touch should still pass.
    assert by_name["dim_customer_unique"].passed


def test_report_renders(clean_con):
    report = quality.format_report(quality.run_checks(clean_con))
    assert "data-quality checks passed" in report
