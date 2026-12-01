"""Entrenamiento y persistencia del detector Isolation Forest para HidroAlerta."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import joblib
import pandas as pd
from sklearn.ensemble import IsolationForest

from models.analitica.catalogo import RUTA_CATALOGO
from models.analitica.generar_datos import RUTA_DATOS_SINTETICOS, guardar_datos_sinteticos

VERSION_MODELO = "isolation-forest-v1"
COLUMNAS_ENTRENAMIENTO = ["pH", "Conductividad", "Turbidez"]
DIRECTORIO_ARTEFACTOS = Path(__file__).resolve().parent / "artefactos"
ARCHIVO_MODELO = DIRECTORIO_ARTEFACTOS / "isolation_forest.joblib"
ARCHIVO_METADATOS = DIRECTORIO_ARTEFACTOS / "metadatos.json"


def entrenar_modelo() -> Path:
    """Entrena Isolation Forest sobre las 1,000 muestras sintéticas del perfil v1."""
    if not RUTA_DATOS_SINTETICOS.is_file():
        guardar_datos_sinteticos(RUTA_DATOS_SINTETICOS)

    datos = pd.read_csv(RUTA_DATOS_SINTETICOS)
    X = datos[COLUMNAS_ENTRENAMIENTO].copy().dropna()

    modelo = IsolationForest(
        n_estimators=100,
        contamination=0.02,
        random_state=42,
    )
    modelo.fit(X)

    DIRECTORIO_ARTEFACTOS.mkdir(parents=True, exist_ok=True)
    joblib.dump(modelo, ARCHIVO_MODELO)

    huella_catalogo = (
        hashlib.sha256(RUTA_CATALOGO.read_bytes()).hexdigest()
        if RUTA_CATALOGO.is_file()
        else None
    )
    metadatos = {
        "version_modelo": VERSION_MODELO,
        "version_perfil": "perfil-sintetico-v1",
        "semilla": 42,
        "n_estimators": 100,
        "contamination": 0.02,
        "muestras_entrenamiento": len(X),
        "columnas": COLUMNAS_ENTRENAMIENTO,
        "orden_contrato": ["ph", "conductividad_us_cm", "turbidez_ntu"],
        "version_catalogo_referencia": huella_catalogo,
    }
    ARCHIVO_METADATOS.write_text(
        json.dumps(metadatos, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    return ARCHIVO_MODELO


def asegurar_modelo() -> bool:
    """Garantiza que exista el artefacto entrenado; devuelve True si fue recién entrenado."""
    if ARCHIVO_MODELO.is_file():
        return False
    entrenar_modelo()
    return True
