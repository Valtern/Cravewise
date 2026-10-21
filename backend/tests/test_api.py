from collections.abc import Iterator
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_session
from app.core.settings import Settings
from app.main import create_app
from app.models import Recipe


def test_health_and_missing_database() -> None:
    app = create_app(Settings(_env_file=None, database_url=None))
    client = TestClient(app)

    assert client.get("/health").json() == {"status": "ok"}
    response = client.get("/api/v1/recipes")
    assert response.status_code == 503
    assert response.json() == {"detail": "Database is not configured"}


def test_database_error_does_not_expose_connection_details(tmp_path: Path) -> None:
    database_path = tmp_path / "missing-directory" / "catalog.db"
    app = create_app(
        Settings(_env_file=None, database_url=f"sqlite+pysqlite:///{database_path.as_posix()}")
    )
    response = TestClient(app).get("/api/v1/recipes")

    assert response.status_code == 503
    assert response.json() == {"detail": "Database unavailable"}


def test_cors_only_allows_configured_origin() -> None:
    app = create_app(Settings(_env_file=None, cors_origins="http://localhost:3000"))
    client = TestClient(app)

    allowed = client.options(
        "/api/v1/recipes",
        headers={"Origin": "http://localhost:3000", "Access-Control-Request-Method": "GET"},
    )
    denied = client.options(
        "/api/v1/recipes",
        headers={"Origin": "https://other.example", "Access-Control-Request-Method": "GET"},
    )

    assert allowed.status_code == 200
    assert allowed.headers["access-control-allow-origin"] == "http://localhost:3000"
    assert denied.status_code == 400
    assert "access-control-allow-origin" not in denied.headers


def test_recipes_route_reads_repository_data() -> None:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        session.add_all(
            [
                Recipe(name="Tomato rice", prep_minutes=20, servings=2, instructions="Cook rice."),
                Recipe(name="Egg bowl", prep_minutes=10, servings=1, instructions="Cook egg."),
            ]
        )
        session.commit()

    app = create_app(Settings(_env_file=None, database_url=None))

    def test_session() -> Iterator[Session]:
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = test_session
    client = TestClient(app)

    response = client.get("/api/v1/recipes?limit=1")
    assert response.status_code == 200
    assert [recipe["name"] for recipe in response.json()] == ["Egg bowl"]
    assert client.get("/api/v1/recipes?limit=0").status_code == 422
    engine.dispose()
