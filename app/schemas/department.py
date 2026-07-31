from pydantic import BaseModel, Field

class DepartmentCreateSchema(BaseModel):
    """
    Esquema de validación estricta para la creación de un departamento.
    Garantiza que ningún campo requerido viaje vacío o con tipos incompatibles.
    """
    id: int = Field(..., gt=0, description="ID único y positivo del departamento")
    department: str = Field(..., min_length=1, description="Nombre del departamento, no vacío")

class DepartmentSchema(DepartmentCreateSchema):
    """
    Esquema representativo de salida u operaciones internas del dominio.
    """
    pass