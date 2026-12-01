export const UMBRAL_DESCONEXION_MS = 15_000;
export const UMBRAL_HUECO_MS = 7_500; 
export const PERIODOS_MINUTOS = [5, 15];

export const ESTADOS = {
  sin_datos: "Sin datos",
  activo: "Activa",
  fallo: "Con fallo",
  desconectado: "Desconectada",
};

const ms = (iso) => (iso ? Date.parse(iso) : NaN);

export const claveDe = (fila) => `${fila.dispositivo_id}|${fila.lectura_id}`;

export function deduplicar(filas = []) {
  const vistas = new Set();
  return filas.filter((fila) => {
    const clave = claveDe(fila);
    if (vistas.has(clave)) return false;
    vistas.add(clave);
    return true;
  });
}

export function ordenarPorCaptura(lecturas = []) {
  return [...lecturas].sort((a, b) => ms(a.capturada_en) - ms(b.capturada_en));
}

export function calcularEstado(ficha, ahoraMs) {
  if (!ficha || !ficha.ultimo_contacto) return "sin_datos";
  const contacto = ms(ficha.ultimo_contacto);
  if (!Number.isFinite(contacto)) return "sin_datos";
  if (ahoraMs - contacto >= UMBRAL_DESCONEXION_MS) return "desconectado";
  return ficha.estado === "fallo" ? "fallo" : "activo";
}

export function recuentoEstados(fichas = [], ahoraMs) {
  const recuento = { sin_datos: 0, activo: 0, fallo: 0, desconectado: 0, total: fichas.length };
  for (const ficha of fichas) recuento[calcularEstado(ficha, ahoraMs)] += 1;
  return recuento;
}

const porcentaje = (numerador, denominador) =>
  denominador === 0 ? null : { porcentaje: (100 * numerador) / denominador, numerador, denominador };

export function kpiFueraDeRango(lecturas = []) {
  const validas = deduplicar(lecturas);
  const fuera = validas.filter((l) => Array.isArray(l.fuera_de_rango) && l.fuera_de_rango.length > 0);
  return porcentaje(fuera.length, validas.length);
}

export function kpiAtipicas(lecturas = []) {
  const evaluadas = deduplicar(lecturas).filter((l) => l.clase_ml === "habitual" || l.clase_ml === "atipica");
  const atipicas = evaluadas.filter((l) => l.clase_ml === "atipica");
  return porcentaje(atipicas.length, evaluadas.length);
}

export function alertasPendientes(alertas = []) {
  return deduplicar(alertas).filter((a) => a.estado === "pendiente");
}

export function antiguedadSegundos(iso, ahoraMs) {
  const t = ms(iso);
  if (!Number.isFinite(t)) return null;
  return Math.max(0, Math.round((ahoraMs - t) / 1000));
}

export function serieConHuecos(lecturas = [], campo) {
  const puntos = [];
  let anterior = null;
  for (const lectura of ordenarPorCaptura(deduplicar(lecturas))) {
    const x = ms(lectura.capturada_en);
    const y = lectura[campo];
    if (!Number.isFinite(x) || typeof y !== "number" || !Number.isFinite(y)) continue;
    if (anterior !== null && x - anterior > UMBRAL_HUECO_MS) {
      puntos.push({ x: anterior + (x - anterior) / 2, y: null });
    }
    puntos.push({ x, y });
    anterior = x;
  }
  return puntos;
}

export const contarHuecos = (serie) => serie.filter((p) => p.y === null).length;

/** Resumen completo para la vista. */
export function resumenTablero({ ficha, lecturas, alertas, ahoraMs }) {
  const ventana = ordenarPorCaptura(deduplicar(lecturas));
  return {
    estado: calcularEstado(ficha, ahoraMs),
    recuento: recuentoEstados(ficha ? [ficha] : [], ahoraMs),
    fueraDeRango: kpiFueraDeRango(ventana),
    atipicas: kpiAtipicas(ventana),
    pendientes: alertasPendientes(alertas),
    lecturasEnVentana: ventana.length,
    antiguedadCaptura: antiguedadSegundos(ficha?.ultima_lectura?.capturada_en, ahoraMs),
    antiguedadContacto: antiguedadSegundos(ficha?.ultimo_contacto, ahoraMs),
  };
}