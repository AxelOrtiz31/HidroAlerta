"""Carga y valida escenarios de referencia del catálogo de cuerpos de agua."""

import csv
import hashlib
import io
import math
from pathlib import Path
from typing import TypedDict


RUTA_CATALOGO = (
    Path(__file__).resolve().parents[1]
    / "datos"
    / "Catalogo_Maestro_Cuerpos_Agua_Hidalgo.csv"
)

COLUMNAS = (
    "Tipo",
    "Nombre",
    "Municipios",
    "Cuenca_Region",
    "pH_Min",
    "pH_Max",
    "pH_Intermedio",
    "pH_Unidad",
    "pH_Referencia_Normativa",
    "Conductividad_Min",
    "Conductividad_Max",
    "Conductividad_Intermedia",
    "Conductividad_Unidad",
    "Conductividad_Referencia",
    "Nivel_Agua_Min",
    "Nivel_Agua_Max",
    "Nivel_Agua_Intermedio",
    "Nivel_Agua_Unidad",
    "Nivel_Agua_Comportamiento",
    "Turbidez_Min",
    "Turbidez_Max",
    "Turbidez_Intermedia",
    "Turbidez_Unidad",
    "Turbidez_Referencia",
    "Fuente_Original",
    "Observaciones_y_Notas",
    "Categoria_RENAMECA",
)

CAMPOS_NUMERICOS = {
    "pH": ("pH_Min", "pH_Intermedio", "pH_Max"),
    "conductividad_us_cm": (
        "Conductividad_Min",
        "Conductividad_Intermedia",
        "Conductividad_Max",
    ),
    "nivel_agua": (
        "Nivel_Agua_Min",
        "Nivel_Agua_Intermedio",
        "Nivel_Agua_Max",
    ),
    "turbidez_ntu": ("Turbidez_Min", "Turbidez_Intermedia", "Turbidez_Max"),
}


class EscenarioCatalogo(TypedDict):
    origen: str
    version_catalogo: str
    Tipo: str
    Nombre: str
    Municipios: str
    Cuenca_Region: str
    Categoria_RENAMECA: str
    Fuente_Original: str
    Observaciones_y_Notas: str
    unidades: dict[str, str]
    valores_referencia: dict[str, float]
    rangos_referencia: dict[str, dict[str, float]]


class CatalogoInvalido(ValueError):
    """El catálogo no cumple el esquema o las reglas de consistencia."""


def _texto(row: dict[str, str], campo: str, numero_fila: int) -> str:
    valor = row[campo].strip()
    if not valor:
        raise CatalogoInvalido(f"fila {numero_fila}: {campo} no puede estar vacío")
    return valor


def _numero(row: dict[str, str], campo: str, numero_fila: int) -> float:
    try:
        valor = float(row[campo])
    except (TypeError, ValueError) as error:
        raise CatalogoInvalido(
            f"fila {numero_fila}: {campo} debe ser numérico"
        ) from error
    if not math.isfinite(valor):
        raise CatalogoInvalido(f"fila {numero_fila}: {campo} debe ser finito")
    return valor


def cargar_escenarios(ruta: Path = RUTA_CATALOGO) -> list[EscenarioCatalogo]:
    """Carga filas como escenarios sintéticos, conservando su procedencia."""
    contenido = ruta.read_bytes()
    texto = contenido.decode("utf-8-sig")
    lector = csv.DictReader(io.StringIO(texto, newline=""))
    if lector.fieldnames != list(COLUMNAS):
        raise CatalogoInvalido(
            "encabezado CSV distinto al esquema esperado de 27 columnas"
        )

    version = hashlib.sha256(contenido).hexdigest()
    escenarios: list[EscenarioCatalogo] = []
    nombres: set[str] = set()

    for numero_fila, row in enumerate(lector, start=2):
        if None in row or any(valor is None for valor in row.values()):
            raise CatalogoInvalido(f"fila {numero_fila}: cantidad de columnas inválida")

        nombre = _texto(row, "Nombre", numero_fila)
        nombre_normalizado = nombre.casefold()
        if nombre_normalizado in nombres:
            raise CatalogoInvalido(f"fila {numero_fila}: Nombre duplicado: {nombre}")
        nombres.add(nombre_normalizado)

        for campo in (
            "Tipo",
            "Municipios",
            "Cuenca_Region",
            "Categoria_RENAMECA",
            "Fuente_Original",
            "Observaciones_y_Notas",
            "pH_Unidad",
            "Conductividad_Unidad",
            "Nivel_Agua_Unidad",
            "Turbidez_Unidad",
        ):
            _texto(row, campo, numero_fila)

        limites: dict[str, tuple[float, float, float]] = {}
        for indicador, campos in CAMPOS_NUMERICOS.items():
            minimo, intermedio, maximo = (
                _numero(row, campo, numero_fila) for campo in campos
            )
            if not minimo <= intermedio <= maximo:
                raise CatalogoInvalido(
                    f"fila {numero_fila}: rango inválido para {indicador}"
                )
            limites[indicador] = (minimo, intermedio, maximo)

        escenarios.append(
            {
                "origen": "catalogo_sintetico",
                "version_catalogo": version,
                "Tipo": row["Tipo"].strip(),
                "Nombre": nombre,
                "Municipios": row["Municipios"].strip(),
                "Cuenca_Region": row["Cuenca_Region"].strip(),
                "Categoria_RENAMECA": row["Categoria_RENAMECA"].strip(),
                "Fuente_Original": row["Fuente_Original"].strip(),
                "Observaciones_y_Notas": row["Observaciones_y_Notas"].strip(),
                "unidades": {
                    "ph": row["pH_Unidad"].strip(),
                    "conductividad_us_cm": row["Conductividad_Unidad"].strip(),
                    "nivel_agua": row["Nivel_Agua_Unidad"].strip(),
                    "turbidez_ntu": row["Turbidez_Unidad"].strip(),
                },
                "valores_referencia": {
                    "ph": limites["pH"][1],
                    "conductividad_us_cm": limites["conductividad_us_cm"][1],
                    "turbidez_ntu": limites["turbidez_ntu"][1],
                },
                "rangos_referencia": {
                    indicador: {"minimo": valores[0], "maximo": valores[2]}
                    for indicador, valores in limites.items()
                },
            }
        )

    if not escenarios:
        raise CatalogoInvalido("el catálogo no contiene registros")
    return escenarios
