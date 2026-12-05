import os
import tempfile
from pathlib import Path

_tmp = Path(tempfile.mkdtemp(prefix="cms-test-"))
os.environ["CMS_DATABASE_URL"] = f"sqlite:///{(_tmp / 'test.db').as_posix()}"
os.environ["CMS_STORAGE_DIR"] = str(_tmp / "storage")
os.environ["CMS_SEED_DEMO_DATA"] = "false"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.database import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Role, User  # noqa: E402


@pytest.fixture(autouse=True)
def fresh_db():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield


@pytest.fixture
def users():
    with SessionLocal() as db:
        made = {
            name: User(full_name=name.title(), email=f"{name}@test.local", role=role)
            for name, role in [
                ("alice", Role.CLAIMANT),
                ("bob", Role.CLAIMANT),
                ("sam", Role.STAFF),
                ("tara", Role.STAFF),
            ]
        }
        db.add_all(made.values())
        db.commit()
        return {name: str(u.id) for name, u in made.items()}


@pytest.fixture
def as_user(users):
    """as_user('alice') -> a TestClient acting as that user (each gets its own cookie jar)."""
    clients = []

    def make(name: str) -> TestClient:
        client = TestClient(app)
        client.__enter__()
        clients.append(client)
        assert client.post("/api/auth/switch", json={"user_id": users[name]}).status_code == 200
        return client

    yield make
    for c in clients:
        c.__exit__(None, None, None)


CLAIM = {
    "incident_type": "Motor",
    "incident_date": "2026-11-01",
    "incident_location": "Jalan Ampang",
    "description": "Rear-ended at a traffic light, bumper damaged.",
    "claimed_amount": "3200.00",
}
