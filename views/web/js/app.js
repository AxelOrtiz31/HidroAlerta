// No carga ni inicializa consultas del tablero hasta que el guard valide la
// sesión, el rol y el dispositivo asignado desde GET /api/v1/cuenta.
const cuenta = await new Promise((resolve) => {
  const esperarGuard = () => {
    if (window.HIDRO_CUENTA_READY) {
      window.HIDRO_CUENTA_READY.then(resolve);
      return;
    }
    setTimeout(esperarGuard, 0);
  };
  esperarGuard();
});
if (cuenta) await import("./app-tablero.js");
