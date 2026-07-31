import logging
from typing import Generator
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker, Session
from sqlalchemy.exc import OperationalError
from app.config import settings

# Configuración del logger del módulo de persistencia
logger = logging.getLogger("app.database")
logging.basicConfig(level=logging.INFO)

# Configuración robusta de SQLAlchemy Engine:
# - pool_size=20: Permite mantener hasta 20 conexiones persistentes listas en memoria.
# - max_overflow=10: Permite abrir hasta 10 conexiones adicionales temporales bajo ráfagas intensivas de peticiones.
# - pool_pre_ping=True: Verifica proactivamente si la conexión sigue viva antes de dársela a la API.
try:
    engine = create_engine(
        settings.database_url,
        pool_size=20,
        max_overflow=10,
        pool_pre_ping=True,
        echo=False
    )
    # Validamos la conexión física inmediatamente en el startup de la infraestructura
    with engine.connect() as connection:
        logger.info("Establecida exitosamente la conexión inicial al motor de base de datos PostgreSQL.")
except OperationalError as exc:
    logger.critical(
        f"ERROR DE INFRAESTRUCTURA: No se pudo establecer conexión inicial con la base de datos PostgreSQL. "
        f"Detalle técnico del error: {exc}"
    )
    raise exc

# Configuración del generador de sesiones transaccionales de SQLAlchemy
# autocommit=False obliga al uso explícito de session.commit() garantizando la consistencia ácida (ACID)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Base declarativa que heredarán nuestros modelos de datos de SQLAlchemy
Base = declarative_base()

def get_db() -> Generator[Session, None, None]:
    """
    Dependencia inyectable de FastAPI para manejar el ciclo de vida de cada sesión de base de datos.
    Asegura que cada solicitud API abra una sesión dedicada y se cierre al completar de forma segura.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()