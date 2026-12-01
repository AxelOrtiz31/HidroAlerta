from pathlib import Path

import joblib
import pandas as pd

from sklearn.ensemble import IsolationForest


def entrenar_modelo():

    # Ruta raíz del proyecto
    ruta_proyecto = Path(__file__).resolve().parent.parent

    # Cargar catálogo de cuerpos de agua
    ruta_datos = (
        ruta_proyecto
        / "datos"
        / "Catalogo_Maestro_Cuerpos_Agua_Hidalgo.csv"
    )

    datos = pd.read_csv(ruta_datos)

    # Seleccionar variables numéricas del catálogo
    variables = [
        "pH_Intermedio",
        "Conductividad_Intermedia",
        "Turbidez_Intermedia"
    ]

    # Preparar datos de entrenamiento
    X = datos[variables].copy()

    # Renombrar columnas para mantener
    # compatibilidad con nuestro modelo
    X.columns = [
        "pH",
        "Conductividad",
        "Turbidez"
    ]

    # Eliminar registros incompletos
    X = X.dropna()

    # Crear modelo
    modelo = IsolationForest(
        n_estimators=100,
        contamination="auto",
        random_state=42
    )

    # Entrenar modelo
    modelo.fit(X)

    # Crear carpeta de artefactos
    ruta_modelo = (
        ruta_proyecto
        / "analitica"
        / "artefactos"
    )

    ruta_modelo.mkdir(
        parents=True,
        exist_ok=True
    )

    # Guardar modelo
    archivo_modelo = (
        ruta_modelo
        / "isolation_forest.joblib"
    )

    joblib.dump(modelo, archivo_modelo)

    print("Modelo entrenado correctamente")
    print(f"Registros utilizados: {len(X)}")
    print(f"Fuente: catálogo maestro de cuerpos de agua")
    print(f"Variables utilizadas: {X.columns.tolist()}")
    print(f"Modelo guardado en: {archivo_modelo}")


if __name__ == "__main__":
    entrenar_modelo()