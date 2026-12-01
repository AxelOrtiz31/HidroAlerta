import unittest
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from fastapi import HTTPException
from pydantic import ValidationError

from models import repositorio
from models.esquemas import LecturaEntrada


CAPTURA = datetime(2026, 12, 2, 12, 0, tzinfo=UTC)


def lectura(**cambios):
    datos = {
        "dispositivo_id": "esp32-01",
        "lectura_id": "nivel-01",
        "capturada_en": CAPTURA,
        "ph": 7,
        "conductividad_us_cm": 600,
        "turbidez_ntu": 4,
    }
    return LecturaEntrada(**(datos | cambios))


class PruebasNivel(unittest.TestCase):
    def test_distancia_opcional_y_normalizada(self):
        self.assertIsNone(lectura().distancia_cm)
        self.assertIsNone(lectura(distancia_cm=None).distancia_cm)
        self.assertEqual(lectura(distancia_cm=120.235).distancia_cm, Decimal("120.24"))
        self.assertEqual(lectura(distancia_cm=400).distancia_cm, Decimal("400"))
        for invalida in (-1, 401, True, "120", float("nan")):
            with self.subTest(distancia=invalida), self.assertRaises(ValidationError):
                lectura(distancia_cm=invalida)

    def test_serializa_historico_y_muestras_sin_eco(self):
        cursor = SimpleNamespace(description=[SimpleNamespace(name="distancia_cm")])
        casos = ((None, None), (Decimal(400), None), (Decimal(120), 80), (Decimal(200), 0))
        for distancia, nivel in casos:
            with self.subTest(distancia=distancia):
                datos = repositorio._lectura_json(cursor, (distancia,))
                self.assertEqual(datos["distancia_cm"], distancia)
                self.assertEqual(datos["nivel_cm"], nivel)

    def test_alerta_alta_combina_nivel_subida_y_turbidez(self):
        med = lectura(distancia_cm=50, turbidez_ntu=18)
        conexion = MagicMock()
        cursor = conexion.__enter__.return_value.cursor.return_value.__enter__.return_value
        cursor.fetchone.side_effect = [("canal-demo",), ("nivel-01",), (Decimal(80),)]
        with patch.object(repositorio, "conectar", return_value=conexion), patch.object(
            repositorio, "obtener_detector_ml", return_value=None
        ):
            codigo, _ = repositorio.guardar_lectura(med)

        self.assertEqual(codigo, 201)
        bloqueo, alta, anterior, alerta = cursor.execute.call_args_list
        self.assertIn("FOR NO KEY UPDATE", bloqueo.args[0])
        self.assertEqual(alta.args[1][7:9], (Decimal(50), ["turbidez_ntu"]))
        self.assertEqual(anterior.args[1], ("esp32-01", CAPTURA - timedelta(seconds=60), CAPTURA, Decimal(200)))
        self.assertIn("capturada_en < %s", anterior.args[0])
        self.assertIn("ORDER BY capturada_en DESC", anterior.args[0])
        self.assertIn("INSERT INTO public.alertas", alerta.args[0])
        _, _, indicadores, motivos, prioridad = alerta.args[1]
        self.assertEqual(indicadores, ["turbidez_ntu", "nivel_cm"])
        self.assertTrue(any("Nivel alto" in motivo for motivo in motivos))
        self.assertTrue(any("Subida rápida" in motivo for motivo in motivos))
        self.assertIn("Posible crecida con sedimentos.", motivos)
        self.assertEqual(prioridad, "alta")

    def test_distancia_participa_en_idempotencia(self):
        med = lectura(distancia_cm=120)
        for distancia, esperado in ((Decimal(120), 200), (Decimal(119), 409), (None, 409)):
            with self.subTest(distancia=distancia):
                conexion = MagicMock()
                cursor = conexion.__enter__.return_value.cursor.return_value.__enter__.return_value
                original = (CAPTURA, med.ph, med.conductividad_us_cm, med.turbidez_ntu, distancia)
                cursor.fetchone.side_effect = [("canal-demo",), None, original]
                with patch.object(repositorio, "conectar", return_value=conexion), patch.object(
                    repositorio, "obtener_detector_ml", return_value=None
                ):
                    if esperado == 409:
                        with self.assertRaises(HTTPException) as error:
                            repositorio.guardar_lectura(med)
                        self.assertEqual(error.exception.status_code, 409)
                    else:
                        codigo, _ = repositorio.guardar_lectura(med)
                        self.assertEqual(codigo, 200)
                self.assertEqual(cursor.execute.call_count, 3)
