import os
import csv
import json
import logging
from datetime import datetime, timezone
from typing import Set, List, Dict, Any, Optional
from sqlalchemy.orm import Session
from sqlalchemy import insert

from app.models.department import Department
from app.models.job import Job
from app.models.employee import HiredEmployee

# Configuración del logger local del servicio de migración
logger = logging.getLogger("app.services.migration")
logging.basicConfig(level=logging.INFO)

# Configuración de rutas dentro de los volúmenes del contenedor Docker
DATA_DIR = "/app/data"
LOG_FILE_PATH = "/app/logs/invalid_records.log"


def safe_int(val: str) -> Optional[int]:
    """
    Parsea de manera segura un valor de tipo cadena a entero.
    Retorna None si la cadena está vacía o tiene un formato no numérico.
    """
    if not val:
        return None
    try:
        return int(val.strip())
    except (ValueError, TypeError):
        return None


def is_valid_iso_datetime(dt_str: str) -> bool:
    """
    Valida estrictamente si una cadena cumple con el formato estándar ISO 8601.
    Ejemplo válido: '2021-07-27T16:02:08Z'
    """
    if not dt_str:
        return False
    try:
        # En Python 3.11+, fromisoformat soporta la nomenclatura 'Z' de UTC nativamente
        datetime.fromisoformat(dt_str.strip())
        return True
    except ValueError:
        return False


def log_invalid_record(table_name: str, row_id: Optional[str], raw_row: List[str], reason: str) -> None:
    """
    Escribe inmediatamente un log estructurado en formato JSON Lines (NDJSON)
    para registrar el registro corrupto detectado.
    """
    # Asegura que la carpeta de logs exista en el volumen montado
    os.makedirs(os.path.dirname(LOG_FILE_PATH), exist_ok=True)
    
    log_entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "table": table_name,
        "row_id": row_id,
        "raw_row": raw_row,
        "reason": reason
    }
    
    try:
        with open(LOG_FILE_PATH, "a", encoding="utf-8") as log_file:
            log_file.write(json.dumps(log_entry, ensure_ascii=False) + "\n")
    except Exception as exc:
        logger.error(f"Fallo crítico al intentar escribir en el archivo de log: {exc}")


def migrate_departments(db: Session, file_path: str, stats: Dict[str, Any]) -> Set[int]:
    """
    Migra el archivo departments.csv a la base de datos de manera resiliente.
    Retorna el set actualizado de IDs de departamentos existentes.
    """
    existing_dept_ids: Set[int] = set(row[0] for row in db.query(Department.id).all())
    
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"El archivo histórico de departamentos no existe en la ruta: {file_path}")

    batch_list: List[Dict[str, Any]] = []

    with open(file_path, "r", encoding="utf-8") as f:
        # El dataset del reto típicamente no contiene cabeceras; se procesa de forma posicional
        reader = csv.reader(f)
        for row in reader:
            stats["departments"]["processed"] += 1
            
            # Validación de presencia de campos (id, department)
            if len(row) < 2 or not row[0].strip() or not row[1].strip():
                log_invalid_record("departments", None, row, "Campos requeridos faltantes o vacíos")
                stats["departments"]["failed"] += 1
                continue
            
            dept_id = safe_int(row[0])
            if dept_id is None:
                log_invalid_record("departments", None, row, "ID con formato entero inválido")
                stats["departments"]["failed"] += 1
                continue
            
            # Prevención de colisión de PKs duplicadas en la carga histórica
            if dept_id in existing_dept_ids:
                log_invalid_record("departments", str(dept_id), row, "ID de departamento ya existe (PK duplicada)")
                stats["departments"]["failed"] += 1
                continue

            # Registro válido listo para el lote
            dept_name = row[1].strip()
            batch_list.append({"id": dept_id, "department": dept_name})
            existing_dept_ids.add(dept_id)

            # Inserción masiva optimizada cada 1000 registros (Bulk Insertion)
            if len(batch_list) >= 1000:
                db.execute(insert(Department), batch_list)
                stats["departments"]["inserted"] += len(batch_list)
                batch_list.clear()

        # Insertar registros sobrantes
        if batch_list:
            db.execute(insert(Department), batch_list)
            stats["departments"]["inserted"] += len(batch_list)

    return existing_dept_ids


def migrate_jobs(db: Session, file_path: str, stats: Dict[str, Any]) -> Set[int]:
    """
    Migra el archivo jobs.csv a la base de datos de manera resiliente.
    Retorna el set actualizado de IDs de puestos de trabajo existentes.
    """
    existing_job_ids: Set[int] = set(row[0] for row in db.query(Job.id).all())

    if not os.path.exists(file_path):
        raise FileNotFoundError(f"El archivo histórico de puestos de trabajo no existe en la ruta: {file_path}")

    batch_list: List[Dict[str, Any]] = []

    with open(file_path, "r", encoding="utf-8") as f:
        reader = csv.reader(f)
        for row in reader:
            stats["jobs"]["processed"] += 1
            
            # Validación de presencia de campos (id, job)
            if len(row) < 2 or not row[0].strip() or not row[1].strip():
                log_invalid_record("jobs", None, row, "Campos requeridos faltantes o vacíos")
                stats["jobs"]["failed"] += 1
                continue
            
            job_id = safe_int(row[0])
            if job_id is None:
                log_invalid_record("jobs", None, row, "ID con formato entero inválido")
                stats["jobs"]["failed"] += 1
                continue
            
            # Prevención de duplicados de PK
            if job_id in existing_job_ids:
                log_invalid_record("jobs", str(job_id), row, "ID de puesto de trabajo ya existe (PK duplicada)")
                stats["jobs"]["failed"] += 1
                continue

            job_name = row[1].strip()
            batch_list.append({"id": job_id, "job": job_name})
            existing_job_ids.add(job_id)

            if len(batch_list) >= 1000:
                db.execute(insert(Job), batch_list)
                stats["jobs"]["inserted"] += len(batch_list)
                batch_list.clear()

        if batch_list:
            db.execute(insert(Job), batch_list)
            stats["jobs"]["inserted"] += len(batch_list)

    return existing_job_ids


def migrate_hired_employees(
    db: Session, 
    file_path: str, 
    existing_dept_ids: Set[int], 
    existing_job_ids: Set[int], 
    stats: Dict[str, Any]
) -> None:
    """
    Migra el archivo hired_employees.csv. Valida activamente las reglas
    de integridad referencial contra los sets in-memory provistos de departamentos y puestos de trabajo.
    """
    existing_employee_ids: Set[int] = set(row[0] for row in db.query(HiredEmployee.id).all())

    if not os.path.exists(file_path):
        raise FileNotFoundError(f"El archivo histórico de empleados contratados no existe en la ruta: {file_path}")

    batch_list: List[Dict[str, Any]] = []

    with open(file_path, "r", encoding="utf-8") as f:
        reader = csv.reader(f)
        for row in reader:
            stats["employees"]["processed"] += 1
            
            # Validación de estructura del registro (id, name, datetime, department_id, job_id)
            if len(row) < 5 or any(not field.strip() for field in row):
                log_invalid_record("hired_employees", None, row, "Campos obligatorios faltantes o vacíos")
                stats["employees"]["failed"] += 1
                continue
            
            emp_id = safe_int(row[0])
            if emp_id is None:
                log_invalid_record("hired_employees", None, row, "ID de empleado con formato entero inválido")
                stats["employees"]["failed"] += 1
                continue
            
            # Evitar colisión de PKs duplicadas
            if emp_id in existing_employee_ids:
                log_invalid_record("hired_employees", str(emp_id), row, "ID de empleado ya existe (PK duplicada)")
                stats["employees"]["failed"] += 1
                continue

            name = row[1].strip()
            datetime_str = row[2].strip()
            
            # Validación estricta de formato de fecha ISO 8601
            if not is_valid_iso_datetime(datetime_str):
                log_invalid_record("hired_employees", str(emp_id), row, f"Formato de fecha no ISO 8601: '{datetime_str}'")
                stats["employees"]["failed"] += 1
                continue

            dept_id = safe_int(row[3])
            # INTEGRIDAD REFERENCIAL ACTIVA IN-MEMORY O(1)
            if dept_id is None or dept_id not in existing_dept_ids:
                log_invalid_record(
                    "hired_employees", 
                    str(emp_id), 
                    row, 
                    f"Fallo de Integridad Referencial: El departamento '{row[3]}' no existe en la base de datos"
                )
                stats["employees"]["failed"] += 1
                continue

            job_id = safe_int(row[4])
            # INTEGRIDAD REFERENCIAL ACTIVA IN-MEMORY O(1)
            if job_id is None or job_id not in existing_job_ids:
                log_invalid_record(
                    "hired_employees", 
                    str(emp_id), 
                    row, 
                    f"Fallo de Integridad Referencial: El puesto de trabajo '{row[4]}' no existe en la base de datos"
                )
                stats["employees"]["failed"] += 1
                continue

            # Fila impecable y aprobada para persistencia
            batch_list.append({
                "id": emp_id,
                "name": name,
                "datetime": datetime_str,
                "department_id": dept_id,
                "job_id": job_id
            })
            existing_employee_ids.add(emp_id)

            if len(batch_list) >= 1000:
                db.execute(insert(HiredEmployee), batch_list)
                stats["employees"]["inserted"] += len(batch_list)
                batch_list.clear()

        if batch_list:
            db.execute(insert(HiredEmployee), batch_list)
            stats["employees"]["inserted"] += len(batch_list)


def execute_historical_migration(
    db: Session, 
    do_migrate_depts: bool, 
    do_migrate_jobs: bool, 
    do_migrate_employees: bool
) -> Dict[str, Any]:
    """
    Orquesta el flujo secuencial y transaccional de migración de datos históricos.
    Mantiene la consistencia ACID mediante el aislamiento y manejo explícito de rollbacks.
    """
    stats = {
        "departments": {"processed": 0, "inserted": 0, "failed": 0},
        "jobs": {"processed": 0, "inserted": 0, "failed": 0},
        "employees": {"processed": 0, "inserted": 0, "failed": 0}
    }

    # Definición de rutas físicas absolutas
    dept_file = os.path.join(DATA_DIR, "departments.csv")
    job_file = os.path.join(DATA_DIR, "jobs.csv")
    emp_file = os.path.join(DATA_DIR, "hired_employees.csv")

    try:
        # FASE 2.1: Migrar Departamentos
        if do_migrate_depts:
            logger.info("Iniciando migración de departamentos...")
            existing_depts = migrate_departments(db, dept_file, stats)
        else:
            # Si no se selecciona migrar, cargamos de igual forma los IDs existentes para validar la integridad del negocio
            existing_depts = set(row[0] for row in db.query(Department.id).all())

        # FASE 2.2: Migrar Trabajos (Jobs)
        if do_migrate_jobs:
            logger.info("Iniciando migración de puestos de trabajo...")
            existing_jobs = migrate_jobs(db, job_file, stats)
        else:
            existing_jobs = set(row[0] for row in db.query(Job.id).all())

        # FASE 2.3: Migrar Empleados
        if do_migrate_employees:
            logger.info("Iniciando migración de empleados contratados con integridad referencial activa...")
            migrate_hired_employees(db, emp_file, existing_depts, existing_jobs, stats)

        # Confirmación definitiva de la transacción si todas las etapas fueron exitosas
        db.commit()
        logger.info("Migración histórica completada con éxito.")
        return stats

    except FileNotFoundError as fnf_exc:
        db.rollback()
        logger.error(f"Fallo de migración por archivo faltante: {fnf_exc}")
        raise fnf_exc
    except Exception as exc:
        db.rollback()
        logger.error(f"Fallo crítico inesperado durante la migración histórica: {exc}")
        raise exc