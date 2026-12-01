import csv
import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from models.analitica.catalogo import (
    COLUMNAS,
    CatalogoInvalido,
    cargar_escenarios,
)
from models.analitica.predecir import VERSION_MODELO, DetectorML
from models.contrato import PERFIL_V1, evaluar_lectura_completa, evaluar_perfil


class PruebasCatalogo(unittest.TestCase):
    def test_catalogo_actual_genera_escenarios_con_procedencia(self):
        escenarios = cargar_escenarios()

        self.assertEqual(len(escenarios), 56)
        self.assertEqual(len({e["Nombre"].casefold() for e in escenarios}), 56)
        self.assertTrue(all(e["origen"] == "catalogo_sintetico" for e in escenarios))
        self.assertEqual(len({e["version_catalogo"] for e in escenarios}), 1)

        escenario = next(e for e in escenarios if e["Nombre"] == "Río Tula")
        self.assertEqual(escenario["valores_referencia"]["ph"], 7.5)
        self.assertEqual(
            escenario["rangos_referencia"]["conductividad_us_cm"],
            {"minimo": 113.4, "maximo": 5115.0},
        )
        self.assertTrue(escenario["Fuente_Original"])
        self.assertTrue(escenario["Observaciones_y_Notas"])

    def test_rechaza_nombre_duplicado(self):
        fila = _fila_catalogo()
        duplicada = fila | {"Nombre": "cuerpo de prueba"}
        primera = fila | {"Nombre": "Cuerpo de prueba"}

        with _catalogo_temporal([primera, duplicada]) as ruta:
            with self.assertRaisesRegex(CatalogoInvalido, "Nombre duplicado"):
                cargar_escenarios(ruta)

    def test_rechaza_rango_invertido_o_valor_intermedio_exterior(self):
        fila = _fila_catalogo() | {"Turbidez_Intermedia": "11"}

        with _catalogo_temporal([fila]) as ruta:
            with self.assertRaisesRegex(CatalogoInvalido, "rango inválido para turbidez_ntu"):
                cargar_escenarios(ruta)

    def test_rechaza_procedencia_vacia(self):
        fila = _fila_catalogo() | {"Fuente_Original": " "}

        with _catalogo_temporal([fila]) as ruta:
            with self.assertRaisesRegex(CatalogoInvalido, "Fuente_Original"):
                cargar_escenarios(ruta)


class PruebasLimitesPerfilDemo(unittest.TestCase):
    def test_extremos_inclusivos_del_perfil_no_generan_exceso(self):
        base = {"ph": 7.0, "conductividad_us_cm": 600.0, "turbidez_ntu": 4.0}

        for indicador, (minimo, maximo) in PERFIL_V1.items():
            for extremo in (minimo, maximo):
                valores = base | {indicador: extremo}
                with self.subTest(indicador=indicador, extremo=extremo):
                    fuera, _, _, _ = evaluar_perfil(
                        valores["ph"],
                        valores["conductividad_us_cm"],
                        valores["turbidez_ntu"],
                    )
                    self.assertNotIn(indicador, fuera)

    def test_valores_justo_fuera_del_perfil_producen_exceso(self):
        base = {"ph": 7.0, "conductividad_us_cm": 600.0, "turbidez_ntu": 4.0}

        for indicador, (minimo, maximo) in PERFIL_V1.items():
            for extremo in (minimo - 0.01, maximo + 0.01):
                valores = base | {indicador: extremo}
                with self.subTest(indicador=indicador, extremo=extremo):
                    fuera, _, _, _ = evaluar_perfil(
                        valores["ph"],
                        valores["conductividad_us_cm"],
                        valores["turbidez_ntu"],
                    )
                    self.assertIn(indicador, fuera)


class PruebasIntegracionMachineLearning(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.detector = DetectorML.cargar(entrenar_si_falta=True)

    def test_muestra_habitual_sin_alerta(self):
        self.assertIsNotNone(self.detector)
        resultado = evaluar_lectura_completa(7.1, 600.0, 4.0, self.detector)
        self.assertEqual(resultado["fuera_de_rango"], [])
        self.assertEqual(resultado["clase_ml"], "habitual")
        self.assertEqual(resultado["version_modelo"], VERSION_MODELO)
        self.assertFalse(resultado["requiere_alerta"])

    def test_anomalia_multivariable_genera_alerta_revision(self):
        self.assertIsNotNone(self.detector)
        resultado = evaluar_lectura_completa(7.9, 895.0, 0.1, self.detector)
        self.assertEqual(resultado["fuera_de_rango"], [])
        self.assertEqual(resultado["clase_ml"], "atipica")
        self.assertTrue(resultado["requiere_alerta"])
        self.assertEqual(
            resultado["indicadores_alerta"],
            ["ph", "conductividad_us_cm", "turbidez_ntu"],
        )
        self.assertEqual(resultado["prioridad_alerta"], "revision")

    def test_exceso_y_anomalia_conservan_ambos_motivos_con_prioridad_alta(self):
        self.assertIsNotNone(self.detector)
        resultado = evaluar_lectura_completa(3.0, 2000.0, 80.0, self.detector)
        self.assertEqual(
            resultado["fuera_de_rango"],
            ["ph", "conductividad_us_cm", "turbidez_ntu"],
        )
        self.assertEqual(resultado["clase_ml"], "atipica")
        self.assertEqual(resultado["prioridad_alerta"], "alta")
        self.assertEqual(len(resultado["motivos"]), 4)


def _fila_catalogo() -> dict[str, str]:
    fila = {columna: "referencia" for columna in COLUMNAS}
    fila.update(
        {
            "Tipo": "Río",
            "Nombre": "Cuerpo de prueba",
            "Municipios": "Municipio",
            "Cuenca_Region": "Cuenca",
            "Categoria_RENAMECA": "Lótico",
            "Fuente_Original": "Fuente",
            "Observaciones_y_Notas": "Escenario sintético",
            "pH_Min": "6",
            "pH_Intermedio": "7",
            "pH_Max": "8",
            "Conductividad_Min": "300",
            "Conductividad_Intermedia": "600",
            "Conductividad_Max": "900",
            "Nivel_Agua_Min": "1",
            "Nivel_Agua_Intermedio": "2",
            "Nivel_Agua_Max": "3",
            "Turbidez_Min": "0",
            "Turbidez_Intermedia": "5",
            "Turbidez_Max": "10",
        }
    )
    return fila


@contextmanager
def _catalogo_temporal(filas: list[dict[str, str]]) -> Iterator[Path]:
    with tempfile.TemporaryDirectory() as directorio:
        ruta = Path(directorio) / "catalogo.csv"
        with ruta.open("w", encoding="utf-8-sig", newline="") as archivo:
            escritor = csv.DictWriter(archivo, fieldnames=COLUMNAS)
            escritor.writeheader()
            escritor.writerows(filas)
        yield ruta


if __name__ == "__main__":
    unittest.main()
