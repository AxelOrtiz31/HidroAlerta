// Cliente público de Supabase Auth. La clave llega del servidor y nunca se
// incluye en el repositorio. No se acepta una service_role/secret key.
(function () {
  const configuracion = window.HIDROALERTA_CONFIG || {};
  const url = configuracion.supabaseUrl;
  const clave = configuracion.supabasePublishableKey;
  const paginaLogin = "/";
  const paginaDashboard = "/interfaces/dashboard.html";
  const supabaseDisponible = Boolean(
    window.supabase?.createClient &&
    typeof url === "string" && url.startsWith("https://") &&
    typeof clave === "string" && clave.length > 0
  );

  const cliente = supabaseDisponible
    ? window.supabase.createClient(url, clave, {
        auth: { persistSession: true, autoRefreshToken: true, detectSessionInUrl: true },
      })
    : null;

  function crearClienteRegistro() {
    if (!supabaseDisponible) return null;
    // El alta recibe una sesión cuando Confirm email está apagado. Aislarla
    // impide que el formulario de registro la persista o la reutilice.
    return window.supabase.createClient(url, clave, {
      auth: {
        persistSession: false,
        autoRefreshToken: false,
        detectSessionInUrl: false,
      },
    });
  }

  async function usuario() {
    if (!cliente) return null;
    const { data, error } = await cliente.auth.getUser();
    if (error) {
      if (error.name === "AuthSessionMissingError" || error.status === 401) {
        await cliente.auth.signOut({ scope: "local" });
        return null;
      }
      throw error;
    }
    return data?.user || null;
  }

  async function cerrarSesion() {
    if (!cliente) return;
    const { error } = await cliente.auth.signOut();
    if (error) throw error;
    location.replace(paginaLogin);
  }

  window.HidroAuth = {
    cliente,
    crearClienteRegistro,
    disponible: supabaseDisponible,
    usuario,
    cerrarSesion,
    PAGINA_LOGIN: paginaLogin,
    PAGINA_DASHBOARD: paginaDashboard,
  };
})();
