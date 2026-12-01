"""VISTA: interfaz gráfica con Tkinter. Solo muestra datos y avisa al controlador."""
import tkinter as tk
from tkinter import ttk

SENSORES = [            # (clave, título, unidad)
    ("ph",   "pH",            ""),
    ("ec",   "Conductividad", "µS/cm"),
    ("turb", "Turbidez",      "NTU"),
    ("dist", "Dist. al agua", "cm"),
]
VERDE, ROJO, GRIS = "#1b8a3a", "#c62828", "#757575"


class Vista(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Monitoreo de calidad y nivel del agua")
        self.geometry("660x560")
        self.ctrl = None
        self._en_alerta = False
        self.valores = {}

        # Banner de estado
        self.banner = tk.Label(self, text="Esperando datos...", bg=GRIS, fg="white",
                               font=("Arial", 15, "bold"), pady=12, wraplength=620)
        self.banner.pack(fill="x")

        # Tarjetas de sensores
        marco = tk.Frame(self)
        marco.pack(pady=12)
        for i, (clave, titulo, unidad) in enumerate(SENSORES):
            tarjeta = tk.LabelFrame(marco, text=titulo, padx=12, pady=8)
            tarjeta.grid(row=0, column=i, padx=6)
            etiqueta = tk.Label(tarjeta, text="--", width=7, font=("Arial", 22, "bold"))
            etiqueta.pack()
            tk.Label(tarjeta, text=unidad).pack()
            self.valores[clave] = etiqueta

        # Nivel del agua
        nivel = tk.Frame(self)
        nivel.pack(fill="x", padx=20)
        tk.Label(nivel, text="Nivel del agua:").pack(side="left")
        self.barra = ttk.Progressbar(nivel, maximum=100, length=380)
        self.barra.pack(side="left", padx=8)
        self.lbl_nivel = tk.Label(nivel, text="-- %")
        self.lbl_nivel.pack(side="left")

        # Controles
        controles = tk.Frame(self)
        controles.pack(pady=10)
        tk.Label(controles, text="Fuente:").grid(row=0, column=0)
        self.combo = ttk.Combobox(controles, state="readonly", width=16,
                                  values=["Simulador", "MQTT (Wokwi)"])
        self.combo.current(0)
        self.combo.grid(row=0, column=1, padx=6)
        self.combo.bind("<<ComboboxSelected>>",
                        lambda e: self.ctrl.cambiar_fuente(self.combo.get()))
        for col, (texto, evento) in enumerate([("Descarga tóxica", "descarga"),
                                               ("Crecida", "crecida"),
                                               ("Normalizar", "normal")], start=2):
            ttk.Button(controles, text=texto,
                       command=lambda ev=evento: self.ctrl.provocar(ev)).grid(row=0, column=col, padx=4)

        # Historial
        self.historial = tk.Text(self, height=12, state="disabled", font=("Consolas", 9))
        self.historial.tag_config("alerta", foreground=ROJO)
        self.historial.pack(fill="both", expand=True, padx=10, pady=(0, 10))

    def conectar(self, controlador):
        self.ctrl = controlador

    # ----- Métodos que llama el controlador -----
    def actualizar(self, lectura, alertas: dict):
        for clave, etiqueta in self.valores.items():
            etiqueta.config(text=f"{getattr(lectura, clave):.1f}",
                            fg=ROJO if clave in alertas else VERDE)
        self.barra["value"] = lectura.nivel_pct
        self.lbl_nivel.config(text=f"{lectura.nivel_pct:.0f} %")

        if alertas:
            self.banner.config(text="⚠ ALERTA: " + " | ".join(alertas.values()), bg=ROJO)
            if not self._en_alerta:
                self.bell()
        else:
            self.banner.config(text="✔ Agua en condiciones normales", bg=VERDE)
        self._en_alerta = bool(alertas)

        linea = (f"{lectura.hora}  pH={lectura.ph:.1f}  EC={lectura.ec:.0f}  "
                 f"Turb={lectura.turb:.1f}  Dist={lectura.dist:.0f}cm"
                 + ("   ⚠ " + "; ".join(alertas.values()) if alertas else "") + "\n")
        self._escribir(linea, "alerta" if alertas else "")

    def mostrar_mensaje(self, texto: str, error: bool = False):
        self.banner.config(text=texto, bg=ROJO if error else GRIS)

    def _escribir(self, linea, etiqueta):
        self.historial.config(state="normal")
        self.historial.insert("end", linea, etiqueta)
        if int(self.historial.index("end-1c").split(".")[0]) > 200:
            self.historial.delete("1.0", "2.0")
        self.historial.see("end")
        self.historial.config(state="disabled")
