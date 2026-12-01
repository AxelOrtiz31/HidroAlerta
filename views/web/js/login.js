(async function () {
  const A = window.HidroAuth;
  const form = document.getElementById("formulario-login");
  const correo = document.getElementById("correo");
  const clave = document.getElementById("contrasena");
  const mensaje = document.getElementById("mensaje");
  const boton = document.getElementById("boton-entrar");

  if (!A?.disponible) {
    mensaje.textContent = "El servicio de inicio de sesión no está configurado. Contacta al equipo del sistema.";
    boton.disabled = true;
    return;
  }

  function mostrarDestino(cuenta) {
    if (!cuenta || !["administrador", "cliente"].includes(cuenta.rol)) {
      throw new Error("La cuenta no tiene un rol de acceso válido. Contacta al administrador.");
    }
    const destino = cuenta.debe_cambiar_contrasena
      ? A.PAGINA_CAMBIO_CONTRASENA
      : cuenta.rol === "administrador" ? A.PAGINA_USUARIOS : A.PAGINA_DASHBOARD;
    location.replace(destino);
  }

  const parametros = new URLSearchParams(location.search);
  const reingreso = parametros.get("reingreso") === "1";
  if (parametros.get("contrasena") === "actualizada") {
    mensaje.textContent = "Contraseña actualizada. Inicia sesión con tu nueva contraseña.";
  }
  if (!reingreso) {
    try {
      if (await A.usuario()) mostrarDestino(await A.obtenerCuenta());
    } catch (error) {
      mensaje.textContent = error.message || "No se pudo verificar la sesión. Comprueba tu conexión e inténtalo de nuevo.";
    }
  }

  form.addEventListener("submit", async (evento) => {
    evento.preventDefault();
    mensaje.textContent = "";
    if (!correo.value.trim() || !clave.value) {
      mensaje.textContent = "Escribe tu correo y tu contraseña.";
      return;
    }
    boton.disabled = true;
    boton.textContent = "Verificando…";
    try {
      const { error } = await A.cliente.auth.signInWithPassword({
        email: correo.value.trim(),
        password: clave.value,
      });
      if (error) {
        mensaje.textContent = error.message?.toLowerCase().includes("invalid login credentials")
          ? "Correo o contraseña incorrectos."
          : "No se pudo iniciar sesión. Revisa tus datos e inténtalo de nuevo.";
        clave.select();
        return;
      }

      const cuenta = await A.obtenerCuenta();
      mostrarDestino(cuenta);
    } catch (error) {
      mensaje.textContent = error.message || "No se pudo conectar con el servicio de acceso.";
    } finally {
      boton.disabled = false;
      boton.textContent = "Iniciar sesión";
    }
  });
})();
