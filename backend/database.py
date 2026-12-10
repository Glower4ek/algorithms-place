from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import sessionmaker
from backend.models import Base
engine = create_engine(
    "sqlite:///dev_db.db",
    connect_args={"check_same_thread": False}
)
# LATER переход на Postgres

Session = sessionmaker(autoflush=False, bind=engine, autocommit=False)

with engine.begin() as connection:
    # FastAPI and Celery can both open the database during startup.
    connection.exec_driver_sql("BEGIN IMMEDIATE")
    Base.metadata.create_all(connection)
    columns = {column["name"] for column in inspect(connection).get_columns("problems")}
    if "starter_code" not in columns:
        connection.exec_driver_sql("ALTER TABLE problems ADD COLUMN starter_code TEXT")
    if "input_format" not in columns:
        connection.exec_driver_sql("ALTER TABLE problems ADD COLUMN input_format VARCHAR(3)")
