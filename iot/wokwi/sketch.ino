// EcoValle · Estación virtual esp32-01 (SIMULADA en Wokwi). Valores y umbrales son de demostración.
// Contrato: ../../docs/contrato-datos.md   Tareas: ../tasks.md
#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <HTTPClient.h>
#include <time.h>
#include "medicion.h"
#include "cola.h"
#include "secrets.h"   // copiar de secrets.h.example; no se versiona

// ---- Pines ----
const int PIN_PH = 32, PIN_EC = 33, PIN_TURB = 34;      // ADC1
const int PIN_FALLO = 25;   // interruptor: a tierra = fallo simulado de conductividad
const int PIN_CORTE = 26;   // interruptor: a tierra = corte simulado de red
const int PIN_RAFAGA = 27;  // botón de prueba (RF-20): encola 61 muestras de golpe

// ---- Identidad y tiempos ----
const char *DISPOSITIVO_ID = "esp32-01";
const unsigned long INTERVALO_MS = 5000;   // captura y estado cada 5 s

ColaMuestras cola;
WiFiClientSecure clienteTls;
char prefijoId[16];
uint32_t secuencia = 0;
unsigned long ultimaCaptura = 0, ultimoEstado = 0;
bool primeraCaptura = true, primerEstado = true;
bool botonAnterior = false;
char estadoActual[12] = "activo";
char detalleActual[64] = "";

// ---- Utilidades ----
bool activo(int pin) { return digitalRead(pin) == LOW; }

int leerAdc(int pin) {            // promedio de 8 lecturas contra ruido
  long s = 0;
  for (int i = 0; i < 8; i++) s += analogRead(pin);
  return (int)(s / 8);
}

bool horaUtc(char *salida, size_t n) {
  time_t t = time(nullptr);
  if (t < 1700000000) return false;   // reloj sin sincronizar
  struct tm tm;
  gmtime_r(&t, &tm);
  strftime(salida, n, "%Y-%m-%dT%H:%M:%SZ", &tm);
  return true;
}

void conectarWifi() {
  WiFi.begin("Wokwi-GUEST", "", 6);
  Serial.print("WiFi");
  while (WiFi.status() != WL_CONNECTED) { delay(250); Serial.print("."); }
  Serial.println(" conectado");
}

void sincronizarReloj() {
  configTime(0, 0, "pool.ntp.org", "time.google.com");
  char h[24];
  Serial.print("Reloj");
  while (!horaUtc(h, sizeof h)) { delay(300); Serial.print("."); }
  Serial.printf(" UTC %s\n", h);
}

// Devuelve el código HTTP, o un valor negativo si no hubo respuesta.
int enviar(const char *ruta, const char *json) {
  if (activo(PIN_CORTE)) return -100;              // corte simulado
  if (WiFi.status() != WL_CONNECTED) return -101;
  HTTPClient http;
  String url = String("https://") + BACKEND_HOST + ":" + BACKEND_PUERTO + "/api/v1" + ruta;
  if (!http.begin(clienteTls, url)) return -102;
  http.setTimeout(4000);
  http.addHeader("Content-Type", "application/json");
  http.addHeader("Authorization", String("Bearer ") + DEVICE_TOKEN);
  int codigo = http.POST((uint8_t *)json, strlen(json));
  http.end();
  return codigo;
}

void enviarEstado() {
  char json[200];
  if (detalleActual[0])
    snprintf(json, sizeof json, "{\"dispositivo_id\":\"%s\",\"estado\":\"%s\",\"detalle\":\"%s\"}",
             DISPOSITIVO_ID, estadoActual, detalleActual);
  else
    snprintf(json, sizeof json, "{\"dispositivo_id\":\"%s\",\"estado\":\"%s\",\"detalle\":null}",
             DISPOSITIVO_ID, estadoActual);
  int c = enviar("/estado", json);
  Serial.printf("[estado] %s%s%s -> HTTP %d\n", estadoActual, detalleActual[0] ? ": " : "", detalleActual, c);
}

void armarMuestra(Muestra &m, int adcPh, int adcEc, int adcTurb) {
  secuencia++;
  snprintf(m.lectura_id, sizeof m.lectura_id, "%s-%04lu", prefijoId, (unsigned long)secuencia);
  if (!horaUtc(m.capturada_en, sizeof m.capturada_en)) strcpy(m.capturada_en, "1970-01-01T00:00:00Z");
  m.ph = adcAPh(adcPh);
  m.conductividad_us_cm = adcAEc(adcEc);
  m.turbidez_ntu = adcATurb(adcTurb);
}

void capturar() {
  if (activo(PIN_FALLO)) {   // RF-16: fallo de sensor omite la muestra completa
    strcpy(estadoActual, "fallo");
    strcpy(detalleActual, "conductividad: lectura inválida");
    Serial.println("[captura] omitida: fallo de conductividad");
    return;
  }
  strcpy(estadoActual, "activo");
  detalleActual[0] = 0;
  Muestra m;
  armarMuestra(m, leerAdc(PIN_PH), leerAdc(PIN_EC), leerAdc(PIN_TURB));
  int antes = cola.perdidas();
  cola.agregar(m);
  Serial.printf("[captura] %s %s ph=%.1f ec=%.0f turb=%.1f | cola=%d perdidas=%lu%s\n",
                m.lectura_id, m.capturada_en, m.ph, m.conductividad_us_cm, m.turbidez_ntu,
                cola.tamano(), (unsigned long)cola.perdidas(),
                cola.perdidas() > (uint32_t)antes ? " (descartada la más antigua)" : "");
}

// Prueba RF-20: 61 muestras de golpe con valores fijos; deben sobrevivir las últimas 60.
void rafagaPrueba() {
  Serial.println("[prueba] encolando 61 muestras");
  for (int i = 0; i < 61; i++) {
    Muestra m;
    armarMuestra(m, leerAdc(PIN_PH), leerAdc(PIN_EC), leerAdc(PIN_TURB));
    cola.agregar(m);
  }
  Serial.printf("[prueba] cola=%d (esperado 60) perdidas=%lu (esperado 1 si la cola estaba vacía)\n",
                cola.tamano(), (unsigned long)cola.perdidas());
}

// Reenvía como máximo una muestra por vuelta para no frenar captura ni estado.
void drenar() {
  if (cola.vacia()) return;
  const Muestra &m = cola.frente();
  char json[256];
  snprintf(json, sizeof json,
           "{\"dispositivo_id\":\"%s\",\"lectura_id\":\"%s\",\"capturada_en\":\"%s\","
           "\"ph\":%.1f,\"conductividad_us_cm\":%.0f,\"turbidez_ntu\":%.1f}",
           DISPOSITIVO_ID, m.lectura_id, m.capturada_en, m.ph, m.conductividad_us_cm, m.turbidez_ntu);
  int c = enviar("/lecturas", json);
  if (c == 200 || c == 201) {
    Serial.printf("[envio] %s -> HTTP %d (%s) | cola=%d\n", m.lectura_id, c,
                  c == 201 ? "creada" : "duplicada", cola.tamano() - 1);
    cola.retirar();
  } else if (c == 401 || c == 404 || c == 409 || c == 422) {   // error permanente
    Serial.printf("[rechazo] %s -> HTTP %d, se retira\n", m.lectura_id, c);
    cola.retirar();
  } else {                                                     // temporal: se conserva
    Serial.printf("[envio] %s -> %d, se reintentará con la misma identidad y hora | cola=%d\n",
                  m.lectura_id, c, cola.tamano());
  }
}

void setup() {
  Serial.begin(115200);
  pinMode(PIN_FALLO, INPUT_PULLUP);
  pinMode(PIN_CORTE, INPUT_PULLUP);
  pinMode(PIN_RAFAGA, INPUT_PULLUP);
  analogReadResolution(12);
  snprintf(prefijoId, sizeof prefijoId, "arranque-%04x", (unsigned)(esp_random() & 0xFFFF));
  Serial.printf("Estación virtual SIMULADA %s | id de arranque %s\n", DISPOSITIVO_ID, prefijoId);
  conectarWifi();
  sincronizarReloj();               // antes de iniciar capturas
  clienteTls.setCACert(RAIZ_CA);    // validación del servidor
}

void loop() {
  unsigned long ahora = millis();

  bool boton = activo(PIN_RAFAGA);
  if (boton && !botonAnterior) rafagaPrueba();
  botonAnterior = boton;

  if (primeraCaptura || ahora - ultimaCaptura >= INTERVALO_MS) {
    primeraCaptura = false;
    ultimaCaptura = ahora;
    capturar();
  }
  if (primerEstado || ahora - ultimoEstado >= INTERVALO_MS) {   // estado actual antes de drenar
    primerEstado = false;
    ultimoEstado = ahora;
    enviarEstado();
  }
  drenar();
  delay(50);
}
