from fastapi.testclient import TestClient
from sqlalchemy import event, select
from sqlalchemy.orm import Session

from app.core.settings import Settings
from app.main import create_app
from app.models import Ingredient
from app.services.ingredients import list_ingredient_summaries


def test_canonical_catalog_contract_and_single_query(catalog_client, seeded_engine):
    statements = []

    def record(_connection, _cursor, statement, _parameters, _context, _executemany):
        statements.append(statement)

    event.listen(seeded_engine, "before_cursor_execute", record)
    try:
        response = catalog_client.get("/api/v1/ingredients")
    finally:
        event.remove(seeded_engine, "before_cursor_execute", record)
    assert response.status_code == 200
    data = response.json()
    assert len(statements) == 1
    assert len(data) == len({item["id"] for item in data}) == 74
    assert len({item["name"] for item in data}) == 74
    assert all(
        set(item)
        == {
            "id",
            "name",
            "related_forms",
            "display_name",
            "category",
            "aliases",
            "recipe_count",
            "common_rank",
            "substitution_advice",
        }
        for item in data
    )
    assert all(isinstance(item["related_forms"], list) for item in data)
    assert data == sorted(data, key=lambda item: (item["name"], item["id"]))
    with Session(seeded_engine) as session:
        expected = [
            {"id": item.id, "name": item.normalized_name}
            for item in session.scalars(
                select(Ingredient).order_by(Ingredient.normalized_name, Ingredient.id)
            )
        ]
    assert [{"id": item["id"], "name": item["name"]} for item in data] == expected
    assert data == catalog_client.get("/api/v1/ingredients").json()
    assert next(item for item in data if item["name"] == "garlic")["related_forms"] == [
        "garlic powder"
    ]
    assert response.headers["cache-control"] == "public, max-age=300"
    assert response.headers["x-content-type-options"] == "nosniff"


def test_display_name_cannot_replace_canonical_name(seeded_engine):
    with Session(seeded_engine) as session:
        item = session.scalars(select(Ingredient)).first()
        item.name = "A different DISPLAY label"
        summary = next(row for row in list_ingredient_summaries(session) if row.id == item.id)
        assert summary.name == item.normalized_name
        session.rollback()


def test_ingredients_database_failures_are_safe(tmp_path):
    urls = [None, f"sqlite+pysqlite:///{(tmp_path / 'missing/catalog.db').as_posix()}"]
    for url in urls:
        app = create_app(Settings(_env_file=None, database_url=url))
        response = TestClient(app).get("/api/v1/ingredients")
        assert response.status_code == 503
        expected = "Database unavailable" if url else "Database is not configured"
        assert response.json() == {"detail": expected}
        assert "cache-control" not in response.headers
