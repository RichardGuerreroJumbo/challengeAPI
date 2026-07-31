import logging
from fastapi import FastAPI
from app.database import Base, engine

# Importación de controladores independientes
from app.api.v1.departments import router as departments_router
from app.api.v1.jobs import router as jobs_router
from app.api.v1.employees import router as employees_router
from app.api.v1.backup_restore import router as backup_restore_router
from app.api.v1.analytics import router as analytics_router
from app.api.v1.admin import router as admin_router
from app.models.department import Department
from app.models.job import Job
from app.models.employee import HiredEmployee

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("app.main")

app = FastAPI(
    title="Globant Data Engineering Challenge API",
    description="Microservicio transaccional para la carga ágil, validación in-memory, respaldo en Apache AVRO y analítica avanzada.",
    version="1.2.0"
)

# Registro central de enrutadores versionados
app.include_router(departments_router, prefix="/api/v1")
app.include_router(jobs_router, prefix="/api/v1")
app.include_router(employees_router, prefix="/api/v1")
app.include_router(backup_restore_router, prefix="/api/v1")
app.include_router(analytics_router, prefix="/api/v1")
app.include_router(admin_router, prefix="/api/v1")

@app.on_event("startup")
def startup_db_client() -> None:
    try:
        logger.info("Verificando existencia e integridad de la base de datos...")
        Base.metadata.create_all(bind=engine)
        logger.info("Tablas inicializadas y listas para operar.")
    except Exception as exc:
        logger.critical(f"Error fatal durante el startup de la base de datos: {exc}")
        raise exc

@app.get("/", tags=["Health"])
def health_check() -> dict:
    return {
        "status": "online",
        "service": "Globant API Core",
        "version": "1.2.0"
    }