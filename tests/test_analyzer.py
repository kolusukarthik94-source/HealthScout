"""
Unit Tests for Pandas & NumPy Analytics Engine
Validates DataFrame creation, missing value imputation, and KPI aggregations.
"""

import pytest
import pandas as pd
from backend.app.services.analyzer import analytics_engine


def test_load_hospitals_dataframe():
    df = analytics_engine.load_hospitals_dataframe()
    assert isinstance(df, pd.DataFrame)
    assert not df.empty
    assert "icu_occupancy_pct" in df.columns
    assert "general_occupancy_pct" in df.columns
    # Check no nulls exist after imputation
    assert df["available_icu_beds"].isnull().sum() == 0


def test_load_doctors_dataframe():
    df = analytics_engine.load_doctors_dataframe()
    assert isinstance(df, pd.DataFrame)
    assert not df.empty
    assert "consultation_fee" in df.columns
    assert df["consultation_fee"].isnull().sum() == 0


def test_summary_kpis():
    kpis = analytics_engine.get_summary_kpis()
    assert kpis["total_hospitals"] >= 10
    assert kpis["total_icu_beds"] > 0
    assert kpis["available_icu_beds"] >= 0
    assert kpis["total_doctors"] > 0
    assert kpis["average_consultation_fee"] > 0


def test_district_aggregations():
    dist_stats = analytics_engine.get_district_aggregation()
    assert len(dist_stats) > 0
    for d in dist_stats:
        assert "district" in d
        assert "total_icu" in d
        assert "icu_occupancy_pct" in d


def test_specialty_breakdown():
    specs = analytics_engine.get_specialty_breakdown()
    assert len(specs) > 0
    for s in specs:
        assert "specialty" in s
        assert "avg_fee" in s
