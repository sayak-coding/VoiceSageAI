import pytest

from voicesageai.ingestion import land, load_run, verify

TABLES = ["customers", "products", "orders", "order_items", "deliveries", "support_tickets", "feedback"]


def _raw(tmp_path):
    d = tmp_path / "raw"
    d.mkdir()
    heads = {
        "customers": "customer_id,signup_date,city,state,region,city_tier,acquisition_channel,loyalty_tier",
        "products": "product_id,sku,product_name,category,sub_category,brand,mrp,unit_cost",
        "orders": "order_id,customer_id,order_ts,channel,status,payment_method,order_value,discount,shipping_fee",
        "order_items": "order_id,product_id,quantity,unit_price",
        "deliveries": "order_id,promised_date,delivered_date,courier,delivery_status,return_flag,refund_amount",
        "support_tickets": "ticket_id,order_id,customer_id,created_ts,resolved_ts,contact_channel,issue_category,"
        "priority,status,csat_score,reopened_flag,ticket_text",
        "feedback": "feedback_id,source,customer_id,order_id,product_id,created_ts,rating,nps_score,"
        "feedback_text,language",
    }
    for t in TABLES:
        (d / f"{t}.csv").write_text(heads[t] + "\n", encoding="utf-8")
    (d / "feedback.csv").write_text(
        heads["feedback"] + '\nF1,review,C1,,,2025-01-01 10:00:00,,,"line one\nline two, with comma",en\n',
        encoding="utf-8",
    )
    return d


def test_landing_copies_hashes_and_counts_quoted_newlines(tmp_path):
    run = land(_raw(tmp_path), tmp_path / "landing", "r1")
    m = verify(run)
    assert m["tables"]["feedback"]["rows"] == 1  # one record even though it spans two physical lines
    assert m["tables"]["customers"]["rows"] == 0


def test_landing_is_immutable_and_detects_tampering(tmp_path):
    raw = _raw(tmp_path)
    run = land(raw, tmp_path / "landing", "r1")
    with pytest.raises(FileExistsError):
        land(raw, tmp_path / "landing", "r1")
    (run / "customers.csv").write_text("tampered\n")
    with pytest.raises(ValueError, match="modified after landing"):
        verify(run)


def test_missing_source_file_is_rejected_and_leaves_no_partial_run(tmp_path):
    raw = _raw(tmp_path)
    (raw / "orders.csv").unlink()
    with pytest.raises(FileNotFoundError):
        land(raw, tmp_path / "landing", "r1")
    assert not (tmp_path / "landing" / "run_r1").exists()


def test_loader_reads_everything_as_text_and_blank_as_none(tmp_path):
    run = land(_raw(tmp_path), tmp_path / "landing", "r1")
    t = load_run(run)
    fb = t["feedback"]
    assert fb.at[0, "order_id"] is None and fb.at[0, "created_ts"] == "2025-01-01 10:00:00"
    assert "\n" in fb.at[0, "feedback_text"]
