import logging
from typing import List, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import insert

from app.database import get_db
from app.api.deps import verify_api_key
from app.schemas.employee import EmployeeCreateSchema
from app.models.employee import HiredEmployee
from app.models.department import Department
from app.models.job import Job
from app.services.migration import log_invalid_record

logger = logging.getLogger("app.api.v1.employees")

router = APIRouter(
    prefix="/employees",
    tags=["Empleados"]
)

@router.post(
    "/",
    status_code=status.HTTP_201_CREATED,
    summary="Creación masiva de empleados por lotes (Batch)",
    description="Inserta hasta 1000 empleados validando integridad referencial en tiempo constante O(1) con sets in-memory."
)
def create_employees_batch(
    payload: List[Dict[str, Any]],
    db: Session = Depends(get_db),
    _api_key: str = Depends(verify_api_key)
):
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, 
            detail="El lote de inserción no puede estar vacío."
        )
    if len(payload) > 1000:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, 
            detail="El tamaño del lote excede el límite permitido de 1000 registros."
        )

    # Estrategia de baja latencia: recuperamos llaves en sets in-memory O(1)
    existing_employee_ids = set(row[0] for row in db.query(HiredEmployee.id).all())
    existing_dept_ids = set(row[0] for row in db.query(Department.id).all())
    existing_job_ids = set(row[0] for row in db.query(Job.id).all())

    valid_records: List[Dict[str, Any]] = []
    failed_count = 0

    for item in payload:
        try:
            # Validación estricta con Pydantic v2
            validated_data = EmployeeCreateSchema.model_validate(item)
            emp_id = validated_data.id

            # Validar PK Única
            if emp_id in existing_employee_ids:
                log_invalid_record(
                    table_name="hired_employees",
                    row_id=str(emp_id),
                    raw_row=list(item.values()),
                    reason="El ID de empleado ya existe (Fallo de PK única)"
                )
                failed_count += 1
                continue

            # Integridad de FK de departamento
            dept_id = validated_data.department_id
            if dept_id is not None and dept_id not in existing_dept_ids:
                log_invalid_record(
                    table_name="hired_employees",
                    row_id=str(emp_id),
                    raw_row=list(item.values()),
                    reason=f"Fallo de Integridad: El id de departamento {dept_id} no existe."
                )
                failed_count += 1
                continue

            # Integridad de FK de puesto de trabajo
            job_id = validated_data.job_id
            if job_id is not None and job_id not in existing_job_ids:
                log_invalid_record(
                    table_name="hired_employees",
                    row_id=str(emp_id),
                    raw_row=list(item.values()),
                    reason=f"Fallo de Integridad: El id de trabajo {job_id} no existe."
                )
                failed_count += 1
                continue

            # Registro válido y aprobado
            valid_records.append(validated_data.model_dump())
            existing_employee_ids.add(emp_id)

        except Exception as exc:
            row_id = str(item.get("id")) if item.get("id") else None
            log_invalid_record(
                table_name="hired_employees",
                row_id=row_id,
                raw_row=list(item.values()),
                reason=f"Fallo en validación de esquema o fecha: {str(exc)}"
            )
            failed_count += 1

    # Bulk Insert
    if valid_records:
        try:
            db.execute(insert(HiredEmployee), valid_records)
            db.commit()
        except Exception as db_exc:
            db.rollback()
            logger.error(f"Fallo en persistencia del lote de empleados: {db_exc}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Error crítico al insertar el lote en la base de datos relacional."
            )

    return {
        "inserted": len(valid_records),
        "failed": failed_count
    }