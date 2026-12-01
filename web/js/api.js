
const config = () => window.HIDROALERTA_CONFIG;

export class ErrorConsulta extends Error {
  constructor(mensaje, ruta) {
    super(mensaje);
    this.ruta = ruta;
  }
}

async function obtener(ruta, accessToken) {
  const { apiBase, tiempoMaximoConsultaMs } = config();
  const control = new AbortController();
  const temporizador = setTimeout(() => control.abort(), tiempoMaximoConsultaMs);
  let respuesta;
  try {
    respuesta = await fetch(`${apiBase}${ruta}`, {
      headers: {
        Accept: "application/json",
        Authorization: `Bearer ${accessToken}`,
      },
      cache: "no-store",
      signal: control.signal,
    });
  } catch (error) {
    const motivo = error.name === "AbortError" ? "sin respuesta del servidor" : "no se pudo conectar con el servidor";
    throw new ErrorConsulta(`${motivo} (${ruta})`, ruta);
  } finally {
    clearTimeout(temporizador);
  }
  if (respuesta.status === 401) {
    throw new ErrorConsulta("La sesión venció. Inicia sesión de nuevo.", ruta);
  }
  if (!respuesta.ok) throw new ErrorConsulta(`HTTP ${respuesta.status} en ${ruta}`, ruta);
  const fecha = Date.parse(respuesta.headers.get("Date") || "");
  return { datos: await respuesta.json(), fechaServidorMs: Number.isFinite(fecha) ? fecha : null };
}

export async function consultarTablero(dispositivoId, minutos) {
  const cliente = window.HidroAuth?.cliente;
  if (!cliente) {
    throw new ErrorConsulta("El servicio de autenticación no está configurado.", "/sesion");
  }

  let sesion;
  try {
    const { data, error } = await cliente.auth.getSession();
    if (error) throw error;
    sesion = data?.session;
  } catch {
    throw new ErrorConsulta("No se pudo verificar la sesión.", "/sesion");
  }

  if (!sesion?.access_token) {
    throw new ErrorConsulta("Inicia sesión para consultar los datos.", "/sesion");
  }

  const base = `/estaciones/${encodeURIComponent(dispositivoId)}`;
  const [ficha, lecturas, alertas] = await Promise.all([
    obtener(base, sesion.access_token),
    obtener(`${base}/lecturas?minutos=${minutos}`, sesion.access_token),
    obtener(`${base}/alertas?minutos=${minutos}`, sesion.access_token),
  ]);
  return {
    ficha: ficha.datos,
    lecturas: Array.isArray(lecturas.datos) ? lecturas.datos : [],
    alertas: Array.isArray(alertas.datos) ? alertas.datos : [],
    fechaServidorMs: ficha.fechaServidorMs,
  };
}
