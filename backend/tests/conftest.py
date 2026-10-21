import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core.database import Base, get_session
from app.core.settings import Settings
from app.data.seed_catalog import load_catalog, seed_catalog
from app.main import create_app


@pytest.fixture(scope="module")
def seeded_engine(tmp_path_factory):
    path = tmp_path_factory.mktemp("recommendations") / "catalog.db"
    engine = create_engine(f"sqlite+pysqlite:///{path.as_posix()}")
    Base.metadata.create_all(engine)
    with Session(engine) as session, session.begin():
        seed_catalog(session, load_catalog())
    yield engine
    engine.dispose()


@pytest.fixture
def catalog_client(seeded_engine):
    app = create_app(Settings(_env_file=None, database_url=None))

    def test_session():
        with Session(seeded_engine) as session:
            yield session

    app.dependency_overrides[get_session] = test_session
    with TestClient(app) as client:
        yield client
