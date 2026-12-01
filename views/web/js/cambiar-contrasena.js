(async function () {
  const auth = window.HidroAuth;
  const formulario = document.getElementById("formulario-cambio");
  const nueva = document.getElementById("nueva-contrasena");
  const repetir = document.getElementById("repetir-contrasena");
  const mensaje = document.getElementById("mensaje-cambio");
  const boton = document.getElementById("boton-cambio");
  const accesoManual = document.getElementById("acceso-manual");
  let correoSesion = "";

  if (!auth?.disponible) {
    location.replace("/");
    return;
  }
  try {
    const usuario = await auth.usuario();
    if (!usuario) {
      location.replace("/");
      return;
    }
    correoSesion = (usuario.email || "").trim();
    const cuenta = await auth.obtenerCuenta();
    if (!cuenta.debe_cambiar_contrasena) {
      location.replace(cuenta.rol === "administrador" ? auth.PAGINA_USUARIOS : auth.PAGINA_DASHBOARD);
      return;
    }
  } catch (error) {
    mensaje.textContent = error.message || "No se pudo verificar la cuenta.";
    return;
  }

  document.getElementById("cerrar-sesion-cambio").addEventListener("click", async () => {
    try { await auth.cerrarSesion(); }
    catch { mensaje.textContent = "No se pudo cerrar la sesión. Inténtalo de nuevo."; }
  });

  formulario.addEventListener("submit", async (evento) => {
    evento.preventDefault();
    mensaje.dataset.tipo = "error";
    if (nueva.value.length < 12) {
      mensaje.textContent = "La contraseña debe tener al menos 12 caracteres.";
      return;
    }
    if (nueva.value !== repetir.value) {
      mensaje.textContent = "Las contraseñas no coinciden.";
      return;
    }
    boton.disabled = true;
    boton.textContent = "Guardando…";
    let contrasenaNueva = nueva.value;
    let actualizada = false;
    try {
      if (!correoSesion) throw new Error("No se encontró el correo de esta cuenta. Cierra sesión y vuelve a entrar.");
      await auth.cambiarContrasena(contrasenaNueva);
      actualizada = true;
      nueva.value = "";
      repetir.value = "";
      const { data: acceso, error: errorAcceso } = await auth.cliente.auth.signInWithPassword({ email: correoSesion, password: contrasenaNueva });
      if (errorAcceso || !acceso?.session) {
        await auth.cliente.auth.signOut({ scope: "local" }).catch(() => {});
        mensaje.dataset.tipo = "error";
        mensaje.textContent = "La contraseña se guardó, pero no se pudo abrir una sesión. Inicia sesión con la nueva contraseña.";
        accesoManual.href = "/?contrasena=actualizada&reingreso=1";
        accesoManual.hidden = false;
        boton.disabled = true;
        boton.textContent = "Contraseña guardada";
        return;
      }
      mensaje.dataset.tipo = "exito";
      mensaje.textContent = "Contraseña actualizada. Abriendo el tablero…";
      location.replace(auth.PAGINA_DASHBOARD);
    } catch (error) {
      if (actualizada) {
        await auth.cliente.auth.signOut({ scope: "local" }).catch(() => {});
        mensaje.dataset.tipo = "error";
        mensaje.textContent = "La contraseña se guardó, pero no se pudo abrir una sesión. Inicia sesión con la nueva contraseña.";
        accesoManual.href = "/?contrasena=actualizada&reingreso=1";
        accesoManual.hidden = false;
        boton.disabled = true;
        boton.textContent = "Contraseña guardada";
      } else {
        mensaje.textContent = error.message || "No se pudo actualizar la contraseña.";
        boton.disabled = false;
        boton.textContent = "Guardar contraseña";
      }
    } finally {
      contrasenaNueva = "";
      nueva.value = "";
      repetir.value = "";
    }
  });
})();
