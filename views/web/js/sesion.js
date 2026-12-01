import { obtenerCliente } from "./realtime.js";

const ROLES = { administrador: "Administrador", analista: "Analista", consulta: "Consulta" };

export function iniciarSesion(elementos) {
  const { boton, dialogo, formulario, correo, contrasena, mensaje, estado, cerrar } = elementos;
  const supabase = obtenerCliente();

  const pintar = (usuario) => {
    if (!supabase) {
      boton.textContent = "Acceso institucional";
      boton.title = "Configura supabaseUrl y supabasePublishableKey en web/js/config.js";
      estado.textContent = "";
      return;
    }
    if (usuario) {
      const rol = ROLES[usuario.app_metadata?.rol] || ROLES.consulta;
      boton.textContent = "Cerrar sesión";
      estado.textContent = `${usuario.email} · ${rol}`;
    } else {
      boton.textContent = "Iniciar sesión";
      estado.textContent = "";
    }
  };

  const avisar = (texto, tipo = "info") => {
    mensaje.textContent = texto;
    mensaje.dataset.tipo = tipo;
  };

  boton.addEventListener("click", async () => {
    if (!supabase) {
      avisar("El acceso institucional requiere configurar Supabase Auth (ver web/README.md).", "error");
      dialogo.showModal();
      return;
    }
    const { data } = await supabase.auth.getSession();
    if (data.session) {
      await supabase.auth.signOut();
      return;
    }
    avisar("");
    dialogo.showModal();
  });

  cerrar.addEventListener("click", () => dialogo.close());

  formulario.addEventListener("submit", async (evento) => {
    evento.preventDefault();
    if (!supabase) return;
    const accion = evento.submitter?.value || "entrar";
    const credenciales = { email: correo.value.trim(), password: contrasena.value };
    if (!credenciales.email || credenciales.password.length < 8) {
      avisar("Escribe un correo y una contraseña de al menos 8 caracteres.", "error");
      return;
    }
    avisar(accion === "registrar" ? "Creando cuenta…" : "Verificando…");
    const { data, error } =
      accion === "registrar"
        ? await supabase.auth.signUp(credenciales)
        : await supabase.auth.signInWithPassword(credenciales);
    if (error) {
      avisar(`No fue posible: ${error.message}`, "error");
      return;
    }
    contrasena.value = "";
    if (accion === "registrar" && !data.session) {
      avisar("Cuenta creada. Revisa tu correo para confirmar el alta y después inicia sesión.", "exito");
      return;
    }
    dialogo.close();
  });

  if (supabase) {
    supabase.auth.getSession().then(({ data }) => pintar(data.session?.user));
    supabase.auth.onAuthStateChange((_evento, sesion) => pintar(sesion?.user));
  } else {
    pintar(null);
  }
}