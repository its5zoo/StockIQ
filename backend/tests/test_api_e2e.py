from __future__ import annotations

from datetime import date, timedelta
from fastapi.testclient import TestClient

from app.main import app
from app.models.schemas import AdvisorChatRequest, SimulateRequest
from app.services.advisor import ask_advisor
from app.services.data_generator import generate_demo_datasets
from app.services.simulator import run_simulation
from app.services.store import store


def test_simulation_non_mutating(tmp_path):
    paths = generate_demo_datasets(output_dir=tmp_path)
    store.ingest_datasets(
        paths["sales"].read_bytes(),
        paths["inventory"].read_bytes(),
        paths["products"].read_bytes(),
        is_demo=True,
    )
    p_before, s_before, i_before = store.snapshot_data()

    res_up = run_simulation(
        p_before,
        s_before,
        i_before,
        SimulateRequest(demand_change_pct=30.0, supplier_delay_days=5, budget=50000.0, safety_buffer_days=6),
    )
    assert res_up.mutated_original_data is False
    assert res_up.simulated.expected_daily_demand_total > res_up.baseline.expected_daily_demand_total
    assert res_up.simulated.allocated_purchasing_cost <= 50000.0

    res_down = run_simulation(
        p_before,
        s_before,
        i_before,
        SimulateRequest(demand_change_pct=-30.0, supplier_delay_days=0, budget=0.0),
    )
    assert res_down.simulated.expected_daily_demand_total < res_down.baseline.expected_daily_demand_total
    assert res_down.simulated.allocated_purchasing_cost == 0.0

    p_after, s_after, i_after = store.snapshot_data()
    assert len(s_before) == len(s_after)
    assert float(s_before["sales_value"].sum()) == float(s_after["sales_value"].sum())
    assert float(i_before["current_stock"].sum()) == float(i_after["current_stock"].sum())
    store.reset()


def test_advisor_all_questions_and_fallback(monkeypatch, tmp_path):
    paths = generate_demo_datasets(output_dir=tmp_path)
    store.ingest_datasets(
        paths["sales"].read_bytes(),
        paths["inventory"].read_bytes(),
        paths["products"].read_bytes(),
        is_demo=True,
    )
    p, s, i = store.snapshot_data()

    questions = [
        "Which products should I purchase today?",
        "Which products will run out soon?",
        "Where is my money blocked?",
        "Why did sales decrease?",
        "How should I spend ₹10,000?",
        "Which products should I stop purchasing?",
    ]

    # Missing keys -> deterministic fallback answers every question
    monkeypatch.setattr("app.services.advisor.settings.GEMINI_API_KEY", "")
    monkeypatch.setattr("app.services.advisor.settings.GEMINI_FALLBACK_API_KEY", "")
    for q in questions:
        r = ask_advisor(p, s, i, AdvisorChatRequest(question=q))
        assert r.source == "deterministic_fallback"
        assert r.summary
        assert r.recommended_action

    # Invalid keys -> graceful fallback
    monkeypatch.setattr("app.services.advisor.settings.GEMINI_API_KEY", "INVALID_KEY_12345")
    monkeypatch.setattr("app.services.advisor.settings.GEMINI_FALLBACK_API_KEY", "INVALID_KEY_67890")
    r2 = ask_advisor(p, s, i, AdvisorChatRequest(question="Which products will run out soon?"))
    assert r2.source == "deterministic_fallback"
    assert r2.recommended_action
    store.reset()


def test_exact_fixture_csv_upload_and_reset():
    """Verify exact Phase 3 calculation fixture uploaded via CSV API and full reset."""
    store.reset()
    products_csv = (
        "product_id,product_name,category,unit,launch_date,status\n"
        "SKU-EXACT,Exact Fixture Product,Groceries,unit,2026-01-01,active\n"
    ).encode("utf-8")

    # 30 days of constant 12 units/day -> chronological forecast predicts exact 12.0/day
    start = date(2026, 11, 15)
    sales_lines = ["transaction_id,date,product_id,quantity,selling_price,sales_value"]
    for idx in range(30):
        d = (start + timedelta(days=idx)).isoformat()
        sales_lines.append(f"TXN-EX-{idx+1},{d},SKU-EXACT,12,60.00,720.00")
    sales_csv = ("\n".join(sales_lines) + "\n").encode("utf-8")

    inventory_csv = (
        "product_id,current_stock,reorder_level,unit_cost,supplier_lead_time,snapshot_date\n"
        "SKU-EXACT,40,30,45.00,5,2026-12-14\n"
    ).encode("utf-8")

    with TestClient(app) as client:
        # 1. Confirm clean empty initial workspace
        h0 = client.get("/api/health")
        assert h0.status_code == 200
        assert h0.json()["dataset_loaded"] is False
        assert client.get("/api/overview").status_code == 400

        # 2. Dry-run validate
        val_res = client.post(
            "/api/datasets/upload",
            files={
                "products": ("products.csv", products_csv, "text/csv"),
                "sales": ("sales.csv", sales_csv, "text/csv"),
                "inventory": ("inventory.csv", inventory_csv, "text/csv"),
            },
            data={"validate_only": "true"},
        )
        assert val_res.status_code == 200
        assert val_res.json()["is_valid"] is True
        assert client.get("/api/health").json()["dataset_loaded"] is False

        # 3. Commit upload
        up_res = client.post(
            "/api/datasets/upload",
            files={
                "products": ("products.csv", products_csv, "text/csv"),
                "sales": ("sales.csv", sales_csv, "text/csv"),
                "inventory": ("inventory.csv", inventory_csv, "text/csv"),
            },
            data={"validate_only": "false"},
        )
        assert up_res.status_code == 200
        assert client.get("/api/health").json()["dataset_loaded"] is True

        # 4. Verify exact inventory benchmark with fixed_safety_stock=20 and review_period_days=7
        inv = client.get("/api/inventory?fixed_safety_stock=20&review_period_days=7")
        assert inv.status_code == 200
        item = inv.json()["items"][0]
        assert item["forecast_daily_demand"] == 12.0
        assert item["stock_coverage_days"] == 3.33
        assert item["seven_day_demand"] == 84.0
        assert item["lead_time_demand"] == 60.0
        assert item["dynamic_reorder_point"] == 80.0
        assert item["target_inventory"] == 164.0
        assert item["recommended_order_qty"] == 124
        assert item["estimated_order_cost"] == 5580.0
        assert item["shortage_before_arrival_units"] == 20.0

        # 5. Reset workspace back to clean empty state
        rst = client.post("/api/datasets/reset")
        assert rst.status_code == 200
        assert rst.json()["dataset_loaded"] is False
        assert client.get("/api/health").json()["dataset_loaded"] is False


def test_api_endpoints_e2e(tmp_path):
    paths = generate_demo_datasets(output_dir=tmp_path)
    with TestClient(app) as client:
        up = client.post(
            "/api/datasets/upload",
            files={
                "products": ("products.csv", paths["products"].read_bytes(), "text/csv"),
                "sales": ("sales.csv", paths["sales"].read_bytes(), "text/csv"),
                "inventory": ("inventory.csv", paths["inventory"].read_bytes(), "text/csv"),
            },
            data={"validate_only": "false"},
        )
        assert up.status_code == 200

        ov = client.get("/api/overview")
        assert ov.status_code == 200
        ov_data = ov.json()
        assert ov_data["kpis"]["total_products"] == 50
        assert len(ov_data["action_cards"]) > 0
        first_card = ov_data["action_cards"][0]
        assert first_card["problem"] and first_card["evidence"] and first_card["expected_impact"]

        an = client.get("/api/analytics")
        assert an.status_code == 200
        assert len(an.json()["daily_series"]) > 0

        fc = client.get("/api/forecast/SKU-102?horizon=15")
        assert fc.status_code == 200
        assert len(fc.json()["forecast"]) == 15

        bad_fc = client.get("/api/forecast/SKU-102?horizon=99")
        assert bad_fc.status_code == 422

        inv = client.get("/api/inventory")
        assert inv.status_code == 200
        assert len(inv.json()["items"]) == 50

        for b in (0, 500, 5000, 10000, 100000):
            pp = client.post("/api/purchase-plan", json={"budget": b})
            assert pp.status_code == 200
            assert pp.json()["optimized_purchasing_cost"] <= b

        sim = client.post("/api/simulate", json={"demand_change_pct": 25, "supplier_delay_days": 5, "budget": 15000, "review_period_days": 7, "safety_buffer_days": 5})
        assert sim.status_code == 200

        adv = client.post("/api/advisor/chat", json={"question": "What should I purchase today?"})
        assert adv.status_code == 200

        exp = client.get("/api/export/inventory")
        assert exp.status_code == 200
        assert "product_id" in exp.text

        assert client.post("/api/datasets/reset").status_code == 200
