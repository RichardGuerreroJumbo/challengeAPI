# app/models/__init__.py

from app.models.department import Department
from app.models.job import Job
from app.models.employee import HiredEmployee  # Asegúrate de usar el nombre de clase correcto

# Esto permite mapear de forma transparente las importaciones estructuradas
__all__ = ["Department", "Job", "HiredEmployee"]