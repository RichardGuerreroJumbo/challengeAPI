import os
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    """
    Clase contenedora de la configuración de la aplicación.
    Utiliza Pydantic Settings para cargar variables de entorno automáticamente.
    """
    # Configuración de base de datos
    DB_USER: str = "postgres"
    DB_PASSWORD: str = "securepassword123"
    DB_HOST: str = "localhost"
    DB_PORT: int = 5432
    DB_NAME: str = "globant_db"
    
    # Llave secreta para validación básica de API Key
    API_KEY_SECRET: str = "supersecretapikey123"

    @property
    def database_url(self) -> str:
        """
        Genera la URL de conexión nativa de SQLAlchemy para el controlador PostgreSQL.
        """
        return f"postgresql://{self.DB_USER}:{self.DB_PASSWORD}@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"

    # Cargar desde archivo local .env opcional si está presente
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

# Instanciamos la configuración como Singleton
settings = Settings()