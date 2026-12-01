"""Repositorio de persistencia y consulta en PostgreSQL con evaluación ML integrada."""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import psycopg
from fastapi import HTTPException

from models.analitica.predecir import DetectorML
from models.contrato import evaluar_lectura_completa
from models.database import conectar, row_dict
from models.esquemas import EstadoEntrada, LecturaEntrada
from models.settings import DEVICE_ID

ALTURA_SENSOR_CM = Decimal(200)
NIVEL_ALTO_CM = Decimal(150)
SUBIDA_RAPIDA_CM = Decimal(30)
VENTANA_SUBIDA = timedelta(seconds=60)

_detector_ml: DetectorML | None = None
_detector_inicializado: bool = False


def inicializar_detector_ml() -> DetectorML | None:
    """Carga o entrena el modelo Isolation Forest al iniciar el servidor."""
    global _detector_ml, _detector_inicializado
    _detector_ml = DetectorML.cargar(entrenar_si_falta=True)
    _detector_inicializado = True
    if _detector_ml is not None:
        logging.getLogger("uvicorn.error").info("Modelo ML activo: %s", _detector_ml.version)
    return _detector_ml


def obtener_detector_ml() -> DetectorML | None:
    """Devuelve la instancia activa del detector ML, inicializándola si aún no se cargó."""
    if not _detector_inicializado:
        return inicializar_detector_ml()
    return _detector_ml


def verificar_estacion_demo(dispositivo_id: str) -> None:
    if dispositivo_id != DEVICE_ID:
        raise HTTPException(status_code=404, detail="No se encontró la estación solicitada.")


def validar_ventana(minutos: int) -> int:
    if minutos not in (5, 15):
        raise HTTPException(status_code=422, detail="minutos debe ser 5 o 15.")
    return minutos


def _nivel_cm(distancia_cm: Decimal | None) -> Decimal | None:
    if distancia_cm is None or not 0 <= distancia_cm <= ALTURA_SENSOR_CM:
        return None
    return ALTURA_SENSOR_CM - distancia_cm


def _lectura_json(cursor: psycopg.Cursor[Any], record: tuple[Any, ...]) -> dict[str, Any]:
    lectura = row_dict(cursor, record)
    distancia = lectura["distancia_cm"]
    nivel = _nivel_cm(Decimal(str(distancia))) if distancia is not None else None
    lectura["nivel_cm"] = float(nivel) if nivel is not None else None
    return lectura


def _motivos_nivel(
    cursor: psycopg.Cursor[Any], lectura: LecturaEntrada, *, turbidez_alta: bool
) -> list[str]:
    nivel = _nivel_cm(lectura.distancia_cm)
    if nivel is None:
        return []

    motivos = []
    if nivel >= NIVEL_ALTO_CM:
        motivos.append(f"Nivel alto: {nivel:g} cm (umbral de demo: {NIVEL_ALTO_CM:g} cm).")

    cursor.execute(
        """
        SELECT distancia_cm FROM public.lecturas
        WHERE dispositivo_id = %s AND capturada_en >= %s AND capturada_en < %s
          AND distancia_cm BETWEEN 0 AND %s
        ORDER BY capturada_en DESC, lectura_id DESC LIMIT 1
        """,
        (lectura.dispositivo_id, lectura.capturada_en - VENTANA_SUBIDA, lectura.capturada_en, ALTURA_SENSOR_CM),
    )
    anterior = cursor.fetchone()
    if anterior is None:
        return motivos
    subida_cm = nivel - (ALTURA_SENSOR_CM - anterior[0])
    if subida_cm >= SUBIDA_RAPIDA_CM:
        motivos.append(f"Subida rápida: {subida_cm:g} cm respecto a una lectura de los últimos 60 s.")
        if turbidez_alta:
            motivos.append("Posible crecida con sedimentos.")
    return motivos


def guardar_lectura(lectura: LecturaEntrada) -> tuple[int, dict[str, str]]:
    """Evalúa reglas + Isolation Forest y guarda lectura y alerta en una sola transacción."""
    clave = (lectura.dispositivo_id, lectura.lectura_id)
    valores = (
        lectura.capturada_en,
        lectura.ph,
        lectura.conductividad_us_cm,
        lectura.turbidez_ntu,
        lectura.distancia_cm,
    )
    evaluacion = evaluar_lectura_completa(
        lectura.ph,
        lectura.conductividad_us_cm,
        lectura.turbidez_ntu,
        detector=obtener_detector_ml(),
    )

    try:
        with conectar() as conn, conn.cursor() as cursor:
            # Serializa la evaluación de subidas por dispositivo sin bloquear sus claves foráneas.
            cursor.execute(
                "SELECT fuente_id FROM public.dispositivos WHERE dispositivo_id = %s FOR NO KEY UPDATE",
                (lectura.dispositivo_id,),
            )
            dispositivo = cursor.fetchone()
            if dispositivo is None:
                raise HTTPException(status_code=404, detail="Dispositivo desconocido.")

            cursor.execute(
                """
                INSERT INTO public.lecturas (
                    dispositivo_id, lectura_id, fuente_id, capturada_en,
                    ph, conductividad_us_cm, turbidez_ntu, distancia_cm, fuera_de_rango,
                    clase_ml, version_perfil, version_modelo
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (dispositivo_id, lectura_id) DO NOTHING
                RETURNING lectura_id
                """,
                (
                    *clave,
                    dispositivo[0],
                    *valores,
                    evaluacion["fuera_de_rango"],
                    evaluacion["clase_ml"],
                    evaluacion["version_perfil"],
                    evaluacion["version_modelo"],
                ),
            )
            creada = cursor.fetchone() is not None
            if not creada:
                cursor.execute(
                    """
                    SELECT capturada_en, ph, conductividad_us_cm, turbidez_ntu, distancia_cm
                    FROM public.lecturas WHERE dispositivo_id = %s AND lectura_id = %s
                    """,
                    clave,
                )
                if cursor.fetchone() != valores:
                    raise HTTPException(
                        status_code=409,
                        detail="El identificador tiene contenido distinto.",
                    )
            else:
                motivos_nivel = _motivos_nivel(
                    cursor, lectura, turbidez_alta="turbidez_ntu" in evaluacion["fuera_de_rango"]
                )
                if motivos_nivel:
                    evaluacion["requiere_alerta"] = True
                    evaluacion["prioridad_alerta"] = "alta"
                    evaluacion["motivos"].extend(motivos_nivel)
                    evaluacion["indicadores_alerta"].append("nivel_cm")

            if creada and evaluacion["requiere_alerta"]:
                cursor.execute(
                    """
                    INSERT INTO public.alertas (
                        dispositivo_id, lectura_id, indicadores, motivos, prioridad
                    ) VALUES (%s, %s, %s, %s, %s)
                    """,
                    (
                        *clave,
                        evaluacion["indicadores_alerta"],
                        evaluacion["motivos"],
                        evaluacion["prioridad_alerta"],
                    ),
                )
    except psycopg.Error:
        raise HTTPException(
            status_code=503,
            detail="No se pudo guardar la medición en PostgreSQL.",
        ) from None

    return (201 if creada else 200), {
        "lectura_id": lectura.lectura_id,
        "resultado": "creada" if creada else "duplicada",
    }


def guardar_estado(estado: EstadoEntrada) -> dict[str, str]:
    registrar_contacto(estado)
    return {"resultado": "registrado"}


def registrar_contacto(estado: EstadoEntrada) -> datetime:
    """Registra el diagnóstico y devuelve la marca exacta de recepción."""
    try:
        with conectar() as conn, conn.cursor() as cursor:
            cursor.execute(
                """
                UPDATE public.dispositivos
                SET estado = %s, detalle = %s, ultimo_contacto = clock_timestamp()
                WHERE dispositivo_id = %s
                RETURNING ultimo_contacto
                """,
                (estado.estado, estado.detalle, estado.dispositivo_id),
            )
            contacto = cursor.fetchone()
            if contacto is None:
                raise HTTPException(status_code=404, detail="Dispositivo desconocido.")
            return contacto[0]
    except psycopg.Error:
        raise HTTPException(
            status_code=503,
            detail="No se pudo guardar el estado en PostgreSQL.",
        ) from None


def desconectar_si_es_ultimo_contacto(dispositivo_id: str, contacto: datetime) -> None:
    """Apaga la simulación sin eclipsar un contacto más reciente de Wokwi."""
    try:
        with conectar() as conn, conn.cursor() as cursor:
            cursor.execute(
                """
                UPDATE public.dispositivos
                SET estado = 'desconectado', detalle = NULL
                WHERE dispositivo_id = %s AND ultimo_contacto = %s
                """,
                (dispositivo_id, contacto),
            )
    except psycopg.Error:
        raise HTTPException(
            status_code=503, detail="No se pudo actualizar la conexión de la estación."
        ) from None


def obtener_dispositivo(cursor: psycopg.Cursor[Any], device_id: str) -> dict[str, Any]:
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


def obtener_estacion(dispositivo_id: str) -> dict[str, Any]:
    verificar_estacion_demo(dispositivo_id)
    with conectar() as conn, conn.cursor() as cursor:
        estacion = obtener_dispositivo(cursor, dispositivo_id)
        cursor.execute(
            """
            SELECT dispositivo_id, lectura_id, fuente_id, capturada_en, recibida_en,
                   ph, conductividad_us_cm, turbidez_ntu, distancia_cm, fuera_de_rango,
                   clase_ml, version_perfil, version_modelo
            FROM public.lecturas WHERE dispositivo_id = %s
            ORDER BY capturada_en DESC LIMIT 1
            """,
            (dispositivo_id,),
        )
        record = cursor.fetchone()
        estacion["ultima_lectura"] = _lectura_json(cursor, record) if record else None
        return estacion


def obtener_lecturas(
    dispositivo_id: str, minutos: int, hasta: datetime | None = None
) -> list[dict[str, Any]]:
    ventana = validar_ventana(minutos)
    verificar_estacion_demo(dispositivo_id)
    fin = hasta or datetime.now(UTC)
    if fin.tzinfo is None or fin.utcoffset() is None:
        raise HTTPException(status_code=422, detail="hasta debe incluir zona horaria.")
    fin = fin.astimezone(UTC)
    with conectar() as conn, conn.cursor() as cursor:
        obtener_dispositivo(cursor, dispositivo_id)
        cursor.execute(
            """
            SELECT dispositivo_id, lectura_id, fuente_id, capturada_en, recibida_en,
                   ph, conductividad_us_cm, turbidez_ntu, distancia_cm, fuera_de_rango,
                   clase_ml, version_perfil, version_modelo
            FROM public.lecturas
            WHERE dispositivo_id = %s AND capturada_en >= %s AND capturada_en <= %s
            ORDER BY capturada_en ASC
            """,
            (dispositivo_id, fin - timedelta(minutes=ventana), fin),
        )
        return [_lectura_json(cursor, record) for record in cursor.fetchall()]


def obtener_alertas(
    dispositivo_id: str, minutos: int, hasta: datetime | None = None
) -> list[dict[str, Any]]:
    ventana = validar_ventana(minutos)
    verificar_estacion_demo(dispositivo_id)
    fin = hasta or datetime.now(UTC)
    if fin.tzinfo is None or fin.utcoffset() is None:
        raise HTTPException(status_code=422, detail="hasta debe incluir zona horaria.")
    fin = fin.astimezone(UTC)
    with conectar() as conn, conn.cursor() as cursor:
        obtener_dispositivo(cursor, dispositivo_id)
        cursor.execute(
            """
            SELECT a.dispositivo_id, a.lectura_id, l.fuente_id, l.capturada_en,
                   f.ubicacion, a.indicadores, a.motivos, a.prioridad, a.estado
            FROM public.alertas AS a
            JOIN public.lecturas AS l USING (dispositivo_id, lectura_id)
            JOIN public.fuentes AS f USING (fuente_id)
            WHERE a.dispositivo_id = %s AND l.capturada_en >= %s AND l.capturada_en <= %s
            ORDER BY l.capturada_en DESC
            """,
            (dispositivo_id, fin - timedelta(minutes=ventana), fin),
        )
        return [row_dict(cursor, record) for record in cursor.fetchall()]
