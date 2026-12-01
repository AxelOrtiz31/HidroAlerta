from pathlib import Path

import numpy as np
import pandas as pd


def generar_datos(
    cantidad=1000,
    semilla=42
):
    """
    Genera datos sintéticos de referencia para
    entrenar un detector de anomalías de calidad del agua.
    """

    rng = np.random.default_rng(semilla)

    # Generar un factor de variación compartido
    # para introducir cierta relación entre variables.
    variacion = rng.normal(0, 1, cantidad)

    # Generar parámetros sintéticos
    ph = np.clip(
        rng.normal(7.0, 0.35, cantidad),
        6,
        8
    )

    conductividad = np.clip(
        600 + variacion * 100 + rng.normal(0, 60, cantidad),
        300,
        900
    )

    turbidez = np.clip(
        4 + variacion * 1.5 + rng.normal(0, 1.2, cantidad),
        0,
        10
    )

    # Evitar valores negativos en las variables
    conductividad = np.maximum(conductividad, 0)
    turbidez = np.maximum(turbidez, 0)

    # Crear DataFrame
    datos = pd.DataFrame({
        "pH": ph,
        "Conductividad": conductividad,
        "Turbidez": turbidez
    })

    return datos


def main():
    datos = generar_datos()

    # Mostrar información de los datos generados
    print("Datos sintéticos generados correctamente")
    print("\nPrimeros registros:")
    print(datos.head())

    print("\nEstadísticas:")
    print(datos.describe())

    # Guardar CSV dentro de la carpeta datos
    ruta_salida = (
        Path(__file__).resolve().parent.parent
        / "datos"
        / "entrenamiento_sintetico.csv"
    )

    datos.to_csv(ruta_salida, index=False)

    print(f"\nArchivo guardado en: {ruta_salida}")
    print(f"Total de registros: {len(datos)}")


if __name__ == "__main__":
    main()
