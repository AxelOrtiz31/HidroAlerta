(async function () {
  const auth = window.HidroAuth;
  const formulario = document.getElementById("formulario-usuario");
  const nombre = document.getElementById("usuario-nombre");
  const correo = document.getElementById("usuario-correo");
  const boton = document.getElementById("boton-crear-usuario");
  const mensaje = document.getElementById("mensaje-usuario");
  const filas = document.getElementById("filas-usuarios");
  const estadoListado = document.getElementById("estado-listado");
  const vacioUsuarios = document.getElementById("vacio-usuarios");
  const panelTemporal = document.getElementById("contrasena-temporal");
  const valorTemporal = document.getElementById("valor-temporal");
  const estadoCopia = document.getElementById("estado-copia");

  if (!auth?.disponible) { location.replace("/"); return; }
  try {
    if (!(await auth.usuario())) { location.replace("/"); return; }
    const cuenta = await auth.obtenerCuenta();
    if (cuenta.debe_cambiar_contrasena) { location.replace(auth.PAGINA_CAMBIO_CONTRASENA); return; }
    if (cuenta.rol !== "administrador") { location.replace(auth.PAGINA_DASHBOARD); return; }
  } catch (error) {
    estadoListado.textContent = error.message || "No se pudo validar la sesión.";
    return;
  }

  document.getElementById("boton-cerrar-admin").addEventListener("click", async () => {
    try { await auth.cerrarSesion(); }
    catch { mensaje.textContent = "No se pudo cerrar la sesión. Inténtalo de nuevo."; }
  });

  async function cargarUsuarios() {
    estadoListado.textContent = "Consultando cuentas…";
    try {
      const respuesta = await auth.listarUsuarios();
      const usuarios = Array.isArray(respuesta) ? respuesta : respuesta.usuarios;
      if (!Array.isArray(usuarios)) throw new Error("El servidor devolvió una lista de usuarios inválida.");
      filas.replaceChildren(...usuarios.map((usuario) => {
        const fila = document.createElement("tr");
        const asignado = Boolean(usuario.dispositivo_id);
        const cambioPendiente = Boolean(usuario.debe_cambiar_contrasena);
        const valores = [usuario.nombre || "—", usuario.correo || "—", usuario.dispositivo_id || "—"];
        for (const valor of valores) {
          const celda = document.createElement("td");
          celda.textContent = valor;
          fila.append(celda);
        }
        const estado = !asignado
          ? { etiqueta: "Sin estación", codigo: "sin-estacion" }
          : cambioPendiente
            ? { etiqueta: "Cambio pendiente", codigo: "pendiente" }
            : { etiqueta: "Habilitada", codigo: "habilitada" };
        const celdaEstado = document.createElement("td");
        const insignia = document.createElement("span");
        insignia.className = "estado-cuenta";
        insignia.dataset.estado = estado.codigo;
        insignia.textContent = estado.etiqueta;
        celdaEstado.append(insignia);
        fila.append(celdaEstado);
        return fila;
      }));
      const sinEstacion = usuarios.filter((usuario) => !usuario.dispositivo_id).length;
      const pendientes = usuarios.filter((usuario) => usuario.dispositivo_id && usuario.debe_cambiar_contrasena).length;
      const habilitadas = usuarios.filter((usuario) => usuario.dispositivo_id && !usuario.debe_cambiar_contrasena).length;
      document.getElementById("total-usuarios").textContent = String(usuarios.length);
      document.getElementById("habilitadas-usuarios").textContent = String(habilitadas);
      document.getElementById("pendientes-usuarios").textContent = String(pendientes);
      document.getElementById("sin-estacion-usuarios").textContent = String(sinEstacion);
      vacioUsuarios.hidden = usuarios.length > 0;
      estadoListado.textContent = `${usuarios.length} ${usuarios.length === 1 ? "cuenta" : "cuentas"}`;
    } catch (error) {
      estadoListado.textContent = error.message || "No se pudieron consultar las cuentas.";
    }
  }

  formulario.addEventListener("submit", async (evento) => {
    evento.preventDefault();
    mensaje.dataset.tipo = "error";
    if (!nombre.value.trim() || !correo.value.trim()) {
      mensaje.textContent = "Escribe un nombre y un correo.";
      return;
    }
    boton.disabled = true;
    boton.textContent = "Creando…";
    mensaje.textContent = "";
    panelTemporal.hidden = true;
    valorTemporal.textContent = "";
    estadoCopia.textContent = "";
    document.getElementById("copiar-temporal").disabled = false;
    try {
      const resultado = await auth.crearUsuario(nombre.value.trim(), correo.value.trim());
      if (typeof resultado.contrasena_temporal !== "string" || !resultado.contrasena_temporal) {
        throw new Error("La cuenta se creó, pero el servidor no devolvió la contraseña temporal. Contacta al equipo.");
      }
      valorTemporal.textContent = resultado.contrasena_temporal;
      panelTemporal.hidden = false;
      mensaje.dataset.tipo = "exito";
      mensaje.textContent = `Cuenta creada para ${resultado.usuario?.correo || correo.value.trim()}.`;
      nombre.value = "";
      correo.value = "";
      await cargarUsuarios();
    } catch (error) {
      mensaje.textContent = error.message || "No se pudo crear la cuenta.";
    } finally {
      boton.disabled = false;
      boton.textContent = "Crear cuenta de cliente";
    }
  });

  document.getElementById("copiar-temporal").addEventListener("click", async () => {
    const password = valorTemporal.textContent;
    if (!password) return;
    try {
      await navigator.clipboard.writeText(password);
      valorTemporal.textContent = "••••••••••";
      estadoCopia.textContent = "Copiada. Guarda la contraseña ahora: no volverá a mostrarse ni se puede recuperar desde la lista.";
      document.getElementById("copiar-temporal").disabled = true;
    } catch {
      estadoCopia.textContent = "No se pudo copiar automáticamente. Selecciona la contraseña visible y guárdala ahora; no volverá a mostrarse.";
    }
  });

  window.addEventListener("pagehide", () => {
    valorTemporal.textContent = "";
    panelTemporal.hidden = true;
  });

  await cargarUsuarios();
})();
