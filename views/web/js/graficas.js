import { serieConHuecos } from "./kpi.js";

export const INDICADORES = [
  { campo: "ph", titulo: "pH", unidad: "adimensional", color: "#0E7C86", decimales: 2 },
  { campo: "conductividad_us_cm", titulo: "Conductividad", unidad: "µS/cm", color: "#0B2545", decimales: 0 },
  { campo: "turbidez_ntu", titulo: "Turbidez", unidad: "NTU", color: "#2EC4D6", borde: "#0E7C86", decimales: 1 },
  { campo: "nivel_cm", titulo: "Nivel del agua", unidad: "cm", color: "#5B6B7F", decimales: 1 },
];

const formatoHora = new Intl.DateTimeFormat("es-MX", { hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: false });

const fuente = { family: "'Space Grotesk', system-ui, sans-serif" };

function crearGrafica(lienzo, indicador, limites) {
  const linea = (valor, etiqueta) => ({
    label: etiqueta,
    data: [],
    valorFijo: valor,
    borderColor: "#84510A",
    borderWidth: 1.5,
    borderDash: [6, 4],
    pointRadius: 0,
    pointHoverRadius: 0,
    fill: false,
    tension: 0,
  });
  const datasets = [
    {
      label: `${indicador.titulo} (${indicador.unidad})`,
      data: [],
      borderColor: indicador.borde ?? indicador.color,
      backgroundColor: indicador.color,
      borderWidth: 2.5,
      pointRadius: 3,
      pointHoverRadius: 5,
      spanGaps: false, 
      tension: 0.15,
    },
  ];
  if (limites) {
    if (limites.max !== undefined) {
      const etiqueta = indicador.campo === "nivel_cm" ? "Nivel alto desde" : "Máximo demo";
      datasets.push(linea(limites.max, `${etiqueta} ${limites.max}`));
    }
    if (limites.min !== undefined && limites.min > 0) datasets.push(linea(limites.min, `Mínimo demo ${limites.min}`));
  }

  return new window.Chart(lienzo, {
    type: "line",
    data: { datasets },
    options: {
      animation: false,
      parsing: false,
      normalized: true,
      maintainAspectRatio: false,
      interaction: { mode: "nearest", intersect: false, axis: "x" },
      plugins: {
        legend: { display: false },
        tooltip: {
          backgroundColor: "#0B2545",
          titleColor: "#F0F5FA",
          bodyColor: "#F0F5FA",
          titleFont: fuente,
          bodyFont: fuente,
          filter: (item) => item.datasetIndex === 0,
          callbacks: {
            title: (items) => (items.length ? `${formatoHora.format(items[0].parsed.x)} (hora local)` : ""),
            label: (item) => `${indicador.titulo}: ${item.parsed.y.toFixed(indicador.decimales)} ${indicador.unidad === "adimensional" ? "" : indicador.unidad}`.trim(),
          },
        },
      },
      scales: {
        x: {
          type: "linear",
          ticks: { callback: (v) => formatoHora.format(v), maxTicksLimit: 6, font: fuente, color: "#5B6B7F" },
          title: { display: true, text: "Hora local de captura", font: fuente, color: "#5B6B7F" },
          grid: { color: "rgba(91,107,127,0.12)" },
        },
        y: {
          ticks: { font: fuente, color: "#5B6B7F" },
          title: { display: true, text: `${indicador.titulo} (${indicador.unidad})`, font: fuente, color: "#5B6B7F" },
          grid: { color: "rgba(91,107,127,0.12)" },
          grace: "8%",
          ...(["turbidez_ntu", "nivel_cm"].includes(indicador.campo) ? { min: 0 } : {}),
        },
      },
    },
  });
}

export function crearGraficas(contenedores, limitesDemo) {
  const graficas = INDICADORES.map((indicador) => ({
    indicador,
    chart: crearGrafica(contenedores[indicador.campo], indicador, limitesDemo?.[indicador.campo]),
  }));

  const actualizar = (lecturas, desdeMs, hastaMs) => {
    const huecos = {};
    for (const { indicador, chart } of graficas) {
      const serie = serieConHuecos(lecturas, indicador.campo, indicador.campo === "nivel_cm");
      huecos[indicador.campo] = serie.filter((p) => p.y === null).length;
      chart.data.datasets[0].data = serie;
      for (const ds of chart.data.datasets.slice(1)) {
        ds.data = [
          { x: desdeMs, y: ds.valorFijo },
          { x: hastaMs, y: ds.valorFijo },
        ];
      }
      chart.options.scales.x.min = desdeMs;
      chart.options.scales.x.max = hastaMs;
      chart.update("none");
    }
    return huecos;
  };

  return { actualizar };
}
