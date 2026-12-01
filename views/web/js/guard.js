// El módulo de consultas espera esta verificación antes de inicializarse.
(function () {
  const auth = window.HidroAuth;
  const cuerpo = document.body;
  const aviso = document.getElementById("aviso-error");
  const textoAviso = document.getElementById("aviso-error-texto");
  let resolverCuenta;
  window.HIDRO_CUENTA_READY = new Promise((resolve) => { resolverCuenta = resolve; });

  function mostrarError(texto) {
    if (textoAviso) textoAviso.textContent = texto;
    if (aviso) aviso.hidden = false;
    cuerpo.classList.remove("verificando");
  }

  function prepararCierreSesion() {
    const boton = document.getElementById("boton-sesion");
    if (!boton || boton.dataset.cierreConfigurado === "true") return;
    boton.textContent = "Cerrar sesión";
    boton.dataset.cierreConfigurado = "true";
    document.addEventListener("click", async (evento) => {
      if (!evento.target.closest("#boton-sesion")) return;
      evento.preventDefault();
      evento.stopImmediatePropagation();
      boton.disabled = true;
      try {
        await auth.cerrarSesion();
      } catch {
        boton.disabled = false;
        mostrarError("No se pudo cerrar la sesión. Inténtalo de nuevo.");
      }
    }, true);
  }

  async function verificarSesion() {
    if (!auth?.disponible) {
      location.replace(auth?.PAGINA_LOGIN || "/");
      resolverCuenta(null);
      return;
    }
    try {
      const usuario = await auth.usuario();
      if (!usuario) {
        location.replace(auth.PAGINA_LOGIN);
        resolverCuenta(null);
        return;
      }
      prepararCierreSesion();

      const cuenta = await auth.obtenerCuenta();
      if (!["administrador", "cliente"].includes(cuenta?.rol)) {
        await auth.cliente.auth.signOut({ scope: "local" });
        location.replace(auth.PAGINA_LOGIN);
        resolverCuenta(null);
        return;
      }
      if (cuenta.debe_cambiar_contrasena) {
        location.replace(auth.PAGINA_CAMBIO_CONTRASENA);
        resolverCuenta(null);
        return;
      }
      if (cuenta.rol === "administrador") {
        location.replace(auth.PAGINA_USUARIOS);
        resolverCuenta(null);
        return;
      }

      const config = window.HIDROALERTA_CONFIG || (window.HIDROALERTA_CONFIG = {});
      if (cuenta.rol === "cliente") {
        if (typeof cuenta.dispositivo_id !== "string" || !cuenta.dispositivo_id.trim()) {
          mostrarError("Tu cuenta no tiene una estación asignada. Contacta al administrador.");
          resolverCuenta(null);
          return;
        }
        config.dispositivoId = cuenta.dispositivo_id;
      }

      const etiqueta = document.getElementById("sesion-estado");
      const rolVisible = cuenta.rol === "administrador" ? "Administrador" : "Cliente";
      if (etiqueta) etiqueta.textContent = `${usuario.email || "Sesión activa"} · ${rolVisible}`;
      cuerpo.classList.remove("verificando");
      resolverCuenta(cuenta);
    } catch (error) {
      if (error.status === 401) {
        await auth.cliente.auth.signOut({ scope: "local" }).catch(() => {});
        location.replace(auth.PAGINA_LOGIN);
        resolverCuenta(null);
        return;
      }
      mostrarError(error.message || "No se pudo verificar la cuenta. Comprueba tu conexión e inténtalo de nuevo.");
      resolverCuenta(null);
    }
  }

  if (auth?.cliente) {
    auth.cliente.auth.onAuthStateChange((evento) => {
      if (evento === "SIGNED_OUT") location.replace(auth.PAGINA_LOGIN);
    });
  }

  window.addEventListener("pageshow", (evento) => {
    if (evento.persisted) verificarSesion();
  });
  verificarSesion();
})();
