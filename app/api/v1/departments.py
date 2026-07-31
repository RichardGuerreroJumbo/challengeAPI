import logging
from typing import List, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import insert

from app.database import get_db
from app.api.deps import verify_api_key
from app.schemas.department import DepartmentCreateSchema
from app.models.department import Department
from app.services.migration import log_invalid_record

logger = logging.getLogger("app.api.v1.departments")

router = APIRouter(
    prefix="/departments",
    tags=["Departamentos"]
)

@router.post(
    "/", 
    status_code=status.HTTP_201_CREATED,
    summary="Creación masiva de departamentos por lotes (Batch)",
    description="Acepta un lote de entre 1 y 1000 registros. Procesa los válidos de forma masiva y registra anomalías en los logs locales."
)
def create_departments_batch(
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

    # Cacheamos las llaves primarias en memoria para validación O(1) ultra rápida
    existing_ids = set(row[0] for row in db.query(Department.id).all())
    valid_records: List[Dict[str, Any]] = []
    failed_count = 0

    for item in payload:
        try:
            # Validación estricta con Pydantic v2
            validated_data = DepartmentCreateSchema.model_validate(item)
            dept_id = validated_data.id

            # Validación de clave primaria duplicada
            if dept_id in existing_ids:
                log_invalid_record(
                    table_name="departments",
                    row_id=str(dept_id),
                    raw_row=list(item.values()),
                    reason="El ID de departamento ya existe (Fallo de PK única)"
                )
                failed_count += 1
                continue

            valid_records.append(validated_data.model_dump())
            existing_ids.add(dept_id)

        except Exception as exc:
            row_id = str(item.get("id")) if item.get("id") else None
            log_invalid_record(
                table_name="departments",
                row_id=row_id,
                raw_row=list(item.values()),
                reason=f"Fallo en validación de esquema: {str(exc)}"
            )
            failed_count += 1

    # Inserción masiva optimizada por SQLAlchemy
    if valid_records:
        try:
            db.execute(insert(Department), valid_records)
            db.commit()
        except Exception as db_exc:
            db.rollback()
            logger.error(f"Fallo en persistencia del lote de departamentos: {db_exc}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Error crítico al insertar el lote en la base de datos relacional."
            )

    return {
        "inserted": len(valid_records),
        "failed": failed_count
    }