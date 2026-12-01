from pathlib import Path

import pandas as pd

from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    confusion_matrix
)

from analitica.predecir import cargar_modelo


def evaluar_modelo():

    modelo = cargar_modelo()

    ruta_proyecto = Path(__file__).resolve().parent.parent

    ruta_catalogo = (
        ruta_proyecto
        / "datos"
        / "Catalogo_Maestro_Cuerpos_Agua_Hidalgo.csv"
    )

    catalogo = pd.read_csv(ruta_catalogo)

    # Tomar registros del catálogo como referencia
    normales = catalogo[
        [
            "pH_Intermedio",
            "Conductividad_Intermedia",
            "Turbidez_Intermedia"
        ]
    ].dropna().sample(
        n=5,
        random_state=42
    )

    normales.columns = [
        "pH",
        "Conductividad",
        "Turbidez"
    ]

    # Crear anomalías simuladas
    anomalos = pd.DataFrame([
        [3.0, 2000, 80],
        [11.0, 150, 50],
        [4.0, 1500, 60],
        [9.5, 50, 90],
        [2.0, 3000, 100]
    ], columns=[
        "pH",
        "Conductividad",
        "Turbidez"
    ])

    # Unir los casos de prueba
    datos = pd.concat(
        [normales, anomalos],
        ignore_index=True
    )

    # Etiquetas esperadas
    etiquetas_reales = [
        0, 0, 0, 0, 0,
        1, 1, 1, 1, 1
    ]

    # Realizar predicciones
    predicciones = modelo.predict(datos)

    # -1 = anomalía
    #  1 = normal
    etiquetas_predichas = [
        1 if valor == -1 else 0
        for valor in predicciones
    ]

    # Calcular métricas
    exactitud = accuracy_score(
        etiquetas_reales,
        etiquetas_predichas
    )

    precision = precision_score(
        etiquetas_reales,
        etiquetas_predichas,
        zero_division=0
    )

    sensibilidad = recall_score(
        etiquetas_reales,
        etiquetas_predichas,
        zero_division=0
    )

    f1 = f1_score(
        etiquetas_reales,
        etiquetas_predichas,
        zero_division=0
    )

    matriz = confusion_matrix(
        etiquetas_reales,
        etiquetas_predichas
    )

    print("\n===== EVALUACIÓN DE HIDROALERTA =====")

    print(f"Exactitud: {exactitud:.2f}")
    print(f"Precisión: {precision:.2f}")
    print(f"Sensibilidad: {sensibilidad:.2f}")
    print(f"F1-score: {f1:.2f}")

    print("\nMatriz de confusión:")
    print(matriz)

    datos["Predicción"] = etiquetas_predichas

    datos["Resultado"] = [
        "Anomalía detectada" if valor == 1
        else "Normal"
        for valor in etiquetas_predichas
    ]

    print("\nResultados por medición:")
    print(datos)


if __name__ == "__main__":
    evaluar_modelo()