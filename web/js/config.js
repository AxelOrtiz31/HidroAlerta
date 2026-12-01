window.HIDROALERTA_CONFIG = Object.assign(
  {
    apiBase: "/api/v1",
    dispositivoId: "esp32-01",
    supabaseUrl: "", //aqui va la url de jona
    supabasePublishableKey: "", //aqui va la key de jona
    intervaloSondeoMs: 5000,
    tiempoMaximoConsultaMs: 8000,
    limitesDemo: {
      ph: { min: 6, max: 8 },
      conductividad_us_cm: { min: 300, max: 900 },
      turbidez_ntu: { min: 0, max: 10 },
    },
  },
  window.HIDROALERTA_CONFIG || {},
);