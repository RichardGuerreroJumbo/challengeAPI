import os
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base, get_db
from app.main import app
from app.api.deps import verify_api_key

# Usamos SQLite en memoria para tests aislados, autocontenidos y veloces
SQLALCHEMY_DATABASE_URL = "sqlite:///:memory:"

engine = create_engine(
    SQLALCHEMY_DATABASE_URL, 
    connect_args={"check_same_thread": False}
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

@pytest.fixture(scope="function", autouse=True)
def setup_directories():
    """
    Garantiza la existencia física de los directorios de logs y backups 
    tanto dentro de contenedores Docker como en entornos locales multiplataforma.
    """
    for path in ["/app/logs", "/app/backups", "app/logs", "app/backups"]:
        try:
            os.makedirs(path, exist_ok=True)
        except Exception:
            pass

@pytest.fixture(scope="function")
def db_session():
    """
    Construye de forma limpia el esquema relacional en memoria al inicio de cada prueba
    y destruye las tablas al finalizar para evitar la contaminación cruzada de datos.
    """
    Base.metadata.create_all(bind=engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)

@pytest.fixture(scope="function")
def client(db_session):
    """
    Sobrescribe las dependencias globales de FastAPI (Base de datos y API Key)
    inyectando la sesión de pruebas relacionales y mockeando la seguridad de la API Key.
    """
    def _get_test_db():
        try:
            yield db_session
        finally:
            pass
            
    # Mock de la API Key para simplificar y asegurar las llamadas de pruebas unitarias
    def _bypass_api_key():
        return "authorized-test-token"

    app.dependency_overrides[get_db] = _get_test_db
    app.dependency_overrides[verify_api_key] = _bypass_api_key
    
    yield TestClient(app)
    
    app.dependency_overrides.clear()