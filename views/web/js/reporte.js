import { kpiAtipicas, kpiFueraDeRango, alertasPendientes, ordenarPorCaptura, deduplicar } from "./kpi.js";

const celda = (valor) => {
  if (valor === null || valor === undefined) return "";
  const texto = Array.isArray(valor) ? valor.join("; ") : String(valor);
  return /[",\n;]/.test(texto) ? `"${texto.replace(/"/g, '""')}"` : texto;
};
const fila = (valores) => valores.map(celda).join(",");

const pct = (k) => (k ? `${k.porcentaje.toFixed(1)} % (${k.numerador}/${k.denominador})` : "Sin datos");

export function generarCsv({ ficha, lecturas, alertas, minutos, consultadoEn }) {
  const ventana = ordenarPorCaptura(deduplicar(lecturas));
  const lineas = [
    fila(["HidroAlerta · Reporte del periodo · Estación simulada (datos sintéticos)"]),
    fila(["Fuente", ficha?.fuente?.nombre ?? "", ficha?.fuente?.id ?? ""]),
    fila(["Ubicación", ficha?.fuente?.ubicacion ?? ""]),
    fila(["Dispositivo", ficha?.dispositivo_id ?? ""]),
    fila(["Periodo (minutos)", minutos]),
    fila(["Consultado en (UTC)", consultadoEn]),
    fila(["Lecturas en el periodo", ventana.length]),
    fila(["Lecturas fuera de rango", pct(kpiFueraDeRango(ventana))]),
    fila(["Lecturas atípicas", pct(kpiAtipicas(ventana))]),
    fila(["Alertas pendientes", alertasPendientes(alertas).length]),
    "",
    fila(["LECTURAS"]),
    fila([
      "lectura_id", "capturada_en", "recibida_en", "ph", "conductividad_us_cm", "turbidez_ntu",
      "fuera_de_rango", "clase_ml", "version_perfil", "version_modelo", "distancia_cm", "nivel_cm",
    ]),
    ...ventana.map((l) =>
      fila([
        l.lectura_id, l.capturada_en, l.recibida_en, l.ph, l.conductividad_us_cm, l.turbidez_ntu,
        l.fuera_de_rango, l.clase_ml, l.version_perfil, l.version_modelo, l.distancia_cm, l.nivel_cm,
      ]),
    ),
    "",
    fila(["ALERTAS"]),
    fila(["lectura_id", "capturada_en", "ubicacion", "indicadores", "motivos", "prioridad", "estado"]),
    ...deduplicar(alertas).map((a) =>
      fila([a.lectura_id, a.capturada_en, a.ubicacion, a.indicadores, a.motivos, a.prioridad, a.estado]),
    ),
  ];
  return "﻿" + lineas.join("\r\n"); 
}

export function descargarCsv(datos) {
  const contenido = generarCsv(datos);
  const marca = datos.consultadoEn.replace(/[:]/g, "").replace(/\..+$/, "");
  const enlace = document.createElement("a");
  enlace.href = URL.createObjectURL(new Blob([contenido], { type: "text/csv;charset=utf-8" }));
  enlace.download = `hidroalerta-${datos.ficha?.dispositivo_id ?? "estacion"}-${datos.minutos}min-${marca}.csv`;
  document.body.append(enlace);
  enlace.click();
  enlace.remove();
  setTimeout(() => URL.revokeObjectURL(enlace.href), 1000);
}
