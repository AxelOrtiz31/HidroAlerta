// Tablero HidroAlerta · orquestación de consultas, Realtime, sondeo y vista.
import { consultarSimulacion, consultarTablero } from "./api.js";
import { crearCanal } from "./realtime.js";
import { crearGraficas, INDICADORES } from "./graficas.js";
import { ESTADOS, antiguedadSegundos, calcularEstado, deduplicar, resumenTablero } from "./kpi.js";
import { descargarCsv } from "./reporte.js";

const config = window.HIDROALERTA_CONFIG;
const $ = (id) => document.getElementById(id);

const zona = Intl.DateTimeFormat().resolvedOptions().timeZone;
const desfase = (() => {
  const minutos = -new Date().getTimezoneOffset();
  const signo = minutos >= 0 ? "+" : "−";
  const abs = Math.abs(minutos);
  return `UTC${signo}${String(Math.floor(abs / 60)).padStart(2, "0")}:${String(abs % 60).padStart(2, "0")}`;
})();
const fmtHora = new Intl.DateTimeFormat("es-MX", { hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: false });
const fmtFechaHora = new Intl.DateTimeFormat("es-MX", { dateStyle: "short", timeStyle: "medium", hour12: false });
const fmtNumero = (valor, decimales) =>
  new Intl.NumberFormat("es-MX", { minimumFractionDigits: decimales, maximumFractionDigits: decimales }).format(valor);
const hora = (iso) => (iso ? fmtHora.format(new Date(iso)) : "—");
const fechaHora = (iso) => (iso ? fmtFechaHora.format(new Date(iso)) : "—");

function hace(segundos) {
  if (segundos === null) return "Sin datos";
  if (segundos < 60) return `hace ${segundos} s`;
  const min = Math.floor(segundos / 60);
  if (min < 60) return `hace ${min} min ${segundos % 60} s`;
  return `hace ${Math.floor(min / 60)} h ${min % 60} min`;
}

const estado = {
  minutos: 5,
  hasta: null,
  generacion: 0,
  datos: null,
  desfaseServidorMs: 0,
  ultimaExitoMs: null,
  ultimoError: null,
  enCurso: false,
  pendiente: false,
};
const ahora = () => Date.now() + estado.desfaseServidorMs;

async function solicitarActualizacion() {
  if (estado.enCurso) {
    estado.pendiente = true;
    return;
  }
  estado.enCurso = true;
  try {
    do {
      estado.pendiente = false;
      await ciclo();
    } while (estado.pendiente);
  } finally {
    estado.enCurso = false;
  }
}

async function ciclo() {
  const generacion = estado.generacion;
  const minutos = estado.minutos;
  const hasta = estado.hasta;
  try {
    const respuesta = await consultarTablero(config.dispositivoId, minutos, hasta);
    if (generacion !== estado.generacion) return;
    if (respuesta.fechaServidorMs) estado.desfaseServidorMs = respuesta.fechaServidorMs - Date.now();
    estado.datos = {
      ficha: respuesta.ficha,
      lecturas: deduplicar(respuesta.lecturas),
      alertas: deduplicar(respuesta.alertas),
      minutos,
      hasta,
    };
    estado.ultimaExitoMs = Date.now();
    estado.ultimoError = null;
    pintarTodo();
  } catch (error) {
    if (generacion !== estado.generacion) return;
    estado.ultimoError = { mensaje: error.message, en: Date.now() };
    pintarConsulta();
    pintarReloj();
  }
}

let graficas = null;
let huecos = {};

function pintarTodo() {
  pintarFicha();
  pintarIndicadores();
  pintarTendencias();
  pintarConsulta();
  pintarReloj();
}

function pintarFicha() {
  const ficha = estado.datos?.ficha;
  const fuente = ficha?.fuente;
  $("fuente-nombre").textContent = fuente?.nombre || "Sin datos";
  $("fuente-id").textContent = fuente?.id || "—";
  $("fuente-ubicacion").textContent = fuente?.ubicacion || "—";
  $("fuente-tipo").textContent = fuente?.tipo || "—";
  $("fuente-caracteristicas").textContent = fuente?.caracteristicas || "—";
  $("estacion-id").textContent = ficha?.dispositivo_id || config.dispositivoId;
  $("dispositivo-procedencia").textContent = ficha?.dispositivo_id || config.dispositivoId;
}

function pintarIndicadores() {
  const lectura = estado.datos?.ficha?.ultima_lectura || null;
  for (const indicador of INDICADORES) {
    const tarjeta = document.querySelector(`.indicador[data-campo="${indicador.campo}"]`);
    const valor = lectura?.[indicador.campo];
    const hayValor = typeof valor === "number" && Number.isFinite(valor);
    const fuera = indicador.campo === "nivel_cm"
      ? hayValor && valor >= config.limitesDemo.nivel_cm.max
      : lectura?.fuera_de_rango?.includes(indicador.campo);
    tarjeta.dataset.vacio = String(!hayValor);
    tarjeta.dataset.fuera = String(Boolean(fuera));
    const unidad = indicador.unidad === "adimensional" ? "" : `<small>${indicador.unidad}</small>`;
    tarjeta.querySelector(".indicador__valor").innerHTML = hayValor
      ? `<span class="valor">${fmtNumero(valor, indicador.decimales)}</span>${unidad}`
      : `<span class="valor">Sin datos</span>`;
  }
  const nota = $("nota-clasificacion");
  if (lectura) {
    const clase = lectura.clase_ml === "atipica" ? "atípica" : lectura.clase_ml === "habitual" ? "habitual" : "sin clasificar";
    nota.textContent =
      `Última muestra ${lectura.lectura_id}: clase ${clase}` +
      (lectura.version_modelo ? ` según el modelo ${lectura.version_modelo}` : "") +
      (lectura.version_perfil ? ` · perfil ${lectura.version_perfil}` : "") +
      ". La clasificación corresponde al modelo y la versión registrados para esa lectura.";
  } else {
    nota.textContent = "";
  }
}

function pintarTendencias() {
  const datos = estado.datos;
  if (!datos) return;
  const r = resumenTablero({ ficha: datos.ficha, lecturas: datos.lecturas, alertas: datos.alertas, ahoraMs: ahora() });

  const pintarPct = (k, idValor, idFraccion, sufijo, sinDatos = "Sin lecturas en el periodo") => {
    $(idValor).textContent = k ? `${fmtNumero(k.porcentaje, k.porcentaje % 1 === 0 ? 0 : 1)} %` : "Sin datos";
    $(idFraccion).textContent = k ? `${k.numerador} de ${k.denominador} ${sufijo}` : sinDatos;
  };
  pintarPct(r.fueraDeRango, "kpi-fuera", "kpi-fuera-fraccion", "lecturas válidas");
  const sinEvaluaciones = r.lecturasEnVentana > 0 ? "Ninguna lectura evaluada por el modelo" : undefined;
  pintarPct(r.atipicas, "kpi-atipicas", "kpi-atipicas-fraccion", "lecturas evaluadas", sinEvaluaciones);
  $("kpi-alertas").textContent = String(r.pendientes.length);
  $("kpi-lecturas").textContent = String(r.lecturasEnVentana);
  $("grafica-nivel-vacio").hidden = datos.lecturas.some((lectura) => Number.isFinite(lectura.nivel_cm));

  if (graficas) {
    const fin = datos.hasta ? Date.parse(datos.hasta) : ahora();
    huecos = graficas.actualizar(datos.lecturas, fin - datos.minutos * 60_000, fin);
    const totalHuecos = Math.max(0, ...Object.entries(huecos)
      .filter(([campo]) => campo !== "nivel_cm").map(([, cantidad]) => cantidad));
    $("kpi-huecos").textContent =
      r.lecturasEnVentana === 0 ? `ventana de ${datos.minutos} min` : `${totalHuecos} ${totalHuecos === 1 ? "hueco" : "huecos"} > 7,5 s · ventana de ${datos.minutos} min`;
  }

  pintarAlertas(datos.alertas);
}

function pintarAlertas(alertas) {
  const lista = $("lista-alertas");
  const ordenadas = deduplicar(alertas).sort((a, b) => Date.parse(b.capturada_en) - Date.parse(a.capturada_en));
  $("alertas-vacio").hidden = ordenadas.length > 0;
  lista.replaceChildren(
    ...ordenadas.map((a) => {
      const li = document.createElement("li");
      li.className = "alerta";
      li.dataset.prioridad = a.prioridad;
      const prioridad = document.createElement("span");
      prioridad.className = "alerta__prioridad";
      prioridad.textContent = a.prioridad === "alta" ? "Alta" : a.prioridad === "revision" ? "Revisión" : a.prioridad;
      const cabecera = document.createElement("p");
      cabecera.className = "alerta__cabecera";
      cabecera.textContent = `${fechaHora(a.capturada_en)} · ${a.ubicacion || a.fuente_id || ""}`;
      const motivos = document.createElement("ul");
      motivos.className = "alerta__motivos";
      for (const m of a.motivos || []) {
        const item = document.createElement("li");
        item.textContent = m;
        motivos.append(item);
      }
      const meta = document.createElement("p");
      meta.className = "alerta__meta";
      const est = a.estado === "pendiente" ? "Pendiente" : a.estado;
      const indicadores = (a.indicadores || []).map((campo) =>
        INDICADORES.find((indicador) => indicador.campo === campo)?.titulo ?? campo);
      meta.textContent = `Indicadores: ${indicadores.join(", ") || "—"} · Estado: ${est} · Lectura ${a.lectura_id}`;
      li.append(prioridad, cabecera, motivos, meta);
      return li;
    }),
  );
}

function pintarConsulta() {
  const texto = $("estado-consulta");
  const aviso = $("aviso-error");
  if (estado.ultimoError) {
    aviso.hidden = false;
    $("aviso-error-texto").textContent = `${fmtHora.format(new Date(estado.ultimoError.en))} · ${estado.ultimoError.mensaje}.`;
    texto.textContent = estado.ultimaExitoMs
      ? `Última consulta exitosa ${fmtHora.format(new Date(estado.ultimaExitoMs))}`
      : "Sin consultas exitosas";
  } else {
    aviso.hidden = true;
    texto.textContent = estado.ultimaExitoMs
      ? `Actualizado ${fmtHora.format(new Date(estado.ultimaExitoMs))} · periodo ${estado.minutos} min${estado.hasta ? ` hasta ${fmtFechaHora.format(new Date(estado.hasta))} (hora local)` : " · en vivo"}`
      : "Consultando…";
  }
}

function pintarReloj() {
  const ficha = estado.datos?.ficha;
  const t = ahora();
  const est = calcularEstado(ficha);
  const consultaFallida = Boolean(estado.ultimoError);
  $("tarjeta-estado").dataset.estado = consultaFallida ? "sin_datos" : est;
  $("estacion-estado").textContent = consultaFallida
    ? (ficha ? `Último estado conocido · ${ESTADOS[est]}` : "Sin confirmar")
    : ESTADOS[est];

  const detalle = $("estacion-detalle");
  const conFallo = est === "fallo" ? ficha?.detalle || "diagnóstico de fallo recibido" : null;
  detalle.hidden = !conFallo;
  detalle.textContent = conFallo ? `Diagnóstico: ${conFallo}` : "";

  $("estacion-contacto").textContent = ficha?.ultimo_contacto
    ? `${hora(ficha.ultimo_contacto)} (${hace(antiguedadSegundos(ficha.ultimo_contacto, t))})`
    : "Sin datos";
  const captura = ficha?.ultima_lectura?.capturada_en;
  $("estacion-captura").textContent = captura ? `${hora(captura)} (${hace(antiguedadSegundos(captura, t))})` : "Sin datos";

  const total = ficha ? 1 : 0;
  $("estacion-recuento").textContent = consultaFallida
    ? "Sin actualizar"
    : ficha ? `${ESTADOS[est]}: 1 de ${total} registrada` : "Sin datos";

  for (const tarjeta of document.querySelectorAll(".indicador")) {
    const nivelSinDato = tarjeta.dataset.campo === "nivel_cm" && tarjeta.dataset.vacio === "true";
    tarjeta.querySelector(".indicador__meta").textContent = captura && !nivelSinDato
      ? `Captura ${hora(captura)} · ${hace(antiguedadSegundos(captura, t))}`
      : "—";
  }
}

function prepararSimulacion() {
  const boton = $("boton-simulacion");
  const indicador = $("simulacion-estado");
  const aviso = $("simulacion-error");
  let activa = null;
  let consultando = false;
  let enviando = false;
  let revision = 0;
  let errorEstado = "";
  let errorAccion = "";

  function pintar() {
    boton.disabled = enviando || activa === null;
    boton.textContent = activa === null ? "Control no disponible" : activa ? "Apagar dispositivo" : "Encender dispositivo";
    const estadoActual = activa === null
      ? (consultando ? "Consultando generador…" : "Estado del generador sin confirmar")
      : activa ? "Generador encendido" : "Generador apagado";
    const textoEstado = enviando ? activa ? "Apagando…" : "Encendiendo…" : estadoActual;
    if (indicador.textContent !== textoEstado) indicador.textContent = textoEstado;
    const textoAviso = errorAccion || errorEstado;
    if (aviso.textContent !== textoAviso) aviso.textContent = textoAviso;
    aviso.hidden = !textoAviso;
  }

  async function actualizar() {
    if (consultando || enviando) return;
    const revisionActual = revision;
    consultando = true;
    if (activa === null) pintar();
    try {
      const respuesta = await consultarSimulacion(config.dispositivoId);
      if (revision === revisionActual) {
        activa = respuesta.activa;
        errorEstado = respuesta.error;
      }
    } catch (error) {
      if (revision === revisionActual) {
        activa = null;
        errorEstado = `No se pudo consultar el generador. ${error.message}`;
      }
    } finally {
      consultando = false;
      pintar();
    }
  }

  boton.addEventListener("click", async () => {
    if (enviando || activa === null) return;
    const accion = activa ? "detener" : "iniciar";
    revision += 1;
    enviando = true;
    errorAccion = "";
    pintar();
    try {
      const respuesta = await consultarSimulacion(config.dispositivoId, accion);
      activa = respuesta.activa;
      errorEstado = respuesta.error;
    } catch (error) {
      activa = null;
      errorAccion = `No se pudo ${accion === "iniciar" ? "encender" : "apagar"} el generador. ${error.message}`;
    } finally {
      enviando = false;
      pintar();
    }
    solicitarActualizacion();
    actualizar();
  });

  return actualizar;
}

function iniciar() {
  $("zona-horaria").textContent = `Hora local: ${zona} (${desfase})`;
  if (window.Chart) {
    graficas = crearGraficas(
      Object.fromEntries(INDICADORES.map((i) => [i.campo, $(`grafica-${i.campo}`)])),
      config.limitesDemo,
    );
  }

  // Periodo 5/15 min
  for (const radio of document.querySelectorAll('input[name="periodo"]')) {
    radio.addEventListener("change", () => {
      estado.minutos = Number(radio.value);
      estado.generacion += 1;
      $("estado-consulta").textContent = `Consultando periodo de ${estado.minutos} min…`;
      solicitarActualizacion();
    });
  }

  const hastaInput = $("hasta-periodo");
  function aplicarVentana() {
    const valor = hastaInput.value;
    if (valor) {
      const milisegundos = Date.parse(valor);
      if (!Number.isFinite(milisegundos)) {
        hastaInput.setCustomValidity("Elige una fecha y hora válidas.");
        hastaInput.reportValidity();
        return;
      }
      hastaInput.setCustomValidity("");
      estado.hasta = new Date(milisegundos).toISOString();
    } else {
      estado.hasta = null;
    }
    estado.generacion += 1;
    $("estado-consulta").textContent = estado.hasta
      ? `Consultando hasta ${fmtFechaHora.format(new Date(estado.hasta))}…`
      : "Consultando el periodo actual…";
    solicitarActualizacion();
  }
  $("aplicar-periodo").addEventListener("click", aplicarVentana);
  hastaInput.addEventListener("keydown", (evento) => {
    if (evento.key === "Enter") { evento.preventDefault(); aplicarVentana(); }
  });
  $("periodo-en-vivo").addEventListener("click", () => {
    hastaInput.value = "";
    estado.hasta = null;
    aplicarVentana();
  });

  // Reporte del periodo (WEB-4, parcial)
  $("boton-reporte").addEventListener("click", () => {
    if (!estado.datos) return;
    descargarCsv({ ...estado.datos, consultadoEn: new Date(estado.ultimaExitoMs).toISOString() });
  });

  // Realtime: cada aviso solicita una actualización; avisos cercanos se agrupan.
  const indicador = $("indicador-realtime");
  const etiquetas = {
    sin_configurar: "Realtime: sin configurar (solo sondeo)",
    conectando: "Realtime: conectando…",
    conectado: "Realtime: conectado",
    error: "Realtime: sin canal, reintentando (sondeo activo)",
  };
  let espera = null;
  const canal = crearCanal({
    dispositivoId: config.dispositivoId,
    alInsertar: () => {
      clearTimeout(espera);
      espera = setTimeout(solicitarActualizacion, 250);
    },
    alSuscribir: solicitarActualizacion,
    alCambiarEstado: (e) => {
      indicador.dataset.estado = e;
      indicador.textContent = etiquetas[e] || e;
    },
  });
  canal.conectar();

  // Sondeo de respaldo cada 5 s (estado y ventana aunque el sensor deje de emitir).
  const actualizarSimulacion = prepararSimulacion();
  actualizarSimulacion();
  solicitarActualizacion();
  setInterval(() => {
    actualizarSimulacion();
    solicitarActualizacion();
  }, config.intervaloSondeoMs);
  setInterval(pintarReloj, 1000);
  document.addEventListener("visibilitychange", () => {
    if (!document.hidden) {
      actualizarSimulacion();
      solicitarActualizacion();
    }
  });

}

iniciar();
