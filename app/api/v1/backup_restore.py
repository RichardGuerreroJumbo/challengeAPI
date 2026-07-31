import logging
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.api.deps import verify_api_key
from app.services.backup_restore import execute_backup, execute_restore

logger = logging.getLogger("app.api.v1.backup_restore")

router = APIRouter(
    prefix="/system",
    tags=["Backup & Restore (AVRO)"]
)

@router.post(
    "/backup/{table_name}",
    status_code=status.HTTP_200_OK,
    summary="Generar respaldo físico estructurado en Apache AVRO"
)
def backup_table(
    table_name: str,
    db: Session = Depends(get_db),
    _api_key: str = Depends(verify_api_key)
):
    try:
        file_path = execute_backup(db, table_name)
        return {
            "status": "success",
            "table_name": table_name,
            "backup_file": file_path,
            "message": f"Respaldo binario generado exitosamente."
        }
    except ValueError as val_err:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(val_err))
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Fallo del servidor de backups al compilar el archivo AVRO: {str(exc)}"
        )

@router.post(
    "/restore/{table_name}",
    status_code=status.HTTP_200_OK,
    summary="Restaurar una tabla vaciando la base de datos e inyectando AVRO"
)
def restore_table(
    table_name: str,
    db: Session = Depends(get_db),
    _api_key: str = Depends(verify_api_key)
):
    try:
        records_restored = execute_restore(db, table_name)
        return {
            "status": "success",
            "table_name": table_name,
            "records_restored": records_restored,
            "message": "La base de datos fue truncada y reconstruida exitosamente."
        }
    except ValueError as val_err:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(val_err))
    except FileNotFoundError as fnf:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(fnf))
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Fallo del motor relacional durante el truncado y restauración: {str(exc)}"
        )