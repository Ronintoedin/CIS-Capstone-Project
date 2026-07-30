from sqlalchemy import create_engine
from sqlalchemy.engine import URL
from sqlalchemy.orm import sessionmaker
from sqlalchemy.ext.declarative import declarative_base

URL_DATABASE = URL.create(
    drivername="postgresql+psycopg2",
    username="ComplianceGrid",
    password="P1zz@_P@rty", # Special characters are handled safely here
    host="localhost",
    port=5432,
    database="compliancegrid"
)

engine = create_engine(URL_DATABASE)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()
