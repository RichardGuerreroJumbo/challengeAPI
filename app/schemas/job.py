from pydantic import BaseModel, Field

class JobCreateSchema(BaseModel):
    """
    Esquema de validación estricta para la creación de un puesto de trabajo.
    """
    id: int = Field(..., gt=0, description="ID único y positivo del puesto de trabajo")
    job: str = Field(..., min_length=1, description="Nombre del puesto de trabajo, no vacío")

class JobSchema(JobCreateSchema):
    """
    Esquema representativo de salida para respuestas de la API.
    """
    pass