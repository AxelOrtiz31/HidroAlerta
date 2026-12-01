(function () {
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

  // Estos controles no dependen de Supabase: se activan siempre, primero.
  cambiar.addEventListener('click', () => {
    poner(form.dataset.modo === 'entrar' ? 'registro' : 'entrar');
  });

  ver.addEventListener('click', () => {
    const oculto = clave.type === 'password';
    clave.type = oculto ? 'text' : 'password';
    ver.textContent = oculto ? 'Ocultar' : 'Mostrar';
    ver.setAttribute('aria-pressed', String(oculto));
  });

  poner('entrar');

  // Evita que el formulario se envie por el navegador (recarga de pagina)
  form.addEventListener('submit', (e) => e.preventDefault());

  if (!A) {
    mensaje.textContent = 'Falta la configuración de Supabase. Revisa el archivo .env y reinicia el servidor.';
    boton.disabled = true;
    return;
  }

  // Si ya hay una sesion valida, pasa directo al dashboard (sin bloquear el formulario)
  A.usuario().then((user) => {
    if (user) location.replace(A.PAGINA_DASHBOARD);
  }).catch(() => {});

  function traducir(error) {
    const texto = (error.message || '').toLowerCase();
    if (texto.includes('invalid login credentials')) return 'Correo o contraseña incorrectos.';
    if (texto.includes('email not confirmed')) return 'Confirma tu correo antes de iniciar sesión. Revisa tu bandeja de entrada.';
    if (texto.includes('already registered')) return 'Ya existe una cuenta con ese correo.';
    if (texto.includes('signups not allowed') || texto.includes('signup is disabled')) return 'El registro está desactivado. Pide al equipo del sistema que cree tu cuenta.';
    if (texto.includes('password')) return 'La contraseña no es válida. Usa al menos 8 caracteres.';
    if (texto.includes('valid email') || texto.includes('invalid email')) return 'Escribe un correo válido.';
    if (error.status === 429 || texto.includes('rate limit')) return 'Demasiados intentos. Espera un momento e inténtalo de nuevo.';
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
      mensaje.textContent = traducir(error);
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

    const { data, error } = await A.cliente.auth.signUp({
      email: correo.value.trim(),
      password: clave.value,
      options: { data: { nombre: nombre.value.trim() } },
    });

    if (error) {
      mensaje.textContent = traducir(error);
      return liberar();
    }

    // Con confirmacion de correo activa, un correo ya registrado no devuelve error:
    // devuelve un usuario sin identidades.
    if (data.user && Array.isArray(data.user.identities) && data.user.identities.length === 0) {
      mensaje.textContent = 'Ya existe una cuenta con ese correo.';
      return liberar();
    }

    // Sin confirmacion de correo: Supabase ya devuelve la sesion
    if (data.session) {
      location.replace(A.PAGINA_DASHBOARD);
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

  form.addEventListener('submit', async () => {
    mensaje.textContent = '';
    mensaje.classList.remove('mensaje--ok');

    if (!correo.value.trim() || !clave.value) {
      mensaje.textContent = 'Escribe tu correo y tu contraseña.';
      return;
    }

    boton.disabled = true;
    boton.textContent = form.dataset.modo === 'registro' ? 'Creando cuenta…' : 'Entrando…';

    try {
      if (form.dataset.modo === 'registro') await registrar();
      else await iniciarSesion();
    } catch (err) {
      console.error(err);
      mensaje.textContent = 'Ocurrió un error inesperado. Inténtalo de nuevo.';
      liberar();
    }
  });
})();