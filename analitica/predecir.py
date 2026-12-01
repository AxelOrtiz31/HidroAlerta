from pathlib import Path

import joblib
import pandas as pd


def cargar_modelo():
    ruta_proyecto = Path(__file__).resolve().parent

    ruta_modelo = (
        ruta_proyecto
        / "artefactos"
        / "isolation_forest.joblib"
    )

    return joblib.load(ruta_modelo)


def predecir_anomalia(ph, conductividad, turbidez):

    modelo = cargar_modelo()

    # Crear registro con las nuevas mediciones
    datos = pd.DataFrame([{
        "pH": ph,
        "Conductividad": conductividad,
        "Turbidez": turbidez
    }])

    # Obtener predicción
    resultado = modelo.predict(datos)[0]

    # Obtener puntuación de anomalía
    puntuacion = modelo.score_samples(datos)[0]

    # Interpretar resultado
    if resultado == -1:
        estado = "Posible anomalía"
    else:
        estado = "Comportamiento normal"

    return {
        "estado": estado,
        "prediccion": int(resultado),
        "puntuacion": float(puntuacion)
    }


if __name__ == "__main__":

    # Ejemplo de una nueva medición
    resultado = predecir_anomalia(
    ph=3.0,
    conductividad=2000,
    turbidez=80
)
    print("Resultado del análisis:")
    print(resultado)