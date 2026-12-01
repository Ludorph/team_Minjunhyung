import os
import tempfile
from pathlib import Path

import pytest

# app 모듈 import 전에 테스트용 DB·AI 설정 (AI 키 없음 → 규칙 기반 대체 경로)
_TMP = Path(tempfile.mkdtemp(prefix="feedbackcare-test-"))
# FEEDBACKCARE_TEST_DB_URL 이 있으면 PostgreSQL 로 같은 테스트를 돌린다
# (테스트가 테이블을 지우므로 운영 DB 보호를 위해 DB 이름이 _test 로 끝나야 함)
_PG_URL = os.getenv("FEEDBACKCARE_TEST_DB_URL", "")
if _PG_URL and not _PG_URL.split("?")[0].endswith("_test"):
    raise RuntimeError("FEEDBACKCARE_TEST_DB_URL 의 DB 이름은 _test 로 끝나야 합니다 (테스트가 테이블을 지웁니다)")
os.environ["FEEDBACKCARE_DB_URL"] = _PG_URL or f"sqlite:///{(_TMP / 'test.db').as_posix()}"
os.environ["FEEDBACKCARE_AI_API_KEY"] = ""  # backend/.env 의 실제 키가 테스트에 쓰이지 않도록

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.persistence.database import SessionLocal, init_db  # noqa: E402

DATA_DIR = Path(__file__).resolve().parents[2] / "data"


@pytest.fixture(scope="session", autouse=True)
def _clean_server_db():
    """서버 DB 로 돌릴 때는 이전 실행 흔적이 없도록 테이블을 비우고 시작한다 (SQLite 는 임시 파일이라 불필요)."""
    if _PG_URL:
        from app.persistence import models  # noqa: F401 - 매핑 등록
        from app.persistence.database import Base, engine

        Base.metadata.drop_all(engine)
    yield


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="session")
def agent_headers(client):
    r = client.post("/api/auth/login", json={"login_id": "agent1", "password": "agent1234"})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['token']}"}


@pytest.fixture(scope="session")
def admin_headers(client):
    r = client.post("/api/auth/login", json={"login_id": "admin1", "password": "admin1234"})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['token']}"}


@pytest.fixture()
def db():
    init_db()
    s = SessionLocal()
    try:
        yield s
    finally:
        s.close()
