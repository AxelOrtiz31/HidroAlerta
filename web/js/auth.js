// Cliente de Supabase y utilidades de sesion, compartidas por el login y el dashboard.
// Debe cargarse DESPUES de vendor/supabase-js-*.umd.js
(function () {
  // La URL y la clave publica llegan desde /config-entorno.js (FastAPI + .env).
  // Esa pagina debe cargarse ANTES que este archivo.
  const cfg = window.HIDROALERTA_CONFIG || {};
  const SUPABASE_URL = cfg.supabaseUrl;
  const SUPABASE_KEY = cfg.supabasePublishableKey;

  if (!SUPABASE_URL || !SUPABASE_KEY) {
    console.error('Falta SUPABASE_URL o SUPABASE_PUBLISHABLE_KEY en el archivo .env');
  }

  const PAGINA_LOGIN = 'index.html';
  const PAGINA_DASHBOARD = 'dashboard.html'; // el nombre al que renombres tu index actual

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