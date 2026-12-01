// Cliente de Supabase y utilidades de sesion, compartidas por el login y el dashboard.
// Orden de carga: vendor/supabase-js, config-entorno.js, auth.js
(function () {
  const cfg = window.HIDROALERTA_CONFIG || {};
  const SUPABASE_URL = cfg.supabaseUrl;
  const SUPABASE_KEY = cfg.supabasePublishableKey;

  const PAGINA_LOGIN = '/';
  const PAGINA_DASHBOARD = '/interfaces/dashboard.html'; // cambia dashboard.html por el nombre real de tu archivo en interfaces/

  if (!SUPABASE_URL || !SUPABASE_KEY) {
    console.error('HidroAlerta: falta SUPABASE_URL o SUPABASE_PUBLISHABLE_KEY (revisa el .env y reinicia el servidor).');
    return; // window.HidroAuth queda sin definir; el login lo avisa en pantalla
  }

  const cliente = window.supabase.createClient(SUPABASE_URL, SUPABASE_KEY, {
    auth: { persistSession: true, autoRefreshToken: true },
  });

  // Devuelve el usuario validado contra Supabase, o null.
  // Si la sesion guardada ya no es valida, la limpia para evitar ciclos de redireccion.
  async function usuario() {
    const { data, error } = await cliente.auth.getUser();
    if (error || !data || !data.user) {
      await cliente.auth.signOut({ scope: 'local' });
      return null;
    }
    return data.user;
  }

  async function cerrarSesion() {
    await cliente.auth.signOut();
    location.replace(PAGINA_LOGIN);
  }

  window.HidroAuth = { cliente, usuario, cerrarSesion, PAGINA_LOGIN, PAGINA_DASHBOARD };
})();