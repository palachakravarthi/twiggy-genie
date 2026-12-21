from sqlalchemy import create_engine
from app.core.config import settings

engine = create_engine(settings.DATABASE_URL, pool_pre_ping=True, pool_size=5, max_overflow=5)

def get_conn():
    with engine.begin() as conn:   # one transaction per request; commits on success, rolls back on error
        yield conn