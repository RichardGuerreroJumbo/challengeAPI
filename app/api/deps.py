from fastapi import Header, HTTPException, status
from app.config import settings

def verify_api_key(x_api_key: str = Header(..., description="API Key de seguridad provista por el administrador")) -> str:
    """
    Dependencia de FastAPI para verificar la autenticidad de la cabecera 'X-API-KEY'.
    Lanza una excepción HTTP 401 si no coincide con la llave del entorno.
    """
    if x_api_key != settings.API_KEY_SECRET:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Error de autenticación: El 'X-API-KEY' provisto no es válido o está ausente."
        )
    return x_api_key