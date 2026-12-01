"""Carga e inferencia del detector Isolation Forest para lecturas de calidad del agua."""

from __future__ import annotations

import logging
import threading
from typing import Any

VERSION_MODELO = "isolation-forest-v1"
logger = logging.getLogger(__name__)


def cargar_modelo(entrenar_si_falta: bool = True) -> Any:
    """Carga el artefacto Isolation Forest, entrenándolo automáticamente si aún no existe."""
    import joblib

    from models.analitica.entrenar import ARCHIVO_MODELO, entrenar_modelo

    if not ARCHIVO_MODELO.is_file():
        if not entrenar_si_falta:
            raise FileNotFoundError(f"No existe el artefacto del modelo en {ARCHIVO_MODELO}")
        entrenar_modelo()
    return joblib.load(ARCHIVO_MODELO)


class DetectorML:
    """Envoltorio en memoria del modelo Isolation Forest compatible con el contrato v1."""

    def __init__(self, modelo: Any, version: str = VERSION_MODELO):
        self._modelo = modelo
        self.version = version
        self._candado = threading.Lock()

    @classmethod
    def cargar(cls, entrenar_si_falta: bool = True) -> DetectorML | None:
        """Carga el detector; devuelve None si faltan dependencias científicas o ocurre un error."""
        try:
            modelo = cargar_modelo(entrenar_si_falta=entrenar_si_falta)
        except ModuleNotFoundError as error:
            logger.warning(
                "Modelo %s no disponible: falta %s. Instala requirements.txt en el entorno del servidor.",
                VERSION_MODELO,
                error.name,
            )
            return None
        except Exception as error:
            logger.warning("No se pudo cargar el modelo %s: %s", VERSION_MODELO, error)
            return None
        return cls(modelo=modelo, version=VERSION_MODELO)

    def clasificar(
        self,
        ph: float,
        conductividad_us_cm: float,
        turbidez_ntu: float,
    ) -> tuple[str, float]:
        """Devuelve ('habitual' | 'atipica', puntaje) respetando el orden del contrato."""
        import pandas as pd

        muestra = pd.DataFrame(
            [[float(ph), float(conductividad_us_cm), float(turbidez_ntu)]],
            columns=["pH", "Conductividad", "Turbidez"],
        )
        with self._candado:
            prediccion = int(self._modelo.predict(muestra)[0])
            puntaje = float(self._modelo.score_samples(muestra)[0])
        clase = "atipica" if prediccion == -1 else "habitual"
        return clase, round(puntaje, 4)


def predecir_anomalia(ph: float, conductividad: float, turbidez: float) -> dict[str, Any]:
    """Evalúa una medición puntual y devuelve estado legible, predicción y puntuación."""
    detector = DetectorML.cargar(entrenar_si_falta=True)
    if detector is None:
        raise RuntimeError("No se pudo inicializar el modelo Isolation Forest.")
    clase, puntuacion = detector.clasificar(ph, conductividad, turbidez)
    prediccion = -1 if clase == "atipica" else 1
    return {
        "clase_ml": clase,
        "version_modelo": detector.version,
        "estado": "Posible anomalía" if clase == "atipica" else "Comportamiento normal",
        "prediccion": prediccion,
        "puntuacion": puntuacion,
    }
