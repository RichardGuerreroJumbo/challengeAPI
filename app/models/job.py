from sqlalchemy import Column, Integer, String
from app.database import Base

class Job(Base):
    """
    Modelo relacional SQLAlchemy que representa la tabla 'jobs'.
    Mapea el esquema del archivo jobs.csv.
    """
    __tablename__ = "jobs"

    id = Column(Integer, primary_key=True, index=True, nullable=False)
    job = Column(String, nullable=False)

    def __repr__(self) -> str:
        return f"<Job(id={self.id}, job='{self.job}')>"