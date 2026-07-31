from sqlalchemy import Column, Integer, String
from app.database import Base

class Department(Base):
    """
    Modelo relacional SQLAlchemy que representa la tabla 'departments'.
    Mapea el esquema del archivo departments.csv.
    """
    __tablename__ = "departments"

    id = Column(Integer, primary_key=True, index=True, nullable=False)
    department = Column(String, nullable=False)

    def __repr__(self) -> str:
        return f"<Department(id={self.id}, department='{self.department}')>"