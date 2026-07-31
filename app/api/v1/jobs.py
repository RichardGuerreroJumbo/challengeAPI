import logging
from typing import List, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import insert

from app.database import get_db
from app.api.deps import verify_api_key
from app.schemas.job import JobCreateSchema
from app.models.job import Job
from app.services.migration import log_invalid_record

logger = logging.getLogger("app.api.v1.jobs")

router = APIRouter(
    prefix="/jobs",
    tags=["Puestos de Trabajo"]
)

@router.post(
    "/",
    status_code=status.HTTP_201_CREATED,
    summary="Creación masiva de puestos de trabajo por lotes (Batch)",
    description="Acepta un lote de entre 1 y 1000 registros para inserción masiva. Identifica duplicados en memoria."
)
def create_jobs_batch(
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

    # Cacheamos las PKs
    existing_ids = set(row[0] for row in db.query(Job.id).all())
    valid_records: List[Dict[str, Any]] = []
    failed_count = 0

    for item in payload:
        try:
            # Validación estricta con Pydantic v2
            validated_data = JobCreateSchema.model_validate(item)
            job_id = validated_data.id

            if job_id in existing_ids:
                log_invalid_record(
                    table_name="jobs",
                    row_id=str(job_id),
                    raw_row=list(item.values()),
                    reason="El ID de puesto de trabajo ya existe (Fallo de PK única)"
                )
                failed_count += 1
                continue

            valid_records.append(validated_data.model_dump())
            existing_ids.add(job_id)

        except Exception as exc:
            row_id = str(item.get("id")) if item.get("id") else None
            log_invalid_record(
                table_name="jobs",
                row_id=row_id,
                raw_row=list(item.values()),
                reason=f"Fallo en validación de esquema: {str(exc)}"
            )
            failed_count += 1

    # Bulk insert
    if valid_records:
        try:
            db.execute(insert(Job), valid_records)
            db.commit()
        except Exception as db_exc:
            db.rollback()
            logger.error(f"Fallo en persistencia del lote de puestos de trabajo: {db_exc}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Error crítico al insertar el lote en la base de datos relacional."
            )

    return {
        "inserted": len(valid_records),
        "failed": failed_count
    }