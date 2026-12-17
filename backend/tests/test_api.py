from datetime import datetime, timedelta, timezone
from importlib import reload

from fastapi.testclient import TestClient


def shipment_payload(**overrides):
    data = {
        "product_name": "A4 Paper", "quantity": 100, "origin": "Bengaluru",
        "destination": "Mysuru", "expected_delivery": (datetime.now(timezone.utc) + timedelta(days=1)).isoformat(),
    }
    data.update(overrides)
    return data


def test_health_and_shipment_lifecycle(client):
    assert client.get("/api/health").json() == {"status": "ok"}
    created = client.post("/api/shipments", json=shipment_payload())
    assert created.status_code == 201
    shipment = created.json()
    assert shipment["tracking_id"] == "SHP-1001"
    assert shipment["status"] == "pending"
    assert shipment["current_location"] == "Bengaluru"
    assert shipment["created_at"].endswith("Z")

    updated = client.patch(f"/api/shipments/{shipment['id']}/status", json={
        "status": "in_transit", "current_location": "Mandya", "note": "Reached Mandya"
    })
    assert updated.status_code == 200
    assert updated.json()["status"] == "in_transit"
    history = client.get(f"/api/shipments/{shipment['id']}/history").json()
    assert len(history) == 2
    assert history[-1]["note"] == "Reached Mandya"
    assert client.get("/api/shipments/999").status_code == 404


def test_validation_dashboard_and_persistence(client):
    assert client.post("/api/shipments", json=shipment_payload(quantity=0)).status_code == 422
    client.post("/api/shipments", json=shipment_payload(expected_delivery=(datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()))
    dashboard = client.get("/api/dashboard").json()
    assert dashboard["total"] == 1
    assert dashboard["pending"] == 1
    assert dashboard["overdue"] == 1
    assert client.get("/api/shipments").json()[0]["product_name"] == "A4 Paper"


def test_websocket_broadcasts_after_commits(client):
    with client.websocket_connect("/ws/shipments") as websocket:
        created = client.post("/api/shipments", json=shipment_payload()).json()
        assert websocket.receive_json() == {"event": "shipment_created", "shipment_id": created["id"]}
        client.patch(f"/api/shipments/{created['id']}/status", json={"status": "delayed", "current_location": "Mandya"})
        assert websocket.receive_json() == {"event": "shipment_updated", "shipment_id": created["id"]}


def test_persistence_after_application_restart(client):
    created = client.post("/api/shipments", json=shipment_payload()).json()

    # Reloading the application module mimics a server restart; SQLite data remains intact.
    import main
    from database import engine
    engine.dispose()
    restarted_app = reload(main).app
    with TestClient(restarted_app) as restarted_client:
        response = restarted_client.get(f"/api/shipments/{created['id']}")
    assert response.status_code == 200
    assert response.json()["tracking_id"] == created["tracking_id"]
