# Data Engineering Challenge 

Este proyecto implementa una solución para la ingesta y persistencia relacional transaccional, control  de calidad de datos, respaldos compactos en **Apache AVRO** y entrega de endpoints analíticos.

---

## 1. Arquitectura del Sistema

La solución está diseñada bajo principios de Clean Architecture , desacoplando completamente la capa de controladores web, la capa de lógica de negocio y esquemas, y la capa relacional y de persistencia:

+-----------------------------+
                  |     Cliente HTTP / BI       |
                  +--------------+--------------+
                                 | (API Key via Headers)
                                 ▼
                  +-----------------------------+
                  |   FastAPI App (main.py)     |
                  +--------------+--------------+
                                 |
     +---------------------------+---------------------------+
     |                           |                           |
     ▼                           ▼                           ▼
+-----------------+         +-----------------+         +-----------------+
|   Analytics     |         | Transaccional   |         | Backup & Restore|
|  (SQL Optimo)   |         | (Pydantic v2)   |         |  (Apache AVRO)  |
+--------+--------+         +--------+--------+         +--------+--------+
|                           |                           |
| (Agregación SQL)          | (Split & Bulk)            | (fastavro)
▼                           ▼                           ▼
+--------+---------------------------+---------------------------+--------+
|                      PostgreSQL Database (Engine)                       |
+------------------------------------+------------------------------------+
|
▼
+------------+------------+
|      Docker Volumes     |
|      /app/backups/      |
|       /app/logs/        |
+-------------------------+

### Justificación de Stack Tecnológico:
- **FastAPI**: Elegido por su velocidad asíncrona nativa, integración perfecta con tipado estricto.
- **Pydantic v2**: Motor de validación capaz de procesar de miles de registros en memoria por segundo de manera eficiente.
- **Apache AVRO**: Formato binario con el que mantenemos esquemas rígidos e inmutables.
- Docker con WSL2 / Linux proporciona aislamiento absoluto de dependencias de sistema.
---

## 🐳 2. Despliegue en un Solo Comando

Ejecute la construcción automatizada de los servicios de base de datos relacional y servidor web con el siguiente comando:

```bash
docker-compose up --build -d

## 3. Inicialización de Datos Históricos (Fase 2)
Antes de realizar transacciones, debe poblar la base de datos inicial con los archivos CSV históricos provistos en el reto. Para ello, envíe la siguiente solicitud administrativa:

Bash
curl -X POST http://localhost:8000/api/v1/admin/migrate \
  -H "Content-Type: application/json" \
  -H "X-API-KEY: tu_super_secreta_api_key_de_produccion"



## 4. Guía de Uso del Sistema (Ejemplos con cURL)
A. Ingesta de Datos en Lote (Batch Ingestion - 1 a 1000 registros)
Para enviar un lote transaccional de nuevos empleados, ejecute:

Bash
curl -X POST http://localhost:8000/api/v1/employees/ \
  -H "Content-Type: application/json" \
  -H "X-API-KEY: tu_super_secreta_api_key_de_produccion" \
  -d '[
    {"id": 5001, "name": "Ada Lovelace", "datetime": "2021-04-15T10:00:00Z", "department_id": 1, "job_id": 1},
    {"id": 5002, "name": "Alan Turing", "datetime": "Fecha-Invalida-No-ISO", "department_id": 1, "job_id": 1}
  ]'
Respuesta esperada (201 Created):

JSON
{"inserted": 1, "failed": 1}
(El registro correcto 5001 fue insertado, el 5002 se descartó por fecha inválida y se registró en /app/logs/invalid_records.log sin alterar el flujo de la API).

B. Ejecución de Backups Físicos en Apache AVRO
Para respaldar completamente la tabla de empleados activos de forma binaria:

Bash
curl -X POST http://localhost:8000/api/v1/system/backup/hired_employees \
  -H "X-API-KEY: tu_super_secreta_api_key_de_produccion"
Respuesta:

JSON
{
  "status": "success",
  "table_name": "hired_employees",
  "backup_file": "/app/backups/hired_employees.avro",
  "message": "Respaldo binario generado exitosamente."
}
C. Restauración Total (Restore) desde AVRO
Vacíe y repueble la tabla original manteniendo consistencia relacional e identidades intactas en un solo paso:

Bash
curl -X POST http://localhost:8000/api/v1/system/restore/hired_employees \
  -H "X-API-KEY: tu_super_secreta_api_key_de_produccion"
Respuesta:

JSON
{
  "status": "success",
  "table_name": "hired_employees",
  "records_restored": 5001,
  "message": "La base de datos fue truncada y reconstruida exitosamente."
}
D. Endpoints Analíticos (Challenge #2)
1. Contrataciones por Trimestre en 2021:
Bash
curl -X GET http://localhost:8000/api/v1/analytics/hired-by-quarter \
  -H "X-API-KEY: tu_super_secreta_api_key_de_produccion"
Formato de Respuesta:

JSON
[
  {
    "department": "Accounting",
    "job": "Software Engineer",
    "q1": 2,
    "q2": 5,
    "q3": 3,
    "q4": 4
  }
]
2. Departamentos sobre la media de contrataciones en 2021:
Bash
curl -X GET http://localhost:8000/api/v1/analytics/above-average-hiring \
  -H "X-API-KEY: tu_super_secreta_api_key_de_produccion"
Formato de Respuesta:

JSON
[
  {
    "id": 5,
    "department": "Engineering",
    "hired": 120
  }
]
