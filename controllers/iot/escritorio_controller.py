"""Controlador interno para la vista de escritorio Tkinter."""

import queue

from models.sensores import FuenteMQTT, FuenteSimulada, evaluar


class ControladorEscritorio:
    """Conecta las fuentes de sensores del modelo con la vista Tkinter."""

    def __init__(self, vista):
        self.vista = vista
        self.cola = queue.Queue()
        self.fuentes = {
            "Simulador": FuenteSimulada(self.cola),
            "MQTT (Wokwi)": FuenteMQTT(self.cola),
        }
        self.fuente = None
        vista.conectar(self)
        self.cambiar_fuente("Simulador")
        self._revisar_cola()
        vista.protocol("WM_DELETE_WINDOW", self.cerrar)

    def cambiar_fuente(self, nombre: str):
        if self.fuente:
            self.fuente.detener()
        while not self.cola.empty():
            self.cola.get_nowait()
        self.fuente = self.fuentes[nombre]
        try:
            self.fuente.iniciar()
            self.vista.mostrar_mensaje(f"Fuente: {nombre}. Esperando datos...")
        except Exception as error:
            self.vista.mostrar_mensaje(f"No se pudo iniciar {nombre}: {error}", error=True)

    def provocar(self, evento: str):
        if hasattr(self.fuente, "provocar"):
            self.fuente.provocar(evento)
        else:
            self.vista.mostrar_mensaje(
                "Esos botones solo funcionan con el Simulador; en MQTT mueve los potenciómetros en Wokwi."
            )

    def _revisar_cola(self):
        while not self.cola.empty():
            lectura = self.cola.get_nowait()
            self.vista.actualizar(lectura, evaluar(lectura))
        self.vista.after(500, self._revisar_cola)

    def cerrar(self):
        if self.fuente:
            self.fuente.detener()
        self.vista.destroy()
