"""Verifica una conexión TLS a PostgreSQL de Supabase sin modificar datos."""

import os
import sys

import psycopg
from dotenv import load_dotenv


def main() -> int:
    load_dotenv()
    database_url = os.getenv("DATABASE_URL")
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
        # Los mensajes del driver pueden incluir fragmentos de la URI configurada.
        print(
            f"No se pudo conectar a PostgreSQL ({type(error).__name__}).",
            file=sys.stderr,
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
