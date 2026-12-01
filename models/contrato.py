"""Reglas del contrato HidroAlerta v1, evaluación combinada (reglas + ML) y almacén en memoria."""

from __future__ import annotations

import math
import threading
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any

VERSION_PERFIL = "perfil-sintetico-v1"
SIN_MODELO = "sin-modelo"
VERSION_SUSTITUTO = "sustituto-prueba-0"

PERFIL_V1: dict[str, tuple[float, float]] = {
    "ph": (6.0, 8.0),
    "conductividad_us_cm": (300.0, 900.0),
    "turbidez_ntu": (0.0, 10.0),
}
UNIDADES = {"ph": None, "conductividad_us_cm": "µS/cm", "turbidez_ntu": "NTU"}
SEGUNDOS_DESCONEXION = 15

FUENTES = {
    "canal-demo": {
        "id": "canal-demo",
        "nombre": "Canal de riego de demostración",
        "ubicacion": "Valle de demostración, México",
        "tipo": "canal de riego",
        "caracteristicas": "cauce superficial simulado",
    }
}


class ErrorContrato(Exception):
    def __init__(self, codigo: int, detalle: str):
        super().__init__(detalle)
        self.codigo, self.detalle = codigo, detalle


def ahora_utc() -> datetime:
    return datetime.now(timezone.utc)


def iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_iso(texto: Any) -> datetime:
    if not isinstance(texto, str):
        raise ValueError("capturada_en debe ser texto ISO 8601")
    limpio = texto.strip()
    if limpio.endswith("Z"):
        limpio = limpio[:-1] + "+00:00"
    dt = datetime.fromisoformat(limpio)
    if dt.tzinfo is None:
        raise ValueError("capturada_en debe indicar zona horaria (usa Z para UTC)")
    return dt.astimezone(timezone.utc)


def numero(valor: Any, campo: str) -> float:
    if isinstance(valor, bool) or not isinstance(valor, (int, float)):
        raise ValueError(f"{campo} debe ser numérico")
    if not math.isfinite(valor):
        raise ValueError(f"{campo} debe ser finito")
    return float(valor)


def _fmt(valor: float | Decimal) -> str:
    if isinstance(valor, Decimal):
        return f"{valor.normalize():f}"
    entero = int(valor)
    return str(entero) if float(valor).is_integer() else str(round(valor, 2))


def evaluar_reglas_rango(
    ph: float | Decimal,
    conductividad_us_cm: float | Decimal,
    turbidez_ntu: float | Decimal,
) -> tuple[list[str], list[str]]:
    """Evalúa los límites inclusivos del perfil sintético v1."""
    valores = {
        "ph": ph,
        "conductividad_us_cm": conductividad_us_cm,
        "turbidez_ntu": turbidez_ntu,
    }
    fuera_de_rango: list[str] = []
    motivos: list[str] = []
    for campo, (minimo, maximo) in PERFIL_V1.items():
        valor = valores[campo]
        if valor < minimo:
            fuera_de_rango.append(campo)
            motivos.append(f"{campo}={_fmt(valor)} está debajo del mínimo de demo {minimo:g}")
        elif valor > maximo:
            fuera_de_rango.append(campo)
            motivos.append(f"{campo}={_fmt(valor)} supera máximo de demo {maximo:g}")
    return fuera_de_rango, motivos


def evaluar_lectura_completa(
    ph: float | Decimal,
    conductividad_us_cm: float | Decimal,
    turbidez_ntu: float | Decimal,
    detector: Any = None,
) -> dict[str, Any]:
    """Combina las reglas del perfil v1 y la clasificación del modelo Isolation Forest."""
    fuera_de_rango, motivos = evaluar_reglas_rango(ph, conductividad_us_cm, turbidez_ntu)
    clase_ml: str | None = None
    version_modelo = SIN_MODELO

    if detector is not None:
        clase_ml, puntaje = detector.clasificar(
            float(ph),
            float(conductividad_us_cm),
            float(turbidez_ntu),
        )
        version_modelo = detector.version
        if clase_ml == "atipica":
            motivos.append(
                f"combinación atípica según el modelo {version_modelo} (puntaje {puntaje})"
            )

    requiere_alerta = bool(fuera_de_rango) or clase_ml == "atipica"
    indicadores_alerta = (
        list(fuera_de_rango)
        if fuera_de_rango
        else (["ph", "conductividad_us_cm", "turbidez_ntu"] if requiere_alerta else [])
    )
    prioridad_alerta = "alta" if fuera_de_rango else ("revision" if requiere_alerta else None)

    return {
        "fuera_de_rango": fuera_de_rango,
        "motivos": motivos,
        "clase_ml": clase_ml,
        "version_perfil": VERSION_PERFIL,
        "version_modelo": version_modelo,
        "requiere_alerta": requiere_alerta,
        "indicadores_alerta": indicadores_alerta,
        "prioridad_alerta": prioridad_alerta,
    }


def evaluar_perfil(
    ph: float,
    ce: float,
    tu: float,
    detector: Any = None,
) -> tuple[list[str], list[str], str, str]:
    """Evalúa reglas del perfil v1 + detector ML (o sustituto si no se proporciona detector)."""
    fuera, motivos = evaluar_reglas_rango(ph, ce, tu)
    if detector is not None:
        clase, puntaje = detector.clasificar(ph, ce, tu)
        if clase == "atipica":
            motivos.append(
                f"combinación atípica según el modelo {detector.version} (puntaje {puntaje})"
            )
        return fuera, motivos, clase, detector.version

    distancia = math.sqrt(((ph - 7.1) / 0.5) ** 2 + ((ce - 600) / 150) ** 2 + ((tu - 4) / 3) ** 2)
    clase = "atipica" if (not fuera and distancia > 3.5) else "habitual"
    if clase == "atipica":
        motivos.append("combinación atípica según el modelo (sustituto de prueba)")
    return fuera, motivos, clase, VERSION_SUSTITUTO


class Contrato:
    """Almacén en memoria del contrato HidroAlerta v1 para pruebas locales sin PostgreSQL."""

    def __init__(self, token: str = "token-demo-cambiar", fallar: int = 0):
        self.token = token
        self.fallar = fallar
        self.detector: Any = None
        self._contador = 0
        self.dispositivos: dict[str, dict[str, Any]] = {
            "esp32-01": {
                "fuente_id": "canal-demo",
                "estado": None,
                "detalle": None,
                "ultimo_contacto": None,
            }
        }
        self.lecturas: dict[tuple[str, str], dict[str, Any]] = {}
        self.alertas: dict[tuple[str, str], dict[str, Any]] = {}
        self.candado = threading.Lock()

    def _autorizar(self, cabecera: str) -> None:
        if cabecera != f"Bearer {self.token}":
            raise ErrorContrato(401, "token incorrecto")

    def recibir_lectura(self, cabecera_auth: str, datos: Any):
        self._autorizar(cabecera_auth)
        if not isinstance(datos, dict):
            raise ErrorContrato(422, "el cuerpo debe ser un objeto JSON")
        disp_id = datos.get("dispositivo_id")
        if isinstance(disp_id, str) and disp_id not in self.dispositivos:
            raise ErrorContrato(404, f"dispositivo desconocido: {disp_id}")
        faltan = [
            c
            for c in (
                "dispositivo_id",
                "lectura_id",
                "capturada_en",
                "ph",
                "conductividad_us_cm",
                "turbidez_ntu",
            )
            if datos.get(c) is None
        ]
        if faltan:
            raise ErrorContrato(422, f"faltan campos obligatorios: {', '.join(faltan)}")
        try:
            if not isinstance(disp_id, str):
                raise ValueError("dispositivo_id debe ser texto")
            lectura_id = datos["lectura_id"]
            if not isinstance(lectura_id, str) or not lectura_id.strip():
                raise ValueError("lectura_id debe ser texto no vacío")
            capturada = parse_iso(datos["capturada_en"])
            ph = numero(datos["ph"], "ph")
            ce = numero(datos["conductividad_us_cm"], "conductividad_us_cm")
            tu = numero(datos["turbidez_ntu"], "turbidez_ntu")
            dist = datos.get("distancia_cm")
            dist = None if dist is None else numero(dist, "distancia_cm")
            if not 0 <= ph <= 14:
                raise ValueError("ph fuera de [0,14]")
            if ce < 0:
                raise ValueError("conductividad_us_cm no puede ser negativa")
            if tu < 0:
                raise ValueError("turbidez_ntu no puede ser negativa")
            if dist is not None and dist < 0:
                raise ValueError("distancia_cm no puede ser negativa")
        except ValueError as error:
            raise ErrorContrato(422, str(error)) from error

        with self.candado:
            self._contador += 1
            if self.fallar and self._contador % self.fallar == 0:
                raise ErrorContrato(503, "fallo temporal simulado")

            normalizada = (iso(capturada), round(ph, 4), round(ce, 4), round(tu, 4))
            clave = (disp_id, lectura_id)
            previa = self.lecturas.get(clave)
            if previa is not None:
                if previa["_normalizada"] == normalizada:
                    return 200, {"lectura_id": lectura_id, "resultado": "duplicada"}, None
                raise ErrorContrato(
                    409, "mismo lectura_id con contenido distinto; se conserva el registro previo"
                )

            fuente_id = self.dispositivos[disp_id]["fuente_id"]
            fuera, motivos, clase, version_modelo = evaluar_perfil(ph, ce, tu, self.detector)
            lectura = {
                "dispositivo_id": disp_id,
                "lectura_id": lectura_id,
                "capturada_en": iso(capturada),
                "ph": ph,
                "conductividad_us_cm": ce,
                "turbidez_ntu": tu,
                "recibida_en": iso(ahora_utc()),
                "fuente_id": fuente_id,
                "unidades": UNIDADES,
                "fuera_de_rango": fuera,
                "clase_ml": clase,
                "version_perfil": VERSION_PERFIL,
                "version_modelo": version_modelo,
                "_normalizada": normalizada,
                "_capturada_dt": capturada,
                "_distancia_cm": dist,
            }
            if dist is not None:
                lectura["distancia_cm"] = dist

            alerta = None
            if fuera or clase == "atipica":
                indicadores = list(fuera) if fuera else ["ph", "conductividad_us_cm", "turbidez_ntu"]
                alerta = {
                    "lectura_id": lectura_id,
                    "dispositivo_id": disp_id,
                    "fuente_id": fuente_id,
                    "ubicacion": FUENTES[fuente_id]["ubicacion"],
                    "capturada_en": iso(capturada),
                    "indicadores": indicadores,
                    "motivos": list(motivos),
                    "prioridad": "alta" if fuera else "revision",
                    "estado": "pendiente",
                }

            self.lecturas[clave] = lectura
            if alerta:
                self.alertas[clave] = alerta
        return 201, {"lectura_id": lectura_id, "resultado": "creada"}, lectura

    def recibir_estado(self, cabecera_auth: str, datos: Any):
        self._autorizar(cabecera_auth)
        if not isinstance(datos, dict):
            raise ErrorContrato(422, "el cuerpo debe ser un objeto JSON")
        disp_id = datos.get("dispositivo_id")
        if not isinstance(disp_id, str):
            raise ErrorContrato(422, "dispositivo_id es obligatorio")
        if disp_id not in self.dispositivos:
            raise ErrorContrato(404, f"dispositivo desconocido: {disp_id}")
        estado = datos.get("estado")
        if estado not in ("activo", "fallo"):
            raise ErrorContrato(422, "estado debe ser 'activo' o 'fallo'")
        detalle = datos.get("detalle")
        if detalle is not None and not isinstance(detalle, str):
            raise ErrorContrato(422, "detalle debe ser texto o null")
        with self.candado:
            disp = self.dispositivos[disp_id]
            disp["estado"], disp["detalle"], disp["ultimo_contacto"] = estado, detalle, ahora_utc()
        return 200, {"resultado": "registrado"}

    @staticmethod
    def _publica(lectura: dict[str, Any]) -> dict[str, Any]:
        return {k: v for k, v in lectura.items() if not k.startswith("_")}

    def estado_dispositivo(self, disp_id: str) -> str:
        disp = self.dispositivos[disp_id]
        if disp["ultimo_contacto"] is None:
            return "sin_datos"
        if (ahora_utc() - disp["ultimo_contacto"]).total_seconds() > SEGUNDOS_DESCONEXION:
            return "desconectado"
        return disp["estado"] or "activo"

    def ficha(self, disp_id: str) -> dict[str, Any]:
        if disp_id not in self.dispositivos:
            raise ErrorContrato(404, f"dispositivo desconocido: {disp_id}")
        with self.candado:
            disp = self.dispositivos[disp_id]
            propias = [l for (did, _), l in self.lecturas.items() if did == disp_id]
            ultima = max(propias, key=lambda l: l["_capturada_dt"]) if propias else None
            return {
                "dispositivo_id": disp_id,
                "fuente": FUENTES[disp["fuente_id"]],
                "estado": self.estado_dispositivo(disp_id),
                "detalle": disp["detalle"],
                "ultimo_contacto": iso(disp["ultimo_contacto"]) if disp["ultimo_contacto"] else None,
                "ultima_lectura": self._publica(ultima) if ultima else None,
            }

    def ventana(self, disp_id: str, tipo: str, minutos: str = "5") -> list[dict[str, Any]]:
        if disp_id not in self.dispositivos:
            raise ErrorContrato(404, f"dispositivo desconocido: {disp_id}")
        if minutos not in ("5", "15"):
            raise ErrorContrato(422, "minutos debe ser 5 o 15")
        fin = ahora_utc()
        inicio = fin - timedelta(minutes=int(minutos))
        with self.candado:
            if tipo == "lecturas":
                filas = [
                    l
                    for (did, _), l in self.lecturas.items()
                    if did == disp_id and inicio <= l["_capturada_dt"] <= fin
                ]
                filas.sort(key=lambda l: l["_capturada_dt"])
                return [self._publica(l) for l in filas]
            filas = [
                a
                for (did, _), a in self.alertas.items()
                if did == disp_id and inicio <= parse_iso(a["capturada_en"]) <= fin
            ]
            filas.sort(key=lambda a: a["capturada_en"], reverse=True)
            return filas
