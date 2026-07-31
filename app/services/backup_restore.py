import os
import logging
from fastavro import writer, parse_schema, reader
from sqlalchemy import text, insert
from sqlalchemy.orm import Session
from typing import Dict, Any, List

from app.models.department import Department
from app.models.job import Job
from app.models.employee import HiredEmployee

logger = logging.getLogger("app.services.backup_restore")
BACKUP_DIR = "/app/backups"

# Esquemas declarativos Apache AVRO inmutables
AVRO_SCHEMAS = {
    "departments": {
        "type": "record",
        "name": "Department",
        "namespace": "com.globant.challenge",
        "fields": [
            {"name": "id", "type": "int"},
            {"name": "department", "type": "string"}
        ]
    },
    "jobs": {
        "type": "record",
        "name": "Job",
        "namespace": "com.globant.challenge",
        "fields": [
            {"name": "id", "type": "int"},
            {"name": "job", "type": "string"}
        ]
    },
    "hired_employees": {
        "type": "record",
        "name": "HiredEmployee",
        "namespace": "com.globant.challenge",
        "fields": [
            {"name": "id", "type": "int"},
            {"name": "name", "type": "string"},
            {"name": "datetime", "type": "string"},
            {"name": "department_id", "type": ["null", "int"], "default": None},
            {"name": "job_id", "type": ["null", "int"], "default": None}
        ]
    }
}

MODEL_MAPPING = {
    "departments": Department,
    "jobs": Job,
    "hired_employees": HiredEmployee
}

def execute_backup(db: Session, table_name: str) -> str:
    """
    Serializa y escribe el contenido completo de una tabla de base de datos
    a un archivo binario estructurado bajo especificaciones de Apache AVRO.
    """
    if table_name not in MODEL_MAPPING:
        raise ValueError(f"La tabla '{table_name}' no es válida para la operación de respaldo.")

    model = MODEL_MAPPING[table_name]
    schema = parse_schema(AVRO_SCHEMAS[table_name])
    
    # Consultamos el total de los registros actuales
    records = db.query(model).all()
    
    # Mapeamos los registros de SQLAlchemy a estructuras limpias que coincidan con AVRO
    data_to_write: List[Dict[str, Any]] = []
    for r in records:
        if table_name == "departments":
            data_to_write.append({"id": r.id, "department": r.department})
        elif table_name == "jobs":
            data_to_write.append({"id": r.id, "job": r.job})
        elif table_name == "hired_employees":
            data_to_write.append({
                "id": r.id,
                "name": r.name,
                "datetime": r.datetime,
                "department_id": r.department_id,
                "job_id": r.job_id
            })

    # Aseguramos la existencia del directorio persistente
    os.makedirs(BACKUP_DIR, exist_ok=True)
    file_path = os.path.join(BACKUP_DIR, f"{table_name}.avro")

    # Escritura binaria protegida por fastavro
    with open(file_path, "wb") as out_file:
        writer(out_file, schema, data_to_write)

    logger.info(f"Respaldo de la tabla '{table_name}' generado exitosamente en: {file_path}")
    return file_path


def execute_restore(db: Session, table_name: str) -> int:
    """
    Lee un archivo binario AVRO, trunca la tabla destino relacional (PostgreSQL)
    e inyecta de forma masiva todos los registros del archivo preservando IDs intactos.
    """
    if table_name not in MODEL_MAPPING:
        raise ValueError(f"La tabla '{table_name}' no es válida para la operación de restauración.")

    file_path = os.path.join(BACKUP_DIR, f"{table_name}.avro")
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"No existe un respaldo físico AVRO para la tabla '{table_name}' en la ruta: {file_path}")

    model = MODEL_MAPPING[table_name]
    records_to_restore: List[Dict[str, Any]] = []

    # Deserialización binaria ultra-rápida desde el volumen físico
    with open(file_path, "rb") as in_file:
        avro_reader = reader(in_file)
        for record in avro_reader:
            records_to_restore.append(record)

    try:
        # Truncar tabla en cascada para limpiar dependencias relacionales
        db.execute(text(f"TRUNCATE TABLE {table_name} CASCADE;"))
        
        # Inserción masiva manteniendo identificadores de origen
        if records_to_restore:
            db.execute(insert(model), records_to_restore)
            
        db.commit()
        logger.info(f"Tabla '{table_name}' restaurada exitosamente con {len(records_to_restore)} registros.")
        return len(records_to_restore)

    except Exception as exc:
        db.rollback()
        logger.error(f"Fallo crítico e irreversible en el proceso de restore para '{table_name}': {exc}")
        raise exc