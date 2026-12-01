let cliente = null;

export function obtenerCliente() {
  if (cliente) return cliente;
  const { supabaseUrl, supabasePublishableKey } = window.HIDROALERTA_CONFIG;
  if (!supabaseUrl || !supabasePublishableKey || !window.supabase?.createClient) return null;
  cliente = window.supabase.createClient(supabaseUrl, supabasePublishableKey, {
    auth: { persistSession: true, autoRefreshToken: true },
  });
  return cliente;
}

/**
 * Crea el canal filtrado por dispositivo.
 * @param {object} o
 * @param {string} o.dispositivoId
 * @param {(tabla:string, fila:object)=>void} o.alInsertar  aviso de nueva lectura o alerta
 * @param {()=>void} o.alSuscribir  suscripción (re)establecida: recuperar la ventana completa
 * @param {(estado:string)=>void} o.alCambiarEstado  'sin_configurar' | 'conectando' | 'conectado' | 'desconectado' | 'error'
 */
export function crearCanal({ dispositivoId, alInsertar, alSuscribir, alCambiarEstado }) {
  const supabase = obtenerCliente();
  let canal = null;
  let manual = false;

  const conectar = () => {
    if (!supabase) {
      alCambiarEstado("sin_configurar");
      return;
    }
    if (canal) return;
    manual = false;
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
        } else if (estado === "CHANNEL_ERROR" || estado === "TIMED_OUT") {
          alCambiarEstado("error"); 
        } else if (estado === "CLOSED") {
          alCambiarEstado(manual ? "desconectado" : "error");
        }
      });
  };

  const desconectar = async () => {
    if (!canal) return;
    manual = true;
    const anterior = canal;
    canal = null;
    await supabase.removeChannel(anterior);
    alCambiarEstado("desconectado");
  };

  return { conectar, desconectar, configurado: Boolean(supabase), activo: () => Boolean(canal) };
}