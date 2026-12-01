"""App de escritorio (Tkinter) del monitoreo de agua.

Necesita pantalla: funciona en tu computadora, NO en Codespaces ni en contenedores sin entorno gráfico.
Uso (desde la carpeta monitoreo_agua):  python escritorio/main.py
"""
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path[:0] = [str(AQUI), str(AQUI.parent)]   # encuentra vista/controlador (aquí) y modelo.py (carpeta de arriba)

from controlador import Controlador  # noqa: E402
from vista import Vista  # noqa: E402

if __name__ == "__main__":
    vista = Vista()
    Controlador(vista)
    vista.mainloop()
