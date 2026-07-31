from pydantic import BaseModel, Field, field_validator
from typing import Optional
from datetime import datetime

class EmployeeCreateSchema(BaseModel):
    """
    Esquema de validación estricta para empleados.
    Fuerza el cumplimiento de formatos de fecha ISO 8601 e integridad de tipos.
    """
    id: int = Field(..., gt=0, description="ID único y positivo del empleado")
    name: str = Field(..., min_length=1, description="Nombre completo del empleado")
    datetime: str = Field(..., description="Fecha de contratación en formato ISO 8601 (ej. '2021-07-27T16:02:08Z')")
    department_id: Optional[int] = Field(None, gt=0, description="ID de departamento opcional pero positivo")
    job_id: Optional[int] = Field(None, gt=0, description="ID de puesto de trabajo opcional pero positivo")

    @field_validator('datetime')
    @classmethod
    def validate_iso_datetime(cls, v: str) -> str:
        """
        Validador personalizado que analiza la cadena datetime.
        Reemplaza la nomenclatura UTC 'Z' para compatibilidad nativa en Python 3.11+.
        """
        clean_val = v.strip()
        try:
            # Validamos transformándolo a un objeto datetime nativo de forma segura
            datetime.fromisoformat(clean_val.replace('Z', '+00:00'))
        except ValueError:
            raise ValueError(
                "La fecha provista no tiene un formato ISO 8601 válido (ej. '2021-07-27T16:02:08Z')"
            )
        return clean_val

class EmployeeSchema(EmployeeCreateSchema):
    """
    Esquema para operaciones de lectura del dominio de empleados.
    """
    pass