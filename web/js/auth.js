// Cliente de Supabase y utilidades de sesion, compartidas por el login y el dashboard.
// Debe cargarse DESPUES de vendor/supabase-js-*.umd.js
(function () {
  // Usa los mismos valores que ya tienes en config-entorno.js / js/config.js.
  // La anon key es publica; NUNCA pongas aqui la service role key.
  const SUPABASE_URL = 'https://TU-PROYECTO.supabase.co';
  const SUPABASE_ANON_KEY = 'TU_ANON_KEY';

  const PAGINA_LOGIN = 'index.html';
  const PAGINA_DASHBOARD = 'dashboard.html'; // el nombre al que renombres tu index actual

  const cliente = window.supabase.createClient(SUPABASE_URL, SUPABASE_ANON_KEY, {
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
