"""Subpaquete de analítica: catálogo de referencia, datos sintéticos y detector Isolation Forest."""

from models.analitica.catalogo import CatalogoInvalido, cargar_escenarios
from models.analitica.predecir import VERSION_MODELO, DetectorML, predecir_anomalia

__all__ = [
    "CatalogoInvalido",
    "DetectorML",
    "VERSION_MODELO",
    "cargar_escenarios",
    "predecir_anomalia",
]
