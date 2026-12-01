export function obtenerCliente() {
  return window.HidroAuth?.cliente ?? null;
}

/**
 * Crea el canal filtrado por dispositivo.
 * @param {object} o
 * @param {string} o.dispositivoId
 * @param {(tabla:string, fila:object)=>void} o.alInsertar  aviso de nueva lectura o alerta
 * @param {()=>void} o.alSuscribir  suscripción (re)establecida: recuperar la ventana completa
 * @param {(estado:string)=>void} o.alCambiarEstado  'sin_configurar' | 'conectando' | 'conectado' | 'error'
 */
export function crearCanal({ dispositivoId, alInsertar, alSuscribir, alCambiarEstado }) {
  const supabase = obtenerCliente();
  let canal = null;

  const conectar = () => {
    if (!supabase) {
      alCambiarEstado("sin_configurar");
      return;
    }
    if (canal) return;
    alCambiarEstado("conectando");
    const filtro = `dispositivo_id=eq.${dispositivoId}`;
    canal = supabase
      .channel(`tablero-${dispositivoId}`)
      .on("postgres_changes", { event: "INSERT", schema: "public", table: "lecturas", filter: filtro }, (carga) =>
        alInsertar("lecturas", carga.new),
      )
      .on("postgres_changes", { event: "INSERT", schema: "public", table: "alertas", filter: filtro }, (carga) =>
        alInsertar("alertas", carga.new),
      )
      .subscribe((estado) => {
        if (estado === "SUBSCRIBED") {
          alCambiarEstado("conectado");
          alSuscribir(); 
        } else if (estado === "CHANNEL_ERROR" || estado === "TIMED_OUT" || estado === "CLOSED") {
          alCambiarEstado("error"); 
        }
      });
  };

  return { conectar };
}
