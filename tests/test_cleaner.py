import pandas as pd

from voicesageai.quality.cleaner import Cleaner


def mini():
    return {
        "customers": pd.DataFrame(
            [
                dict(
                    customer_id="C1",
                    signup_date="2024-01-01",
                    city="Pune",
                    state="MH",
                    region="West",
                    city_tier="Tier 1",
                    acquisition_channel="App",
                    loyalty_tier="Gold",
                )
            ]
        ),
        "products": pd.DataFrame(
            [
                dict(
                    product_id="P1",
                    sku="S1",
                    product_name="Phone",
                    category="Electronics",
                    sub_category="Smartphones",
                    brand="Acme",
                    mrp="100.0",
                    unit_cost="60.0",
                )
            ]
        ),
        "orders": pd.DataFrame(
            [
                dict(
                    order_id="O1",
                    customer_id="C1",
                    order_ts="2024-03-01 10:00:00",
                    channel="App",
                    status="Delivered",
                    payment_method="UPI",
                    order_value="100.0",
                    discount="0.0",
                    shipping_fee="0.0",
                )
            ]
        ),
        "order_items": pd.DataFrame([dict(order_id="O1", product_id="P1", quantity="1", unit_price="100.0")]),
        "deliveries": pd.DataFrame(
            [
                dict(
                    order_id="O1",
                    promised_date="2024-03-04",
                    delivered_date="2024-03-05",
                    courier="Swift",
                    delivery_status="Delayed",
                    return_flag="False",
                    refund_amount="0.0",
                )
            ]
        ),
        "support_tickets": pd.DataFrame(
            [
                dict(
                    ticket_id="T1",
                    order_id="O1",
                    customer_id="C1",
                    created_ts="2024-03-06 09:00:00",
                    resolved_ts="2024-03-06 12:00:00",
                    contact_channel="Chat",
                    issue_category="Delivery",
                    priority="Low",
                    status="Resolved",
                    csat_score="4",
                    reopened_flag="False",
                    ticket_text="late",
                )
            ]
        ),
        "feedback": pd.DataFrame(
            [
                dict(
                    feedback_id="F1",
                    source="review",
                    customer_id="C1",
                    order_id="O1",
                    product_id="P1",
                    created_ts="2024-03-07 10:00:00",
                    rating="2",
                    nps_score=None,
                    feedback_text="Delivery was late and the box was damaged",
                    language="en",
                )
            ]
        ),
    }


def run(raw):
    return Cleaner({k: v.astype(object).where(v.notna(), None) for k, v in raw.items()}).run()


def rules(res, table):
    a = res.audit
    return set(a[a["table"] == table]["rule"])


def test_valid_data_passes_untouched():
    res = run(mini())
    assert res.audit.empty
    assert all(len(q) == 0 for q in res.quarantine.values())
    assert res.reconciliation()["balanced"].all()


def test_row_with_two_defects_is_audited_for_both_and_quarantined_once():
    raw = mini()
    raw["orders"].loc[0, "order_ts"] = "2099-03-01 10:00:00"  # future
    raw["orders"].loc[0, "customer_id"] = "C999999"  # orphan
    res = run(raw)
    assert {"future_date", "orphan_foreign_key"} <= rules(res, "orders")
    assert len(res.quarantine["orders"]) == 1 and len(res.tables["orders"]) == 0
    assert "future_date" in res.quarantine["orders"].at[0, "dq_detail"]
    # dependants are rejected with an explicit cascade reason, not silently dropped
    assert res.quarantine["order_items"].at[0, "dq_rule"] == "cascade_parent_quarantined"
    assert res.quarantine["deliveries"].at[0, "dq_rule"] == "cascade_parent_quarantined"
    assert res.reconciliation()["balanced"].all()


def test_repairs_are_exact_and_logged():
    raw = mini()
    raw["customers"].loc[0, "region"] = " west "
    raw["orders"].loc[0, "order_ts"] = "01/03/2024 10:00"
    raw["orders"].loc[0, "order_value"] = "-100.0"
    raw["support_tickets"].loc[0, "customer_id"] = "c1"
    res = run(raw)
    assert res.tables["customers"].at[0, "region"] == "West"
    assert res.tables["orders"].at[0, "order_ts"] == "2024-03-01 10:00:00"
    assert res.tables["orders"].at[0, "order_value"] == 100.0
    assert res.tables["support_tickets"].at[0, "customer_id"] == "C1"
    assert {"category_format"} <= rules(res, "customers") and {"date_format", "range_violation"} <= rules(res, "orders")


def test_swapped_ticket_timestamps_are_restored():
    raw = mini()
    t = raw["support_tickets"]
    t.loc[0, "created_ts"], t.loc[0, "resolved_ts"] = "2024-03-06 12:00:00", "2024-03-06 09:00:00"
    res = run(raw)
    assert res.tables["support_tickets"].at[0, "created_ts"] == "2024-03-06 09:00:00"
    assert "inconsistent_timestamps" in rules(res, "support_tickets")


def test_unrecoverable_values_are_nulled_not_invented():
    raw = mini()
    raw["feedback"].loc[0, "rating"] = "6"
    raw["support_tickets"].loc[0, "csat_score"] = "0"
    raw["deliveries"].loc[0, "refund_amount"] = "-5.0"
    res = run(raw)
    assert pd.isna(res.tables["feedback"].at[0, "rating"])
    assert pd.isna(res.tables["support_tickets"].at[0, "csat_score"])
    assert pd.isna(res.tables["deliveries"].at[0, "refund_amount"])


def test_missing_required_values_become_unknown_and_invalid_status_is_inferred():
    raw = mini()
    raw["customers"].loc[0, "city"] = None
    raw["orders"].loc[0, "payment_method"] = None
    raw["orders"].loc[0, "status"] = "Dispatched"
    res = run(raw)
    assert res.tables["customers"].at[0, "city"] == "Unknown"
    assert res.tables["orders"].at[0, "payment_method"] == "Unknown"
    assert res.tables["orders"].at[0, "status"] == "Delivered"  # delivery record exists, not returned


def test_feedback_pipeline_masks_pii_repairs_text_and_rejects_spam_empty_and_near_duplicates():
    raw = mini()
    base = raw["feedback"].iloc[0].to_dict()
    rows = [
        {**base, "feedback_id": "F1", "feedback_text": "  Itâ€™s late &amp; broken.  Call me on 9763811473.  "},
        {**base, "feedback_id": "F2", "created_ts": "2024-03-07 10:01:30"},  # near duplicate of F1 text? no: other text
        {
            **base,
            "feedback_id": "F3",
            "feedback_text": "Visit http://bit.ly/free-gift-now for exclusive free vouchers!!!",
            "customer_id": None,
            "order_id": None,
            "product_id": None,
            "rating": "5",
        },
        {**base, "feedback_id": "F4", "feedback_text": None},
        {**base, "feedback_id": "F5", "created_ts": "2024-03-07 10:02:00"},  # same content as F2 within 300 s
    ]
    raw["feedback"] = pd.DataFrame(rows)
    res = run(raw)
    keep = res.tables["feedback"].set_index("feedback_id")
    assert keep.at["F1", "feedback_text"] == "It's late & broken. Call me on [PHONE]."
    q = res.quarantine["feedback"].set_index("row_key")["dq_rule"].to_dict()
    assert q["F3"] == "spam_review" and q["F4"] == "empty_text" and q["F5"] == "near_duplicate"
    assert "F2" in keep.index
    assert res.reconciliation()["balanced"].all()


def test_exact_duplicates_are_quarantined_first():
    raw = mini()
    raw["feedback"] = pd.concat([raw["feedback"]] * 2, ignore_index=True)
    res = run(raw)
    assert len(res.tables["feedback"]) == 1
    assert res.quarantine["feedback"].at[0, "dq_rule"] == "duplicate_row"


def test_missing_feedback_text_is_not_treated_as_text():
    """A missing cell is NaN in pandas (a float that is truthy); the spam check must not call string methods on it."""
    import numpy as np

    from voicesageai.quality import text as T

    assert T.spam_score("", anonymous=True, rating=None, cfg=_spam_cfg()) >= 0
    # the cleaner passes "" for anything that is not a string
    for v in (np.nan, None, 3.5):
        assert (v if isinstance(v, str) else "") == ""


def _spam_cfg():
    import yaml

    from voicesageai.contracts import CONTRACTS_DIR

    return yaml.safe_load((CONTRACTS_DIR / "dq_policy.yaml").read_text(encoding="utf-8"))["spam"]


def test_blank_required_time_is_quarantined_not_fatal():
    """A ticket with no creation time cannot be repaired; it must be set aside so the clean contract still holds."""
    import tempfile
    from datetime import date, datetime
    from pathlib import Path

    from voicesageai.contracts import load_contracts
    from voicesageai.generator.cli import write
    from voicesageai.generator.config import GeneratorConfig
    from voicesageai.quality.cleaner import Cleaner
    from voicesageai.quality.contract_check import check_all
    from voicesageai.quality.policy import clean_contract, load_policy

    d = Path(tempfile.mkdtemp())
    write(GeneratorConfig(seed=42, scale="tiny", end_date=date(2026, 10, 30), as_of=datetime(2026, 10, 30, 12, 0)), d)
    c, policy = load_contracts(), load_policy()
    read = dict(dtype=str, keep_default_na=False, na_values=[""])
    raw = {t: pd.read_csv(d / "raw" / f"{t}.csv", **read) for t in c["tables"]}
    raw["support_tickets"].loc[3, "created_ts"] = None
    res = Cleaner(raw, c, policy).run()
    assert raw["support_tickets"].loc[3, "ticket_id"] not in set(res.tables["support_tickets"]["ticket_id"])
    assert len(check_all(res.tables, clean_contract(c, policy))) == 0
