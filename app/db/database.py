# PostgreSQL(Supabase)와 SQLAlchemy를 연결해주는 설정 파일

from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker
from app.core.config import settings

engine = create_engine(settings.DATABASE_URL, pool_pre_ping=True, pool_recycle=3600)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

# API 요청 시 DB 세션을 생성하고, 요청이 끝나면 세션을 종료하는 함수
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()