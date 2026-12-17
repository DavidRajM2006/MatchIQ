from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.core.db import get_db


def test_health_ok(client: TestClient) -> None:
    r = client.get("/api/v1/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_health_db_ok(client: TestClient) -> None:
    r = client.get("/api/v1/health/db")
    assert r.status_code == 200
    assert r.json()["database"] == "ok"


def test_health_db_unreachable_returns_503(client: TestClient) -> None:
    class BrokenSession:
        def execute(self, *_: object) -> None:
            raise OperationalError("SELECT 1", {}, Exception("connection refused"))

    client.app.dependency_overrides[get_db] = lambda: BrokenSession()  # type: ignore[attr-defined]
    r = client.get("/api/v1/health/db")
    assert r.status_code == 503
    assert r.headers["content-type"] == "application/problem+json"
    # Internal error text must not leak to the client.
    assert "connection refused" not in r.text


def test_unknown_route_is_problem_json(client: TestClient) -> None:
    r = client.get("/api/v1/does-not-exist")
    assert r.status_code == 404
    assert r.headers["content-type"] == "application/problem+json"
    assert r.json()["title"] == "Not Found"


def test_unhandled_exception_hides_details(client: TestClient) -> None:
    def boom() -> None:
        raise RuntimeError("secret internal detail")

    client.app.dependency_overrides[get_db] = boom  # type: ignore[attr-defined]
    r = client.get("/api/v1/sources")
    assert r.status_code == 500
    assert r.json()["detail"] == "An unexpected error occurred"
    assert "secret" not in r.text
