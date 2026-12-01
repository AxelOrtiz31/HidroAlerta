"""Evaluación del detector Isolation Forest con conjuntos sintéticos separados."""

from __future__ import annotations

from typing import Any

import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)

from models.analitica.generar_datos import generar_datos
from models.analitica.predecir import cargar_modelo


def evaluar_modelo(semilla_prueba: int = 43) -> dict[str, Any]:
    """Evalúa el modelo entrenado frente a muestras habituales (semilla independiente) y anomalías."""
    modelo = cargar_modelo(entrenar_si_falta=True)

    normales = generar_datos(cantidad=20, semilla=semilla_prueba)
    anomalos = pd.DataFrame(
        [
            [3.0, 2000.0, 80.0],
            [11.0, 150.0, 50.0],
            [4.0, 1500.0, 60.0],
            [9.5, 50.0, 90.0],
            [2.0, 3000.0, 100.0],
            [7.9, 895.0, 0.1],   # combinación multivariable atípica dentro de rango individual
            [6.05, 305.0, 9.9],  # combinación multivariable de borde opuesto
        ],
        columns=["pH", "Conductividad", "Turbidez"],
    )

    datos = pd.concat([normales, anomalos], ignore_index=True)
    etiquetas_reales = [0] * len(normales) + [1] * len(anomalos)

    predicciones = modelo.predict(datos)
    etiquetas_predichas = [1 if valor == -1 else 0 for valor in predicciones]

    return {
        "exactitud": round(float(accuracy_score(etiquetas_reales, etiquetas_predichas)), 4),
        "precision": round(float(precision_score(etiquetas_reales, etiquetas_predichas, zero_division=0)), 4),
        "sensibilidad": round(float(recall_score(etiquetas_reales, etiquetas_predichas, zero_division=0)), 4),
        "f1": round(float(f1_score(etiquetas_reales, etiquetas_predichas, zero_division=0)), 4),
        "matriz_confusion": confusion_matrix(etiquetas_reales, etiquetas_predichas).tolist(),
        "total_muestras": len(datos),
    }
