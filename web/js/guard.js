// Protege el tablero y controla el cierre de sesión.
(function () {
  const auth = window.HidroAuth;
  const cuerpo = document.body;
  const aviso = document.getElementById("aviso-error");
  const textoAviso = document.getElementById("aviso-error-texto");

  function mostrarError(texto) {
    if (textoAviso) textoAviso.textContent = texto;
    if (aviso) aviso.hidden = false;
    cuerpo.classList.remove("verificando");
  }

  async function verificarSesion() {
    if (!auth?.disponible) {
      location.replace(auth?.PAGINA_LOGIN || "/");
      return;
    }
    try {
      const usuario = await auth.usuario();
      if (!usuario) {
        location.replace(auth.PAGINA_LOGIN);
        return;
      }
      const etiqueta = document.getElementById("sesion-estado");
      if (etiqueta) etiqueta.textContent = usuario.email || "Sesión activa";
      const boton = document.getElementById("boton-sesion");
      if (boton) {
        boton.textContent = "Cerrar sesión";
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
      cuerpo.classList.remove("verificando");
    } catch {
      mostrarError("No se pudo verificar la sesión. Comprueba tu conexión e inténtalo de nuevo.");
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
