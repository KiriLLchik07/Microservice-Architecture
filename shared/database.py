import os

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker


def database(name: str) -> sessionmaker[Session]:
    engine = create_engine(os.environ[name], pool_pre_ping=True)
    return sessionmaker(engine, expire_on_commit=False)
