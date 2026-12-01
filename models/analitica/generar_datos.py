"""Generador de muestras sintéticas habituales para el perfil sintético v1."""

from pathlib import Path

import numpy as np
import pandas as pd

RUTA_DATOS_SINTETICOS = (
    Path(__file__).resolve().parents[2]
    / "datos"
    / "entrenamiento_sintetico.csv"
)


def generar_datos(cantidad: int = 1000, semilla: int = 42) -> pd.DataFrame:
    """Genera datos sintéticos de referencia para entrenar el detector de anomalías."""
    rng = np.random.default_rng(semilla)
    variacion = rng.normal(0, 1, cantidad)

    ph = np.clip(rng.normal(7.0, 0.35, cantidad), 6, 8)
    conductividad = np.clip(600 + variacion * 100 + rng.normal(0, 60, cantidad), 300, 900)
    turbidez = np.clip(4 + variacion * 1.5 + rng.normal(0, 1.2, cantidad), 0, 10)

    conductividad = np.maximum(conductividad, 0)
    turbidez = np.maximum(turbidez, 0)

    return pd.DataFrame(
        {
            "pH": ph,
            "Conductividad": conductividad,
            "Turbidez": turbidez,
        }
    )


def guardar_datos_sinteticos(
    ruta_salida: Path = RUTA_DATOS_SINTETICOS,
    cantidad: int = 1000,
    semilla: int = 42,
) -> Path:
    """Genera y guarda el conjunto sintético de entrenamiento en CSV."""
    datos = generar_datos(cantidad=cantidad, semilla=semilla)
    ruta_salida.parent.mkdir(parents=True, exist_ok=True)
    datos.to_csv(ruta_salida, index=False)
    return ruta_salida
