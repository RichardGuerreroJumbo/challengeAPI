import logging
from typing import List, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import text

from app.database import get_db
from app.api.deps import verify_api_key

logger = logging.getLogger("app.api.v1.analytics")

router = APIRouter(
    prefix="/analytics",
    tags=["Métricas & Análisis SQL"]
)

@router.get(
    "/hired-by-quarter",
    status_code=status.HTTP_200_OK,
    summary="Empleados contratados por puesto y departamento agrupados por trimestre (2021)",
    description="Retorna el volumen de contrataciones del año 2021 segmentado por trimestres (Q1-Q4) "
                "y ordenado alfabéticamente por departamento y puesto de trabajo."
)
def get_hired_by_quarter(
    db: Session = Depends(get_db),
    _api_key: str = Depends(verify_api_key)
) -> List[Dict[str, Any]]:
    """
    Ejecuta una consulta SQL nativa de alta performance optimizada para evitar
    el escaneo masivo de tablas redundantes a través de joins indexados y agregación en un solo paso.
    """
    try:
        # Determinamos el dialecto del motor de base de datos activo
        dialect_name = db.bind.dialect.name
        
        if dialect_name == "sqlite":
            # Consulta adaptada con funciones nativas de tiempo de SQLite para pruebas rápidas
            query = text("""
                SELECT 
                    d.department,
                    j.job,
                    SUM(CASE WHEN strftime('%m', he.datetime) BETWEEN '01' AND '03' THEN 1 ELSE 0 END) AS q1,
                    SUM(CASE WHEN strftime('%m', he.datetime) BETWEEN '04' AND '06' THEN 1 ELSE 0 END) AS q2,
                    SUM(CASE WHEN strftime('%m', he.datetime) BETWEEN '07' AND '09' THEN 1 ELSE 0 END) AS q3,
                    SUM(CASE WHEN strftime('%m', he.datetime) BETWEEN '10' AND '12' THEN 1 ELSE 0 END) AS q4
                FROM hired_employees he
                INNER JOIN departments d ON he.department_id = d.id
                INNER JOIN jobs j ON he.job_id = j.id
                WHERE strftime('%Y', he.datetime) = '2021'
                GROUP BY d.department, j.job
                ORDER BY d.department ASC, j.job ASC;
            """)
        else:
            # Query nativo de PostgreSQL con casteo directo de cadena ISO a Timestamp y extracción de cuartiles
            query = text("""
                SELECT 
                    d.department,
                    j.job,
                    COALESCE(SUM(CASE WHEN EXTRACT(QUARTER FROM CAST(he.datetime AS TIMESTAMP)) = 1 THEN 1 ELSE 0 END), 0) AS q1,
                    COALESCE(SUM(CASE WHEN EXTRACT(QUARTER FROM CAST(he.datetime AS TIMESTAMP)) = 2 THEN 1 ELSE 0 END), 0) AS q2,
                    COALESCE(SUM(CASE WHEN EXTRACT(QUARTER FROM CAST(he.datetime AS TIMESTAMP)) = 3 THEN 1 ELSE 0 END), 0) AS q3,
                    COALESCE(SUM(CASE WHEN EXTRACT(QUARTER FROM CAST(he.datetime AS TIMESTAMP)) = 4 THEN 1 ELSE 0 END), 0) AS q4
                FROM hired_employees he
                INNER JOIN departments d ON he.department_id = d.id
                INNER JOIN jobs j ON he.job_id = j.id
                WHERE EXTRACT(YEAR FROM CAST(he.datetime AS TIMESTAMP)) = 2021
                GROUP BY d.department, j.job
                ORDER BY d.department ASC, j.job ASC;
            """)

        raw_results = db.execute(query).fetchall()
        
        # Mapeamos los resultados de manera segura a un formato serializable JSON estándar
        formatted_response = [
            {
                "department": row.department,
                "job": row.job,
                "q1": int(row.q1),
                "q2": int(row.q2),
                "q3": int(row.q3),
                "q4": int(row.q4)
            }
            for row in raw_results
        ]
        return formatted_response

    except Exception as exc:
        logger.error(f"Fallo en la ejecución de la consulta hired-by-quarter: {exc}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Fallo crítico al calcular los métricos relacionales de contrataciones trimestrales."
        )


@router.get(
    "/above-average-hiring",
    status_code=status.HTTP_200_OK,
    summary="Departamentos que superan la media de contrataciones (2021)",
    description="Calcula el promedio global de contrataciones del año 2021 a nivel organizacional y "
                "filtra aquellos departamentos activos que contrataron más que dicho promedio."
)
def get_above_average_hiring(
    db: Session = Depends(get_db),
    _api_key: str = Depends(verify_api_key)
) -> List[Dict[str, Any]]:
    """
    Ejecuta una consulta SQL multi-nivel estructurada en base a Common Table Expressions (CTEs),
    reduciendo la huella de memoria e incrementando la velocidad de agregación.
    """
    try:
        dialect_name = db.bind.dialect.name
        
        if dialect_name == "sqlite":
            query = text("""
                WITH department_hirings AS (
                    SELECT 
                        d.id,
                        d.department,
                        COUNT(he.id) AS hired
                    FROM hired_employees he
                    INNER JOIN departments d ON he.department_id = d.id
                    WHERE strftime('%Y', he.datetime) = '2021'
                    GROUP BY d.id, d.department
                ),
                average_hiring AS (
                    SELECT AVG(hired) AS avg_hired FROM department_hirings
                )
                SELECT dh.id, dh.department, dh.hired
                FROM department_hirings dh, average_hiring ah
                WHERE dh.hired > ah.avg_hired
                ORDER BY dh.hired DESC;
            """)
        else:
            query = text("""
                WITH department_hirings AS (
                    SELECT 
                        d.id,
                        d.department,
                        COUNT(he.id) AS hired
                    FROM hired_employees he
                    INNER JOIN departments d ON he.department_id = d.id
                    WHERE EXTRACT(YEAR FROM CAST(he.datetime AS TIMESTAMP)) = 2021
                    GROUP BY d.id, d.department
                ),
                average_hiring AS (
                    SELECT AVG(hired) AS avg_hired FROM department_hirings
                )
                SELECT dh.id, dh.department, dh.hired
                FROM department_hirings dh, average_hiring ah
                WHERE dh.hired > ah.avg_hired
                ORDER BY dh.hired DESC;
            """)

        raw_results = db.execute(query).fetchall()
        
        formatted_response = [
            {
                "id": int(row.id),
                "department": row.department,
                "hired": int(row.hired)
            }
            for row in raw_results
        ]
        return formatted_response

    except Exception as exc:
        logger.error(f"Fallo en la ejecución de la consulta above-average-hiring: {exc}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error crítico al procesar la métrica de rendimiento de departamentos activos."
        )