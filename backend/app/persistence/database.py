"""DB 엔진/세션 (persistence 계층)."""
from collections.abc import Iterator
from typing import Any

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.infra.config import get_settings

_settings = get_settings()
_is_sqlite = _settings.db_url.startswith("sqlite")

if _is_sqlite:
    engine = create_engine(_settings.db_url, connect_args={"check_same_thread": False})
else:
    # 서버 DB(PostgreSQL): 일괄 분석 작업 수(기본 8) + 요청 처리분을 감당하는 연결 풀.
    # pool_pre_ping·pool_recycle: 무료 호스팅이 오래 놀던 연결을 끊어도 다음 요청이 실패하지 않게 한다.
    engine = create_engine(_settings.db_url, pool_size=10, max_overflow=10, pool_pre_ping=True, pool_recycle=300)

if _is_sqlite:
    @event.listens_for(engine, "connect")
    def _enable_fk(dbapi_conn: Any, _record: Any) -> None:
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def db_kind() -> str:
    """사용 중인 DB 종류(sqlite/postgresql). 주소·비밀번호는 노출하지 않는다.

    DB 주소 환경변수 이름이 틀리면 오류 없이 SQLite 로 대체되므로, 시작 로그로 알 수 있게 한다.
    """
    return engine.dialect.name


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """테이블 생성 + 초기 데이터 시드."""
    from app.persistence import models  # noqa: F401 - 매핑 등록
    from app.persistence.seed import seed_initial_data

    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        seed_initial_data(db)
