import os
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.api.deps import verify_api_key
from app.services.migration import execute_historical_migration

router = APIRouter(
    prefix="/admin",
    tags=["Administración & Migración"]
)

class MigrationRequest(BaseModel):
    """
    Esquema de entrada para decidir qué entidades procesar durante la migración histórica.
    """
    migrate_departments: bool = Field(
        default=True, 
        description="Indica si se debe procesar el archivo departments.csv"
    )
    migrate_jobs: bool = Field(
        default=True, 
        description="Indica si se debe procesar el archivo jobs.csv"
    )
    migrate_employees: bool = Field(
        default=True, 
        description="Indica si se debe procesar el archivo hired_employees.csv"
    )


@router.post(
    "/migrate", 
    status_code=status.HTTP_200_OK,
    summary="Migrar archivos CSV históricos a PostgreSQL",
    description="Busca y procesa secuencialmente los archivos CSV del volumen '/app/data' aplicando validación estricta in-memory."
)
def migrate_historical_data(
    payload: MigrationRequest,
    db: Session = Depends(get_db),
    _api_key: str = Depends(verify_api_key)  # Dependencia obligatoria de autenticación X-API-KEY
):
    try:
        # Ejecuta el motor de migración robusto pasándole la sesión de DB y los parámetros de control
        results = execute_historical_migration(
            db=db,
            do_migrate_depts=payload.migrate_departments,
            do_migrate_jobs=payload.migrate_jobs,
            do_migrate_employees=payload.migrate_employees
        )
        return {
            "status": "success",
            "message": "Migración y validación histórica de datos completada.",
            "metrics": results
        }
    except FileNotFoundError as fnf:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Error de origen de datos: {str(fnf)}"
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Fallo interno en el servidor de base de datos durante la ingesta masiva: {str(exc)}"
        )