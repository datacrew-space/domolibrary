from __future__ import annotations

from domolibrary.utils.sample_data import generate_cfo_sample_data


def test_generate_cfo_sample_data_shape():
    df = generate_cfo_sample_data(num_months=3, num_customers=5, seed=42)

    assert len(df) == 15
    assert list(df.columns) == [
        "date",
        "customer_id",
        "customer_name",
        "region",
        "product",
        "sales_amount",
        "units_sold",
        "cost_amount",
        "margin",
    ]
    assert df["customer_id"].nunique() == 5
    assert df["date"].nunique() == 3


def test_generate_cfo_sample_data_margin_is_consistent():
    df = generate_cfo_sample_data(num_months=1, num_customers=10, seed=1)

    computed_margin = df["sales_amount"] - df["cost_amount"]
    assert (df["margin"].round(2) == computed_margin.round(2)).all()


def test_generate_cfo_sample_data_is_reproducible_with_seed():
    df1 = generate_cfo_sample_data(num_months=2, num_customers=5, seed=7)
    df2 = generate_cfo_sample_data(num_months=2, num_customers=5, seed=7)

    assert df1.equals(df2)
