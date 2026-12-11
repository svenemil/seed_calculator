import os
import tempfile

os.environ["SEED_DB_PATH"] = os.path.join(tempfile.mkdtemp(), "test.db")

from fastapi.testclient import TestClient  # noqa: E402

from app import calc  # noqa: E402
from app.main import app  # noqa: E402


def test_example_from_pdf():
    # (65*20)^3 / (65*86400*32.5) = 12.037...
    r = calc.calculate(65, 20, 3, 1)
    assert abs(float(r.value) - 12.0374) < 0.001


def test_factor_divides_result():
    r1 = calc.calculate(65, 20, 3, 1)
    r2 = calc.calculate(65, 20, 3, 32.5)
    assert abs(float(r1.value) / float(r2.value) - 32.5) < 1e-9


def test_huge_numbers_do_not_overflow():
    r = calc.calculate(65, 3600, 365, 1)
    mant, exp = r.mantissa_exponent()
    assert exp > 1500
    assert 1 <= float(mant) < 10
    assert r.to_dict()["value"] is None


def test_api_calculate_and_saved_inputs():
    with TestClient(app) as client:
        res = client.post("/api/calculate", json={"n": 65, "i": 20, "d": 3, "f": 1})
        assert res.status_code == 200
        body = res.json()
        assert body["result"]["value"].startswith("12.03")
        assert body["series"][-1]["day"] == 3

        assert client.post("/api/calculate", json={"n": 0, "i": 20, "d": 3, "f": 1}).status_code == 422

        saved = client.post("/api/inputs", json={"name": "Test", "n": 65, "i": 20, "d": 3, "f": 16.25})
        assert saved.status_code == 201
        items = client.get("/api/inputs").json()
        assert items[0]["name"] == "Test"
        assert client.delete(f"/api/inputs/{saved.json()['id']}").status_code == 204
        assert client.get("/api/inputs").json() == []


def test_version_is_reported():
    with TestClient(app) as client:
        assert client.get("/api/health").json()["versjon"].startswith("Seed calculator ")
        assert "versjon" in client.get("/api/config").json()
