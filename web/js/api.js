
const config = () => window.HIDROALERTA_CONFIG;

export class ErrorConsulta extends Error {
  constructor(mensaje, ruta) {
    super(mensaje);
    this.ruta = ruta;
  }
}

async function obtener(ruta) {
  const { apiBase, tiempoMaximoConsultaMs } = config();
  const control = new AbortController();
  const temporizador = setTimeout(() => control.abort(), tiempoMaximoConsultaMs);
  let respuesta;
  try {
    respuesta = await fetch(`${apiBase}${ruta}`, {
      headers: { Accept: "application/json" },
      cache: "no-store",
      signal: control.signal,
    });
  } catch (error) {
    const motivo = error.name === "AbortError" ? "sin respuesta del servidor" : "no se pudo conectar con el servidor";
    throw new ErrorConsulta(`${motivo} (${ruta})`, ruta);
  } finally {
    clearTimeout(temporizador);
  }
  if (!respuesta.ok) throw new ErrorConsulta(`HTTP ${respuesta.status} en ${ruta}`, ruta);
  const fecha = Date.parse(respuesta.headers.get("Date") || "");
  return { datos: await respuesta.json(), fechaServidorMs: Number.isFinite(fecha) ? fecha : null };
}

export async function consultarTablero(dispositivoId, minutos) {
  const base = `/estaciones/${encodeURIComponent(dispositivoId)}`;
  const [ficha, lecturas, alertas] = await Promise.all([
    obtener(base),
    obtener(`${base}/lecturas?minutos=${minutos}`),
    obtener(`${base}/alertas?minutos=${minutos}`),
  ]);
  return {
    ficha: ficha.datos,
    lecturas: Array.isArray(lecturas.datos) ? lecturas.datos : [],
    alertas: Array.isArray(alertas.datos) ? alertas.datos : [],
    fechaServidorMs: ficha.fechaServidorMs,
  };
}