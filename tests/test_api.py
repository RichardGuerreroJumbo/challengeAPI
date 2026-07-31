import os
import json
from app.models.department import Department
from app.models.job import Job
from app.models.employee import HiredEmployee

def test_batch_ingestion_success(client, db_session):
    """
    Verifica que un lote sano de departamentos de hasta 1000 registros
    se inserte de forma limpia e incremental y retorne HTTP 201.
    """
    payload = [
        {"id": 101, "department": "Soporte de IT"},
        {"id": 102, "department": "Seguridad Informática"}
    ]
    response = client.post("/api/v1/departments/", json=payload)
    
    assert response.status_code == 201
    data = response.json()
    assert data["inserted"] == 2
    assert data["failed"] == 0

    # Comprobación de persistencia relacional
    inserted_records = db_session.query(Department).all()
    assert len(inserted_records) == 2


def test_batch_ingestion_partial_failure_logs_errors(client, db_session):
    """
    Verifica la regla de calidad y resiliencia corporativa:
    Si un lote de 5 empleados tiene 3 sanos y 2 corruptos (ej. falla de FK),
    los 3 sanos SÍ se guardan y los 2 corruptos se omiten y escriben en el log.
    """
    # 1. Pre-poblamos un departamento y un puesto válido en la base de datos
    db_session.add(Department(id=1, department="Tecnología"))
    db_session.add(Job(id=1, job="Data Engineer"))
    db_session.commit()

    # 2. Generamos el lote híbrido de empleados (5 registros)
    payload = [
        # Registros válidos (3)
        {"id": 1, "name": "Douglas C.", "datetime": "2021-03-15T10:00:00Z", "department_id": 1, "job_id": 1},
        {"id": 2, "name": "Alan T.", "datetime": "2021-06-18T14:30:00Z", "department_id": 1, "job_id": 1},
        {"id": 3, "name": "Ada L.", "datetime": "2021-09-22T09:15:00Z", "department_id": 1, "job_id": 1},
        
        # Registro corrupto por fecha inválida (1)
        {"id": 4, "name": "Grace H.", "datetime": "Fecha-Mala-No-ISO", "department_id": 1, "job_id": 1},
        
        # Registro corrupto por violación de Integridad Referencial FK inexistente (1)
        {"id": 5, "name": "Claude S.", "datetime": "2021-12-05T11:00:00Z", "department_id": 999, "job_id": 1}
    ]

    response = client.post("/api/v1/employees/", json=payload)
    
    assert response.status_code == 201
    data = response.json()
    # Se deben haber procesado los 3 correctos y fallado los 2 anómalos
    assert data["inserted"] == 3
    assert data["failed"] == 2

    # El almacenamiento en base de datos debe reflejar únicamente los correctos
    employees_in_db = db_session.query(HiredEmployee).all()
    assert len(employees_in_db) == 3
    stored_ids = [e.id for e in employees_in_db]
    assert 1 in stored_ids
    assert 4 not in stored_ids

    # El log físico de anomalías debió crearse y contener los errores estructurados
    log_file_path = "/app/logs/invalid_records.log"
    if not os.path.exists(log_file_path):
        log_file_path = "app/logs/invalid_records.log" # Fallback local
        
    assert os.path.exists(log_file_path)
    with open(log_file_path, "r") as f:
        log_lines = f.readlines()
        assert len(log_lines) >= 2


def test_backup_restore_avro_flow(client, db_session):
    """
    Ejecuta el ciclo de vida completo de Backup & Restore basado en Apache AVRO:
    Ingesta -> Backup AVRO -> Truncado manual -> Restore AVRO -> Validación de integridad de datos.
    """
    # 1. Poblamos datos iniciales de departamentos
    payload = [
        {"id": 50, "department": "Finanzas"},
        {"id": 60, "department": "Recursos Humanos"}
    ]
    client.post("/api/v1/departments/", json=payload)

    # 2. Invocamos endpoint de backup
    backup_resp = client.post("/api/v1/system/backup/departments")
    assert backup_resp.status_code == 200
    assert "backup_file" in backup_resp.json()

    # 3. Vaciamos las tablas para comprobar la posterior restauración
    db_session.query(Department).delete()
    db_session.commit()
    assert len(db_session.query(Department).all()) == 0

    # 4. Invocamos endpoint de restauración desde el AVRO serializado
    restore_resp = client.post("/api/v1/system/restore/departments")
    assert restore_resp.status_code == 200
    assert restore_resp.json()["records_restored"] == 2

    # 5. Comprobamos la integridad física original de los datos
    restored_departments = db_session.query(Department).order_by(Department.id).all()
    assert len(restored_departments) == 2
    assert restored_departments[0].id == 50
    assert restored_departments[0].department == "Finanzas"
    assert restored_departments[1].id == 60
    assert restored_departments[1].department == "Recursos Humanos"