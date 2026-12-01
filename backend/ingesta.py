"""Ingesta HTTP de mediciones y diagnóstico para estaciones de HidroAlerta."""

import os
from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal
from hmac import compare_digest
from typing import Annotated, Literal

import psycopg
from fastapi import APIRouter, Depends, Header, HTTPException, Response
from pydantic import AwareDatetime, BaseModel, Field, StringConstraints, field_validator

from iot.contrato import PERFIL_V1, VERSION_PERFIL

router = APIRouter(prefix="/api/v1")

Identificador = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=128)]
Magnitud = Annotated[Decimal, Field(ge=0, le=Decimal("99999999.99"), allow_inf_nan=False)]
PRECISION = Decimal("0.01")


class LecturaEntrada(BaseModel):
    dispositivo_id: Identificador
    lectura_id: Identificador
    capturada_en: AwareDatetime
    ph: Annotated[Magnitud, Field(le=14)]
    conductividad_us_cm: Magnitud
    turbidez_ntu: Magnitud

    @field_validator("ph", "conductividad_us_cm", "turbidez_ntu", mode="before")
    @classmethod
    def validar_tipo_numerico(cls, valor):
        if isinstance(valor, bool) or not isinstance(valor, (float, int, Decimal)):
            raise ValueError("Debe ser un número.")
        return valor

    @field_validator("capturada_en", mode="before")
    @classmethod
    def validar_tipo_fecha(cls, valor):
        if not isinstance(valor, (str, datetime)):
            raise ValueError("Debe ser una fecha ISO 8601 con zona horaria.")
        return valor

    @field_validator("capturada_en")
    @classmethod
    def fecha_en_utc(cls, valor: datetime) -> datetime:
        return valor.astimezone(UTC)

    @field_validator("ph", "conductividad_us_cm", "turbidez_ntu")
    @classmethod
    def normalizar_magnitud(cls, valor: Decimal) -> Decimal:
        return valor.quantize(PRECISION, rounding=ROUND_HALF_UP)


class EstadoEntrada(BaseModel):
    dispositivo_id: Identificador
    estado: Literal["activo", "fallo"]
    detalle: Annotated[str, Field(max_length=256)] | None = None


def autorizar_dispositivo(authorization: str | None = Header(default=None)) -> None:
    token = os.getenv("DEVICE_TOKEN")
    if not token:
        raise HTTPException(status_code=503, detail="Ingesta de dispositivos sin configurar.")
    esquema, _, credencial = (authorization or "").partition(" ")
    if esquema.lower() != "bearer" or not compare_digest(credencial.encode(), token.encode()):
        raise HTTPException(status_code=401, detail="Token de dispositivo incorrecto.")


def conectar() -> psycopg.Connection:
    url = os.getenv("DATABASE_URL")
    if not url:
        raise HTTPException(status_code=503, detail="Falta configurar PostgreSQL.")
    return psycopg.connect(url, connect_timeout=8)


def evaluar_reglas(lectura: LecturaEntrada) -> tuple[list[str], list[str]]:
    fuera_de_rango = []
    motivos = []
    for campo, (minimo, maximo) in PERFIL_V1.items():
        valor = getattr(lectura, campo)
        if valor < minimo:
            fuera_de_rango.append(campo)
            motivos.append(f"{campo}={valor.normalize():f} está debajo del mínimo de demo {minimo:g}")
        elif valor > maximo:
            fuera_de_rango.append(campo)
            motivos.append(f"{campo}={valor.normalize():f} supera máximo de demo {maximo:g}")
    return fuera_de_rango, motivos


def guardar_lectura(lectura: LecturaEntrada) -> tuple[int, dict[str, str]]:
    clave = (lectura.dispositivo_id, lectura.lectura_id)
    valores = (lectura.capturada_en, lectura.ph, lectura.conductividad_us_cm, lectura.turbidez_ntu)
    fuera_de_rango, motivos = evaluar_reglas(lectura)

    try:
        with conectar() as conn, conn.cursor() as cursor:
            cursor.execute(
                "SELECT fuente_id FROM public.dispositivos WHERE dispositivo_id = %s FOR SHARE",
                (lectura.dispositivo_id,),
            )
            dispositivo = cursor.fetchone()
            if dispositivo is None:
                raise HTTPException(status_code=404, detail="Dispositivo desconocido.")
            cursor.execute(
                """
                INSERT INTO public.lecturas (
                    dispositivo_id, lectura_id, fuente_id, capturada_en,
                    ph, conductividad_us_cm, turbidez_ntu, fuera_de_rango, version_perfil
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (dispositivo_id, lectura_id) DO NOTHING
                RETURNING lectura_id
                """,
                (*clave, dispositivo[0], *valores, fuera_de_rango, VERSION_PERFIL),
            )
            creada = cursor.fetchone() is not None
            if not creada:
                cursor.execute(
                    """
                    SELECT capturada_en, ph, conductividad_us_cm, turbidez_ntu
                    FROM public.lecturas WHERE dispositivo_id = %s AND lectura_id = %s
                    """,
                    clave,
                )
                if cursor.fetchone() != valores:
                    raise HTTPException(status_code=409, detail="El identificador tiene contenido distinto.")
            elif fuera_de_rango:
                cursor.execute(
                    """
                    INSERT INTO public.alertas (
                        dispositivo_id, lectura_id, indicadores, motivos, prioridad
                    ) VALUES (%s, %s, %s, %s, 'alta')
                    """,
                    (*clave, fuera_de_rango, motivos),
                )
    except psycopg.Error:
        raise HTTPException(status_code=503, detail="No se pudo guardar la medición en PostgreSQL.") from None

    return (201 if creada else 200), {
        "lectura_id": lectura.lectura_id,
        "resultado": "creada" if creada else "duplicada",
    }


def guardar_estado(estado: EstadoEntrada) -> dict[str, str]:
    try:
        with conectar() as conn, conn.cursor() as cursor:
            cursor.execute(
                """
                UPDATE public.dispositivos
                SET estado = %s, detalle = %s, ultimo_contacto = clock_timestamp()
                WHERE dispositivo_id = %s
                """,
                (estado.estado, estado.detalle, estado.dispositivo_id),
            )
            if not cursor.rowcount:
                raise HTTPException(status_code=404, detail="Dispositivo desconocido.")
    except psycopg.Error:
        raise HTTPException(status_code=503, detail="No se pudo guardar el estado en PostgreSQL.") from None
    return {"resultado": "registrado"}


@router.post("/lecturas", status_code=201, dependencies=[Depends(autorizar_dispositivo)])
def publicar_lectura(lectura: LecturaEntrada, response: Response) -> dict[str, str]:
    response.status_code, resultado = guardar_lectura(lectura)
    return resultado


@router.post("/estado", dependencies=[Depends(autorizar_dispositivo)])
def publicar_estado(estado: EstadoEntrada) -> dict[str, str]:
    return guardar_estado(estado)
