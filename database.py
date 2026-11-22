import os
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from base import Base

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")

engine = create_engine(DATABASE_URL)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)


def init_db():
    """Create the database tables if they don't exist yet.

    This is called when the real app starts (see main.py),
    not when this file is imported, so tests don't need a database.
    """
    import models  # noqa: F401  (registers the Ticket table on Base)

    Base.metadata.create_all(bind=engine)