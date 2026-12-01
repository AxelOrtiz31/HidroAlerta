"""Conexión a PostgreSQL (Supabase), serialización de filas y verificación de conectividad."""

from __future__ import annotations

import os
import sys
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

import psycopg
from fastapi import HTTPException

from models import settings  # noqa: F401 - garantiza carga de .env


def conectar(timeout: int = 8) -> psycopg.Connection:
    """Abre una conexión TLS a PostgreSQL usando DATABASE_URL."""
    database_url = os.getenv("DATABASE_URL", "").strip()
    if not database_url:
        raise HTTPException(
            status_code=503,
            detail="Falta DATABASE_URL en el entorno del servidor.",
        )
    try:
        return psycopg.connect(database_url, connect_timeout=timeout)
    except psycopg.Error:
        raise HTTPException(
            status_code=503,
            detail="No se pudo conectar con PostgreSQL.",
        ) from None


def json_value(value: Any) -> Any:
    """Normaliza tipos de PostgreSQL a valores JSON compatibles con el contrato v1."""
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, datetime):
        return value.astimezone(UTC).isoformat().replace("+00:00", "Z")
    return value


def row_dict(cursor: psycopg.Cursor[Any], record: tuple[Any, ...]) -> dict[str, Any]:
    """Convierte una tupla de cursor en diccionario serializable."""
    return {
        column.name: json_value(value)
        for column, value in zip(cursor.description, record)
    }


def verificar_conexion() -> int:
    """Comprueba la conexión TLS a PostgreSQL sin modificar datos."""
    database_url = os.getenv("DATABASE_URL", "").strip()
    if not database_url:
        print("Falta DATABASE_URL. Carga el archivo .env antes de ejecutar.", file=sys.stderr)
        return 2

    try:
        with psycopg.connect(database_url, connect_timeout=10) as connection:
            with connection.cursor() as cursor:
                cursor.execute("SELECT current_database(), current_user, version()")
                database, user, version = cursor.fetchone()
        print(f"Conexión correcta a {database} como {user}.")
        print(version.split(",", maxsplit=1)[0])
        return 0
    except psycopg.Error as error:
        print(
            f"No se pudo conectar a PostgreSQL ({type(error).__name__}).",
            file=sys.stderr,
        )
        return 1
