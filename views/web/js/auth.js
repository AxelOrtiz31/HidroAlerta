// Cliente público de Supabase Auth. La clave llega del servidor y nunca se
// incluye en el repositorio. No se acepta una service_role/secret key.
(function () {
  const configuracion = window.HIDROALERTA_CONFIG || {};
  const url = configuracion.supabaseUrl;
  const clave = configuracion.supabasePublishableKey;
  const paginaLogin = "/";
  const paginaDashboard = "/interfaces/dashboard.html";
  const paginaCambioContrasena = "/cambiar-contrasena.html";
  const paginaUsuarios = "/admin-usuarios.html";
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

  async function solicitarCuenta(ruta, { method = "GET", body } = {}) {
    if (!cliente) throw new Error("El servicio de autenticación no está configurado.");
    const { data, error: errorSesion } = await cliente.auth.getSession();
    const token = data?.session?.access_token;
    if (errorSesion || !token) throw new Error("La sesión venció. Inicia sesión de nuevo.");

    const respuesta = await fetch(`/api/v1${ruta}`, {
      method,
      headers: {
        Accept: "application/json",
        Authorization: `Bearer ${token}`,
        ...(body ? { "Content-Type": "application/json" } : {}),
      },
      cache: "no-store",
      ...(body ? { body: JSON.stringify(body) } : {}),
    });
    let datos = {};
    try { datos = await respuesta.json(); } catch { /* cuerpo vacío */ }
    if (!respuesta.ok) {
      const mensaje = typeof datos.detail === "string" ? datos.detail : `Solicitud rechazada (${respuesta.status}).`;
      const error = new Error(mensaje);
      error.status = respuesta.status;
      throw error;
    }
    return datos;
  }

  async function obtenerCuenta() {
    return solicitarCuenta("/cuenta");
  }

  async function cambiarContrasena(contrasena) {
    return solicitarCuenta("/cuenta/contrasena", { method: "POST", body: { contrasena } });
  }

  async function listarUsuarios() {
    return solicitarCuenta("/admin/usuarios");
  }

  async function crearUsuario(nombre, correo) {
    return solicitarCuenta("/admin/usuarios", { method: "POST", body: { nombre, correo } });
  }

  window.HidroAuth = {
    cliente,
    disponible: supabaseDisponible,
    usuario,
    cerrarSesion,
    obtenerCuenta,
    cambiarContrasena,
    listarUsuarios,
    crearUsuario,
    PAGINA_LOGIN: paginaLogin,
    PAGINA_DASHBOARD: paginaDashboard,
    PAGINA_CAMBIO_CONTRASENA: paginaCambioContrasena,
    PAGINA_USUARIOS: paginaUsuarios,
  };
})();
