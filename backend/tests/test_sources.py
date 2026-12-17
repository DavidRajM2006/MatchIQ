from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.shared.models import DataKind, DataSource


def _add(db: Session, slug: str, kind: DataKind) -> None:
    # Placeholder test rows only; these are not claims about any real dataset.
    db.add(
        DataSource(
            slug=slug,
            name=f"Test source {slug}",
            kind=kind,
            url=None,
            licence="test-licence",
            attribution="test attribution",
        )
    )
    db.commit()


def test_list_sources_empty(client: TestClient) -> None:
    r = client.get("/api/v1/sources")
    assert r.status_code == 200
    assert r.json() == []


def test_list_and_filter_by_kind(client: TestClient, db: Session) -> None:
    _add(db, "test-hist", DataKind.HISTORICAL)
    _add(db, "test-sample", DataKind.SAMPLE)

    all_rows = client.get("/api/v1/sources").json()
    assert {s["slug"] for s in all_rows} == {"test-hist", "test-sample"}

    hist = client.get("/api/v1/sources", params={"kind": "historical"}).json()
    assert [s["slug"] for s in hist] == ["test-hist"]
    assert hist[0]["kind"] == "historical"


def test_invalid_kind_is_422_problem(client: TestClient) -> None:
    r = client.get("/api/v1/sources", params={"kind": "made-up"})
    assert r.status_code == 422
    body = r.json()
    assert body["status"] == 422
    assert body["errors"][0]["loc"] == ["query", "kind"]


def test_get_source_by_slug(client: TestClient, db: Session) -> None:
    _add(db, "test-hist", DataKind.HISTORICAL)
    r = client.get("/api/v1/sources/test-hist")
    assert r.status_code == 200
    assert r.json()["slug"] == "test-hist"


def test_get_missing_source_is_404(client: TestClient) -> None:
    r = client.get("/api/v1/sources/nope")
    assert r.status_code == 404
    assert "nope" in r.json()["detail"]


def test_bad_slug_format_is_rejected(client: TestClient) -> None:
    r = client.get("/api/v1/sources/BAD_SLUG!")
    assert r.status_code == 422
