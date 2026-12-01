(async function () {
  const A = window.HidroAuth;
  const form = document.getElementById('formulario-login');
  const nombre = document.getElementById('nombre');
  const correo = document.getElementById('correo');
  const clave = document.getElementById('contrasena');
  const confirmar = document.getElementById('confirmar');
  const mensaje = document.getElementById('mensaje');
  const boton = document.getElementById('boton-entrar');
  const ver = document.getElementById('ver-clave');
  const cambiar = document.getElementById('cambiar-modo');

  if (!A.disponible) {
    mensaje.textContent = "El servicio de inicio de sesión no está configurado. Contacta al equipo del sistema.";
    boton.disabled = true;
    return;
  }

  // Si ya hay una sesión válida, pasa directo al tablero.
  try {
    if (await A.usuario()) {
      location.replace(A.PAGINA_DASHBOARD);
      return;
    }
  } catch {
    mensaje.textContent = "No se pudo verificar la sesión. Comprueba tu conexión e inténtalo de nuevo.";
  }

  const TEXTOS = {
    entrar: {
      titulo: 'Iniciar sesión',
      nota: 'Entra con tu cuenta para ver el tablero.',
      boton: 'Iniciar sesión',
      pregunta: '¿No tienes cuenta?',
      cambio: 'Crear cuenta',
      autocompletar: 'current-password',
    },
    registro: {
      titulo: 'Crear cuenta',
      nota: 'Regístrate para acceder al tablero de HidroAlerta.',
      boton: 'Crear cuenta',
      pregunta: '¿Ya tienes cuenta?',
      cambio: 'Iniciar sesión',
      autocompletar: 'new-password',
    },
  };

  function poner(modo, conservarMensaje) {
    const t = TEXTOS[modo];
    form.dataset.modo = modo;
    document.getElementById('titulo-form').textContent = t.titulo;
    document.getElementById('nota-form').textContent = t.nota;
    document.getElementById('cambio-texto').textContent = t.pregunta;
    cambiar.textContent = t.cambio;
    boton.textContent = t.boton;
    clave.autocomplete = t.autocompletar;
    nombre.required = modo === 'registro';
    confirmar.required = modo === 'registro';
    if (!conservarMensaje) mensaje.textContent = '';
    mensaje.classList.remove('mensaje--ok');
  }

  cambiar.addEventListener('click', () => {
    poner(form.dataset.modo === 'entrar' ? 'registro' : 'entrar');
  });

  ver.addEventListener('click', () => {
    const oculto = clave.type === 'password';
    clave.type = oculto ? 'text' : 'password';
    ver.textContent = oculto ? 'Ocultar' : 'Mostrar';
    ver.setAttribute('aria-pressed', String(oculto));
  });

  function traducir(error, accion) {
    const texto = (error.message || '').toLowerCase();
    const codigo = (error.code || '').toLowerCase();
    if (codigo === 'email_address_invalid' || (texto.includes('email address') && texto.includes('invalid'))) {
      return 'El correo no es válido para este registro. Revisa que esté escrito correctamente y usa una dirección de correo real.';
    }
    if (codigo === 'email_address_not_authorized' || texto.includes('email address not authorized')) {
      return 'Este correo no está autorizado para crear una cuenta. Usa una dirección permitida o contacta al equipo de HidroAlerta.';
    }
    if (codigo === 'over_email_send_rate_limit' || codigo === 'over_request_rate_limit' || error.status === 429 || texto.includes('rate limit')) {
      return 'Se alcanzó el límite de solicitudes o correos de confirmación. Espera un momento antes de intentarlo de nuevo.';
    }
    if (codigo === 'email_provider_disabled' || texto.includes('email provider is disabled')) {
      return 'El registro por correo está desactivado en Supabase. Pide al equipo que revise la configuración de Auth.';
    }
    if (accion === 'registro' && (texto.includes('error sending confirmation email') || texto.includes('smtp'))) {
      return 'Supabase no pudo enviar el correo de confirmación. El equipo debe revisar el proveedor SMTP y los registros de Auth.';
    }
    if (accion === 'registro' && (codigo === 'database_error' || texto.includes('database error') || texto.includes('saving new user'))) {
      return 'Supabase no pudo guardar la cuenta. El equipo debe revisar los registros de Auth y los triggers de creación de usuarios.';
    }
    if (accion === 'registro' && (codigo === 'unexpected_failure' || error.status >= 500)) {
      return 'Supabase encontró un error interno al crear la cuenta. El equipo debe revisar los registros de Auth y el envío de correo.';
    }
    if (texto.includes('invalid login credentials')) return 'Correo o contraseña incorrectos.';
    if (texto.includes('email not confirmed')) return 'Confirma tu correo antes de iniciar sesión. Revisa tu bandeja de entrada.';
    if (texto.includes('already registered')) return 'Ya existe una cuenta con ese correo.';
    if (texto.includes('signups not allowed') || texto.includes('signup is disabled')) return 'El registro está desactivado. Pide al equipo del sistema que cree tu cuenta.';
    if (texto.includes('password')) return 'La contraseña no es válida. Usa al menos 8 caracteres.';
    if (texto.includes('valid email') || texto.includes('invalid email')) return 'Escribe un correo válido.';
    return 'No se pudo completar la acción. Revisa tu conexión e inténtalo de nuevo.';
  }

  function liberar() {
    boton.disabled = false;
    boton.textContent = TEXTOS[form.dataset.modo].boton;
  }

  async function iniciarSesion() {
    const { error } = await A.cliente.auth.signInWithPassword({
      email: correo.value.trim(),
      password: clave.value,
    });
    if (error) {
      mensaje.textContent = traducir(error, 'entrar');
      liberar();
      clave.select();
      return;
    }
    location.replace(A.PAGINA_DASHBOARD);
  }

  async function registrar() {
    if (!nombre.value.trim()) {
      mensaje.textContent = 'Escribe tu nombre.';
      return liberar();
    }
    if (clave.value.length < 8) {
      mensaje.textContent = 'La contraseña debe tener al menos 8 caracteres.';
      return liberar();
    }
    if (clave.value !== confirmar.value) {
      mensaje.textContent = 'Las contraseñas no coinciden.';
      return liberar();
    }

    const clienteRegistro = A.crearClienteRegistro();
    const { data, error } = await clienteRegistro.auth.signUp({
      email: correo.value.trim(),
      password: clave.value,
      options: {
        data: { nombre: nombre.value.trim() },
        emailRedirectTo: new URL(A.PAGINA_LOGIN, location.origin).href,
      },
    });

    if (error) {
      mensaje.textContent = traducir(error, 'registro');
      return liberar();
    }

    // Con confirmacion de correo activa, un correo ya registrado no devuelve error:
    // devuelve un usuario sin identidades.
    if (data.user && Array.isArray(data.user.identities) && data.user.identities.length === 0) {
      mensaje.textContent = 'Ya existe una cuenta con ese correo.';
      return liberar();
    }

    // Sin confirmación de correo, Supabase devuelve una sesión temporal.
    // Cerrar solo esta sesión y nunca persistirla en el cliente de login.
    if (data.session) {
      let errorCierre = null;
      try {
        const { error } = await clienteRegistro.auth.signOut({ scope: 'local' });
        errorCierre = error;
      } catch (error) {
        errorCierre = error;
      }

      clave.value = '';
      confirmar.value = '';
      poner('entrar', true);
      mensaje.textContent = errorCierre
        ? 'La cuenta se creó, pero no se confirmó el cierre de la sesión temporal. Inicia sesión desde aquí; esa sesión no se guardó en este navegador.'
        : 'Cuenta creada. Ya puedes iniciar sesión con tu correo y contraseña.';
      mensaje.classList.add('mensaje--ok');
      liberar();
      return;
    }

    // Con confirmacion de correo: hay que confirmar antes de entrar
    clave.value = '';
    confirmar.value = '';
    poner('entrar', true);
    mensaje.textContent = 'Cuenta creada. Revisa tu correo para confirmarla y luego inicia sesión.';
    mensaje.classList.add('mensaje--ok');
    liberar();
  }

  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    mensaje.textContent = '';
    mensaje.classList.remove('mensaje--ok');

    if (!correo.value.trim() || !clave.value) {
      mensaje.textContent = 'Escribe tu correo y tu contraseña.';
      return;
    }

    correo.setCustomValidity('');
    if (!correo.checkValidity()) {
      correo.reportValidity();
      mensaje.textContent = 'Escribe una dirección de correo con formato válido.';
      return;
    }

    boton.disabled = true;
    boton.textContent = form.dataset.modo === 'registro' ? 'Creando cuenta…' : 'Entrando…';

    try {
      if (form.dataset.modo === 'registro') await registrar();
      else await iniciarSesion();
    } catch {
      mensaje.textContent = "No se pudo conectar con el servicio de acceso. Inténtalo de nuevo.";
      liberar();
    }
  });

  poner('entrar');
})();
