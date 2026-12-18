from pathlib import Path
import sys
import tempfile

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

API_DIR = Path(__file__).resolve().parents[1]
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

from app.core.config import get_settings
from app.core.security import create_access_token, hash_password
from app.db.base import Base
from app.db.seed import seed_initial_data
from app.db.session import get_db
from app.main import app
from app.models.user import ApprovalStatus, User, UserRole


@pytest.fixture(scope="function")
def test_env(tmp_path: Path, monkeypatch):
    db_file = tmp_path / "test_solarcrm.db"
    storage_dir = tmp_path / "storage"
    storage_dir.mkdir(parents=True, exist_ok=True)

    monkeypatch.setenv("LOCAL_STORAGE_PATH", str(storage_dir))
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file}")
    get_settings.cache_clear()

    engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False},
        future=True,
    )
    TestingSessionLocal = sessionmaker(
        bind=engine, autocommit=False, autoflush=False, expire_on_commit=False
    )
    import app.db.session as db_session
    import app.main as main_mod

    monkeypatch.setattr(db_session, "engine", engine)
    monkeypatch.setattr(db_session, "SessionLocal", TestingSessionLocal)
    monkeypatch.setattr(main_mod, "SessionLocal", TestingSessionLocal)

    Base.metadata.create_all(bind=engine)

    with TestingSessionLocal() as db:
        seed_initial_data(db)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    yield TestingSessionLocal, storage_dir
    app.dependency_overrides.clear()
    engine.dispose()
    get_settings.cache_clear()


@pytest.fixture()
def client(test_env):
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def owner_headers(test_env):
    TestingSessionLocal, _ = test_env
    with TestingSessionLocal() as db:
        owner = db.query(User).filter(User.role == UserRole.OWNER.value).first()
        token = create_access_token(
            user_id=owner.id,
            organization_id=owner.organization_id,
            role=owner.role,
        )
        return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def employee_headers(test_env):
    TestingSessionLocal, _ = test_env
    with TestingSessionLocal() as db:
        owner = db.query(User).filter(User.role == UserRole.OWNER.value).first()
        emp = User(
            organization_id=owner.organization_id,
            email="emp1@truzonsolar.com",
            full_name="Field Executive One",
            phone="9876543210",
            password_hash=hash_password("Employee@123"),
            role=UserRole.EMPLOYEE.value,
            approval_status=ApprovalStatus.APPROVED.value,
            is_active=True,
            employee_code="TRZ-0002",
        )
        db.add(emp)
        db.commit()
        db.refresh(emp)
        token = create_access_token(
            user_id=emp.id,
            organization_id=emp.organization_id,
            role=emp.role,
        )
        return {"Authorization": f"Bearer {token}"}
