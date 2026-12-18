from datetime import datetime, timedelta, timezone


def create_item(client, **overrides):
    payload = {"sku": "DEMO-A4", "product_name": "DEMO A4 Paper", "warehouse_location": "Bengaluru", "current_stock": 100, "safety_stock": 20, "lead_time_days": 4, "manual_daily_demand": 40}
    payload.update(overrides)
    response = client.post("/api/inventory", json=payload)
    assert response.status_code == 201
    return response.json()


def test_inventory_movements_and_negative_stock_protection(client):
    item = create_item(client)
    consumed = client.post(f"/api/inventory/{item['id']}/consume", json={"quantity": 30, "note": "DEMO demand"})
    assert consumed.status_code == 200
    assert client.get(f"/api/inventory/{item['id']}").json()["current_stock"] == 70
    assert client.post(f"/api/inventory/{item['id']}/consume", json={"quantity": 71}).status_code == 422
    client.post(f"/api/inventory/{item['id']}/receive", json={"quantity": 5})
    history = client.get(f"/api/inventory/{item['id']}/history").json()
    assert [row["movement_type"] for row in history] == ["consumption", "manual_receipt"]


def test_shipment_aware_forecast_and_exactly_once_receipt(client):
    item = create_item(client)
    expected = (datetime.now(timezone.utc) + timedelta(days=2)).isoformat()
    created = client.post(f"/api/inventory/{item['id']}/restock", json={"quantity": 120, "origin": "Bengaluru", "destination": "Mysuru", "expected_delivery": expected, "confirmed": True})
    assert created.status_code == 201
    shipment = created.json()
    on_time = client.get(f"/api/inventory/{item['id']}/forecast?days=7").json()
    assert on_time["reliable_incoming_quantity"] == 120
    assert on_time["recommended_restock_quantity"] == 0

    client.patch(f"/api/shipments/{shipment['id']}/status", json={"status": "delayed", "current_location": "Ramanagara"})
    delayed = client.get(f"/api/inventory/{item['id']}/forecast?days=7").json()
    assert delayed["reliable_incoming_quantity"] == 0
    assert delayed["recommended_restock_quantity"] == 80
    assert delayed["urgency"] == "high"

    for _ in range(2):
        assert client.patch(f"/api/shipments/{shipment['id']}/status", json={"status": "delivered", "current_location": "Mysuru"}).status_code == 200
    assert client.get(f"/api/inventory/{item['id']}").json()["current_stock"] == 220


def test_insufficient_data_forecast(client):
    item = create_item(client, sku="NO-DEMAND", manual_daily_demand=None)
    report = client.get(f"/api/inventory/{item['id']}/forecast?days=7").json()
    assert report["urgency"] == "insufficient_data"
    assert report["average_daily_demand"] is None


def test_supplier_inbound_shipment_persists_name_and_links_inventory(client):
    item = create_item(client)
    response = client.post("/api/shipments", json={
        "product_name": item["product_name"], "quantity": 12, "origin": "Akash Supplier",
        "destination": item["warehouse_location"], "current_location": "Ramanagara",
        "expected_delivery": (datetime.now(timezone.utc) + timedelta(days=2)).isoformat(),
        "supplier_name": "Akash Paper Suppliers", "note": "Supplier-reported departure",
        "inventory_item_id": item["id"], "is_inbound_replenishment": True,
    })
    assert response.status_code == 201
    shipment = response.json()
    assert shipment["supplier_name"] == "Akash Paper Suppliers"
    assert shipment["inventory_item_id"] == item["id"]
    assert shipment["is_inbound_replenishment"] is True
    assert client.get(f"/api/shipments/{shipment['id']}/history").json()[0]["location"] == "Ramanagara"


def test_location_alias_coordinates_are_persisted(client):
    item = create_item(client)
    shipment = client.post("/api/shipments", json={
        "product_name": item["product_name"], "quantity": 5, "origin": "Bangalore", "destination": "Mysuru",
        "current_location": "Bengaluru", "expected_delivery": (datetime.now(timezone.utc) + timedelta(days=1)).isoformat(),
        "supplier_name": "Akash", "inventory_item_id": item["id"], "is_inbound_replenishment": True,
    }).json()
    updated = client.patch(f"/api/shipments/{shipment['id']}/status", json={"status": "in_transit", "current_location": "Mysore", "note": "Alias test"}).json()
    assert updated["resolved_location"] == "Mysuru"
    assert updated["latitude"] == 12.2958
    event = client.get(f"/api/shipments/{shipment['id']}/history").json()[-1]
    assert event["resolved_location"] == "Mysuru"


def test_customer_order_reserves_stock_forecast_and_cancellation_once(client):
    item = create_item(client, sku="A4-500", product_name="A4 Printing Paper", current_stock=500,
                       safety_stock=100, lead_time_days=5, manual_daily_demand=50,
                       average_daily_sales=50, price_per_unit=10)
    payload = {"customer_name": "SmartLink Ltd", "delivery_person_name": "Ravi", "inventory_item_id": item["id"],
               "quantity": 300, "destination": "Mysuru", "expected_delivery": (datetime.now(timezone.utc) + timedelta(days=1)).isoformat(),
               "client_request_id": "a4-unique-order"}
    assert client.post("/api/orders", json=payload).status_code == 201
    assert client.post("/api/orders", json=payload).status_code == 201
    assert client.get(f"/api/inventory/{item['id']}").json()["current_stock"] == 200
    forecast = client.get(f"/api/inventory/{item['id']}/forecast?days=7").json()
    assert forecast["stock_coverage_days"] == 4
    assert forecast["days_of_stock_lost"] == 6
    assert forecast["urgency"] == "high"
    assert forecast["recommended_restock_quantity"] == 150
    order_id = client.get("/api/orders").json()[0]["id"]
    assert client.post(f"/api/orders/{order_id}/cancel").status_code == 200
    assert client.post(f"/api/orders/{order_id}/cancel").status_code == 200
    assert client.get(f"/api/inventory/{item['id']}").json()["current_stock"] == 500
