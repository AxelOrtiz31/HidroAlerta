// Protege el dashboard: sin sesion valida, regresa al login.
// Cargar con defer despues de vendor/supabase-js y js/auth.js, y antes de js/app.js
(function () {
  const A = window.HidroAuth;
  let botonListo = false;

  function prepararBoton() {
    if (botonListo) return;
    botonListo = true;
    const boton = document.getElementById('boton-sesion');
    if (!boton) return;

    const poner = () => { if (boton.textContent !== 'Cerrar sesión') boton.textContent = 'Cerrar sesión'; };
    poner();
    new MutationObserver(poner).observe(boton, { childList: true, characterData: true, subtree: true });

    // En fase de captura: se ejecuta antes que los manejadores de app.js
    document.addEventListener('click', (e) => {
      if (e.target.closest('#boton-sesion')) {
        e.preventDefault();
        e.stopImmediatePropagation();
        A.cerrarSesion();
      }
    }, true);
  }

  async function mostrarNombre(user) {
    const etiqueta = document.getElementById('sesion-estado');
    if (!etiqueta) return;
    etiqueta.textContent = user.email || '';
    const { data } = await A.cliente.from('perfiles').select('nombre').eq('id', user.id).maybeSingle();
    if (data && data.nombre) etiqueta.textContent = data.nombre;
  }

  async function verificar() {
    try {
      const user = await A.usuario();
      if (!user) { location.replace(A.PAGINA_LOGIN); return; }
      document.documentElement.classList.remove('verificando');
      prepararBoton();
      mostrarNombre(user);
    } catch (e) {
      location.replace(A.PAGINA_LOGIN);
    }
  }

  // Cierre de sesion desde otra pestana
  A.cliente.auth.onAuthStateChange((evento) => {
    if (evento === 'SIGNED_OUT') location.replace(A.PAGINA_LOGIN);
  });

  // Si el navegador restaura la pagina desde cache al dar "atras"
  window.addEventListener('pageshow', (e) => { if (e.persisted) verificar(); });

  verificar();
})();
