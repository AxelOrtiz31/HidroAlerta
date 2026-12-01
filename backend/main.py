"""FastAPI app for the HidroAlerta web UI and authenticated demo queries."""

from __future__ import annotations

import base64
import json
import os
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import psycopg
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles

from backend.ingesta import router as ingesta_router
from backend.simulacion import Simulacion

ROOT = Path(__file__).resolve().parent.parent
WEB_DIR = ROOT / "web"
load_dotenv(ROOT / ".env")

SUPABASE_URL = os.getenv("SUPABASE_URL", "").rstrip("/")
SUPABASE_KEY = os.getenv("SUPABASE_PUBLISHABLE_KEY") or os.getenv("SUPABASE_KEY", "")
DATABASE_URL = os.getenv("DATABASE_URL", "")
DEVICE_ID = os.getenv("DISPOSITIVO_ID", "esp32-01")

simulacion = Simulacion(DEVICE_ID)


@asynccontextmanager
async def ciclo_de_vida(_app: FastAPI):
    try:
        yield
    finally:
        await simulacion.detener()


app = FastAPI(title="HidroAlerta", version="1.0.0", lifespan=ciclo_de_vida)
app.include_router(ingesta_router)


def _jwt_role(key: str) -> str | None:
    """Read JWT role only to classify a key before possible browser exposure."""
    parts = key.split(".")
    if len(parts) != 3:
        return None
    try:
        payload = parts[1] + "=" * (-len(parts[1]) % 4)
        return json.loads(base64.urlsafe_b64decode(payload)).get("role")
    except (ValueError, json.JSONDecodeError):
        return None


def _is_public_key(key: str) -> bool:
    if key.startswith("sb_publishable_"):
        return True
    return key.startswith("eyJ") and _jwt_role(key) == "anon"


@app.get("/config-entorno.js", include_in_schema=False)
def config_entorno() -> Response:
    key = SUPABASE_KEY if _is_public_key(SUPABASE_KEY) else ""
    settings = {"supabaseUrl": SUPABASE_URL, "supabasePublishableKey": key, "dispositivoId": DEVICE_ID}
    script = "window.HIDROALERTA_CONFIG = Object.assign(window.HIDROALERTA_CONFIG || {}, "
    script += json.dumps(settings) + ");\n"
    return Response(script, media_type="text/javascript", headers={"Cache-Control": "no-store"})


def require_user(authorization: str | None = Header(default=None)) -> dict[str, Any]:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Inicia sesión para consultar el tablero.")
    if not SUPABASE_URL or not _is_public_key(SUPABASE_KEY):
        raise HTTPException(status_code=503, detail="Falta la configuración pública de Supabase.")

    request = Request(
        SUPABASE_URL + "/auth/v1/user",
        headers={"apikey": SUPABASE_KEY, "Authorization": authorization},
    )
    try:
        with urlopen(request, timeout=8) as response:
            user = json.loads(response.read())
    except HTTPError as error:
        if error.code in (401, 403):
            raise HTTPException(status_code=401, detail="La sesión venció. Inicia sesión de nuevo.") from None
        raise HTTPException(status_code=503, detail="No se pudo verificar la sesión con Supabase Auth.") from None
    except (URLError, TimeoutError, json.JSONDecodeError):
        raise HTTPException(status_code=503, detail="No se pudo verificar la sesión con Supabase Auth.") from None
    if not isinstance(user, dict) or not user.get("id"):
        raise HTTPException(status_code=401, detail="La sesión no es válida.")
    return user


def connection():
    if not DATABASE_URL:
        raise HTTPException(status_code=503, detail="Falta DATABASE_URL en el entorno del servidor.")
    try:
        return psycopg.connect(DATABASE_URL, connect_timeout=8)
    except psycopg.Error:
        raise HTTPException(status_code=503, detail="No se pudo conectar con PostgreSQL.") from None


def verificar_estacion_demo(dispositivo_id: str) -> None:
    if dispositivo_id != DEVICE_ID:
        raise HTTPException(status_code=404, detail="No se encontró la estación solicitada.")


@app.get("/api/v1/estaciones/{dispositivo_id}/simulacion")
async def estado_simulacion(dispositivo_id: str, _user=Depends(require_user)):
    verificar_estacion_demo(dispositivo_id)
    return simulacion.estado()


@app.post("/api/v1/estaciones/{dispositivo_id}/simulacion/iniciar")
async def iniciar_simulacion(dispositivo_id: str, _user=Depends(require_user)):
    verificar_estacion_demo(dispositivo_id)
    return await simulacion.iniciar()


@app.post("/api/v1/estaciones/{dispositivo_id}/simulacion/detener")
async def detener_simulacion(dispositivo_id: str, _user=Depends(require_user)):
    verificar_estacion_demo(dispositivo_id)
    return await simulacion.detener()


def json_value(value: Any) -> Any:
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, datetime):
        return value.astimezone(UTC).isoformat().replace("+00:00", "Z")
    return value


def row_dict(cursor: psycopg.Cursor[Any], record: tuple[Any, ...]) -> dict[str, Any]:
    return {column.name: json_value(value) for column, value in zip(cursor.description, record)}


def get_device(cursor: psycopg.Cursor[Any], device_id: str) -> dict[str, Any]:
    cursor.execute(
        """
        SELECT d.dispositivo_id, d.fuente_id,
               CASE
                   WHEN d.ultimo_contacto IS NULL THEN 'sin_datos'
                   WHEN d.ultimo_contacto <= now() - interval '15 seconds' THEN 'desconectado'
                   ELSE d.estado
               END AS estado, d.ultimo_contacto,
               d.detalle, f.nombre, f.ubicacion, f.tipo, f.caracteristicas
        FROM public.dispositivos AS d
        JOIN public.fuentes AS f USING (fuente_id)
        WHERE d.dispositivo_id = %s
        """,
        (device_id,),
    )
    record = cursor.fetchone()
    if record is None:
        raise HTTPException(status_code=404, detail="No se encontró la estación solicitada.")
    data = row_dict(cursor, record)
    return {
        "dispositivo_id": data["dispositivo_id"],
        "fuente": {
            "id": data["fuente_id"],
            "nombre": data["nombre"],
            "ubicacion": data["ubicacion"],
            "tipo": data["tipo"],
            "caracteristicas": data["caracteristicas"],
        },
        "estado": data["estado"],
        "ultimo_contacto": data["ultimo_contacto"],
        "detalle": data["detalle"],
    }


def validate_window(minutes: int) -> int:
    if minutes not in (5, 15):
        raise HTTPException(status_code=422, detail="minutos debe ser 5 o 15.")
    return minutes


@app.get("/api/v1/estaciones/{dispositivo_id}")
def get_station(dispositivo_id: str, _user: dict[str, Any] = Depends(require_user)):
    verificar_estacion_demo(dispositivo_id)
    with connection() as conn, conn.cursor() as cursor:
        station = get_device(cursor, dispositivo_id)
        cursor.execute(
            """
            SELECT dispositivo_id, lectura_id, fuente_id, capturada_en, recibida_en,
                   ph, conductividad_us_cm, turbidez_ntu, fuera_de_rango,
                   clase_ml, version_perfil, version_modelo
            FROM public.lecturas WHERE dispositivo_id = %s
            ORDER BY capturada_en DESC LIMIT 1
            """,
            (dispositivo_id,),
        )
        record = cursor.fetchone()
        station["ultima_lectura"] = row_dict(cursor, record) if record else None
        return station


@app.get("/api/v1/estaciones/{dispositivo_id}/lecturas")
def get_readings(
    dispositivo_id: str,
    minutos: int = Query(default=5),
    _user: dict[str, Any] = Depends(require_user),
):
    minutes = validate_window(minutos)
    verificar_estacion_demo(dispositivo_id)
    with connection() as conn, conn.cursor() as cursor:
        get_device(cursor, dispositivo_id)
        cursor.execute(
            """
            SELECT dispositivo_id, lectura_id, fuente_id, capturada_en, recibida_en,
                   ph, conductividad_us_cm, turbidez_ntu, fuera_de_rango,
                   clase_ml, version_perfil, version_modelo
            FROM public.lecturas
            WHERE dispositivo_id = %s AND capturada_en >= %s
            ORDER BY capturada_en ASC
            """,
            (dispositivo_id, datetime.now(UTC) - timedelta(minutes=minutes)),
        )
        return [row_dict(cursor, record) for record in cursor.fetchall()]


@app.get("/api/v1/estaciones/{dispositivo_id}/alertas")
def get_alerts(
    dispositivo_id: str,
    minutos: int = Query(default=5),
    _user: dict[str, Any] = Depends(require_user),
):
    minutes = validate_window(minutos)
    verificar_estacion_demo(dispositivo_id)
    with connection() as conn, conn.cursor() as cursor:
        get_device(cursor, dispositivo_id)
        cursor.execute(
            """
            SELECT a.dispositivo_id, a.lectura_id, l.fuente_id, l.capturada_en,
                   f.ubicacion, a.indicadores, a.motivos, a.prioridad, a.estado
            FROM public.alertas AS a
            JOIN public.lecturas AS l USING (dispositivo_id, lectura_id)
            JOIN public.fuentes AS f USING (fuente_id)
            WHERE a.dispositivo_id = %s AND l.capturada_en >= %s
            ORDER BY l.capturada_en DESC
            """,
            (dispositivo_id, datetime.now(UTC) - timedelta(minutes=minutes)),
        )
        return [row_dict(cursor, record) for record in cursor.fetchall()]


@app.get("/", include_in_schema=False)
@app.get("/index.html", include_in_schema=False)
def login() -> FileResponse:
    return FileResponse(WEB_DIR / "index.html")


@app.get("/dashboard.html", include_in_schema=False)
@app.get("/interfaces/dashboard.html", include_in_schema=False)
def dashboard() -> FileResponse:
    return FileResponse(WEB_DIR / "interfaces" / "dashboard.html")


for folder in ("css", "js", "vendor", "fonts", "img"):
    directory = WEB_DIR / folder
    if directory.is_dir():
        app.mount(f"/{folder}", StaticFiles(directory=directory), name=folder)
