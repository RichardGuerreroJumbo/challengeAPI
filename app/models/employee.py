from sqlalchemy import Column, Integer, String, ForeignKey
from sqlalchemy.orm import relationship
from app.database import Base

class HiredEmployee(Base):
    """
    Modelo relacional SQLAlchemy que representa la tabla 'hired_employees'.
    Mapea el esquema del archivo hired_employees.csv.
    
    Establecemos 'ondelete="SET NULL"' en las llaves foráneas para mantener resiliencia en la persistencia.
    Sin embargo, la integridad referencial fuerte de negocio se validará antes de la inserción en la Fase 2.
    """
    __tablename__ = "hired_employees"

    id = Column(Integer, primary_key=True, index=True, nullable=False)
    name = Column(String, nullable=False)
    datetime = Column(String, nullable=False)  # El dataset almacena fechas como cadenas ISO 8601
    
    # Definición explícita de claves foráneas con restricciones integradas
    department_id = Column(
        Integer, 
        ForeignKey("departments.id", ondelete="SET NULL"), 
        nullable=True
    )
    job_id = Column(
        Integer, 
        ForeignKey("jobs.id", ondelete="SET NULL"), 
        nullable=True
    )

    # Propiedades de relación para carga y navegación interna del ORM
    department = relationship("Department")
    job = relationship("Job")

    def __repr__(self) -> str:
        return (
            f"<HiredEmployee(id={self.id}, name='{self.name}', datetime='{self.datetime}', "
            f"department_id={self.department_id}, job_id={self.job_id})>"
        )