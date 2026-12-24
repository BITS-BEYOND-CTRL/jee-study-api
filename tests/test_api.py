import os, tempfile
os.environ["JEE_API_DB"] = tempfile.mktemp(suffix=".db")
from fastapi.testclient import TestClient
from app.main import app
client = TestClient(app)

def test_health(): assert client.get("/health").json()["status"] == "ok"
def test_syllabus_54(): assert client.get("/syllabus").json()["total_units"] == 54
def test_topics_seeded(): assert len(client.get("/topics").json()) == 54
def test_update_sets_due_date():
    r = client.patch("/topics/1", json={"status":"revised","confidence":4,"pyq_count":25})
    assert r.status_code == 200 and r.json()["due_date"] and r.json()["revisions"] >= 1
def test_mock_total_recalculated():
    r = client.post("/mocks", json={"physics":70,"chemistry":65,"maths":60})
    assert r.status_code == 201 and r.json()["total"] == 195
def test_mock_validation():
    assert client.post("/mocks", json={"physics":101,"chemistry":0,"maths":0}).status_code == 422
def test_mistake_flow():
    m = client.post("/mistakes", json={"subject":"Physics","error_type":"calculation","description":"sign error"}).json()
    assert client.patch(f"/mistakes/{m['id']}/toggle").json()["fixed"] == 1
def test_readiness():
    data = client.get("/analytics/readiness").json()
    assert data["total_units"] == 54 and "readiness_score" in data

def test_sessions_and_export():
    r=client.post("/sessions", json={"subject":"Physics","minutes":50,"topic":"Optics"})
    assert r.status_code==201
    assert client.get("/sessions").json()["total_minutes"]>=50
    data=client.get("/export").json()
    assert len(data["topics"])==54 and "sessions" in data
def test_weekly_plan():
    data=client.get("/analytics/weekly-plan?days=7&per_day=6").json()
    assert len(data["plan"])==7 and len(data["plan"][0]["topics"])<=6
