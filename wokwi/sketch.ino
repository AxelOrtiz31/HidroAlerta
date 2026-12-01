// =====================================================================
//  HidroAlerta · Estación virtual Wokwi (ESP32) · calidad y nivel del agua
//  RF-15 captura · RF-16 validación · RF-17 transmisión
//  RF-18 identidad · RF-19 estado · RF-20 cola temporal de 60 muestras
//
//  Envía cada 5 s por DOS caminos (se activan en configuracion.h):
//    MQTT -> broker.hivemq.com, tema agua/rodrigo123/datos  (servidor.py --fuente mqtt)
//    HTTP -> BACKEND_URL/lecturas con el contrato HidroAlerta (servidor.py --fuente wokwi_http
//            o el backend FastAPI del equipo), con cola FIFO y reintentos
//
//  Entradas:
//    GPIO 32 -> potenciómetro pH            (0–4095 -> 0–14)
//    GPIO 33 -> potenciómetro conductividad (0–4095 -> 0–2000 µS/cm)
//    GPIO 34 -> potenciómetro turbidez      (0–4095 -> 0–100 NTU)
//    GPIO 5 / 18 -> HC-SR04 TRIG / ECHO      (distancia al agua en cm -> nivel)
//    GPIO 27 -> interruptor "fallo conductividad" (a la derecha = fallo)
//    GPIO 26 -> interruptor "corte de red"        (a la derecha = sin red)
//  Salidas:
//    GPIO 2  -> LED verde (último envío correcto)
//    GPIO 4  -> LED rojo  (fallo, sin red o error de envío)
//
//  Comandos por el monitor serie: h (ayuda), e (estado), l (llenar cola con 61)
//  Todas las mediciones son SIMULADAS.
// =====================================================================
#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <HTTPClient.h>
#include <PubSubClient.h>
#include <time.h>
#include "configuracion.h"
#include "certificados.h"

// ---------------- Pines ----------------
const int PIN_PH        = 32;
const int PIN_COND      = 33;
const int PIN_TURB      = 34;
const int PIN_TRIG      = 5;
const int PIN_ECHO      = 18;
const int PIN_FALLO     = 27;
const int PIN_CORTE     = 26;
const int PIN_LED_OK    = 2;
const int PIN_LED_FALLO = 4;

// ---------------- Tiempos ----------------
const unsigned long PERIODO_MS     = 5000;   // una captura y un estado cada 5 s
const uint16_t      HTTP_TIMEOUT_MS = 6000;

// ---------------- Cola FIFO ----------------
const int CAPACIDAD_COLA = 60;

struct Muestra {
  char  lectura_id[32];
  char  capturada_en[24];   // "2026-11-30T18:00:00Z"
  float ph;
  float conductividad;
  float turbidez;
  float distancia;          // cm del sensor al agua (HC-SR04)
};

Muestra cola[CAPACIDAD_COLA];
int cabeza   = 0;   // índice de la muestra más antigua
int cantidad = 0;   // muestras pendientes

// ---------------- Contadores ----------------
unsigned long secuencia       = 0;
unsigned long perdidas        = 0;   // descartadas por cola llena
unsigned long rechazadas      = 0;   // 401/404/409/422
unsigned long enviadas        = 0;   // 200/201
char          arranque[5];           // valor aleatorio por arranque, p. ej. "a7f3"

// ---------------- Estado de ejecución ----------------
unsigned long proximoCiclo = 0;
bool drenando              = false;  // hay que seguir vaciando la cola
bool falloActivoAnterior   = false;
bool corteActivoAnterior   = false;

WiFiClientSecure clienteSeguro;
WiFiClient       clientePlano;
WiFiClient       clienteMQTT;
PubSubClient     mqtt(clienteMQTT);
bool urlEsHttps = false;
bool httpActivo = false;   // se desactiva solo si BACKEND_URL no se ha configurado

// =====================================================================
//  Utilidades
// =====================================================================
bool falloActivo() { return digitalRead(PIN_FALLO) == LOW; }
bool corteActivo() { return digitalRead(PIN_CORTE) == LOW; }

int leerADC(int pin) {
  long suma = 0;
  for (int i = 0; i < 8; i++) suma += analogRead(pin);
  return (int)(suma / 8);
}

// Distancia del sensor al agua en cm. Sin eco = nada cerca = 400 cm
float leerDistanciaCm() {
  digitalWrite(PIN_TRIG, LOW);  delayMicroseconds(2);
  digitalWrite(PIN_TRIG, HIGH); delayMicroseconds(10);
  digitalWrite(PIN_TRIG, LOW);
  long t = pulseIn(PIN_ECHO, HIGH, 30000);
  if (t == 0) return 400.0f;
  return t * 0.0343f / 2.0f;
}

float escalar(int crudo, float maximo) {
  if (crudo < 0) crudo = 0;
  if (crudo > 4095) crudo = 4095;
  return (crudo * maximo) / 4095.0f;
}

float redondear(float v, int decimales) {
  float f = 1;
  for (int i = 0; i < decimales; i++) f *= 10;
  return roundf(v * f) / f;
}

bool horaUTC(char *destino, size_t largo, time_t t) {
  if (t < 1700000000) return false;            // reloj aún sin sincronizar
  struct tm tmUTC;
  gmtime_r(&t, &tmUTC);
  strftime(destino, largo, "%Y-%m-%dT%H:%M:%SZ", &tmUTC);
  return true;
}

void leds(bool ok, bool problema) {
  digitalWrite(PIN_LED_OK, ok ? HIGH : LOW);
  digitalWrite(PIN_LED_FALLO, problema ? HIGH : LOW);
}

// =====================================================================
//  Red, reloj y HTTP
// =====================================================================
bool redDisponible() {
  if (corteActivo()) return false;             // corte simulado con el interruptor
  if (WiFi.status() == WL_CONNECTED) return true;
  Serial.println("[red] WiFi desconectado, reintentando...");
  WiFi.reconnect();
  return false;
}

void conectarWiFi() {
  Serial.print("[red] Conectando a " WIFI_SSID);
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD, 6);     // canal 6 acelera Wokwi-GUEST
  unsigned long inicio = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - inicio < 20000) {
    delay(250);
    Serial.print(".");
  }
  Serial.println(WiFi.status() == WL_CONNECTED ? " conectado" : " sin conexión (se reintentará)");
}

void sincronizarReloj() {
  configTime(0, 0, "pool.ntp.org", "time.google.com");   // UTC
  Serial.print("[reloj] Sincronizando UTC");
  unsigned long inicio = millis();
  while (time(nullptr) < 1700000000) {
    delay(300);
    Serial.print(".");
    if (millis() - inicio > 30000) {
      Serial.println(" sin respuesta, reintento");
      configTime(0, 0, "pool.ntp.org", "time.google.com");
      inicio = millis();
    }
  }
  char ahora[24];
  horaUTC(ahora, sizeof(ahora), time(nullptr));
  Serial.printf(" listo: %s\n", ahora);
}

// MQTT: reintenta cada 3 s sin bloquear
void conectarMQTT() {
  if (!USAR_MQTT || mqtt.connected() || corteActivo() || WiFi.status() != WL_CONNECTED) return;
  static unsigned long ultimoIntento = 0;
  if (ultimoIntento != 0 && millis() - ultimoIntento < 3000) return;
  ultimoIntento = millis();
  String id = "esp32-agua-" + String(esp_random(), HEX);
  Serial.print("[mqtt] Conectando a " MQTT_BROKER "...");
  if (mqtt.connect(id.c_str())) Serial.println(" ok");
  else Serial.printf(" fallo, rc=%d\n", mqtt.state());
}

// Publica la última captura en el formato que espera servidor.py (--fuente mqtt)
void publicarMQTT(const Muestra &m) {
  if (!USAR_MQTT) return;
  if (corteActivo() || !mqtt.connected()) {
    Serial.println("[mqtt] sin conexión: no se publica (MQTT no guarda cola)");
    return;
  }
  char msg[120];
  snprintf(msg, sizeof(msg), "{\"ph\":%.2f,\"ec\":%.0f,\"turb\":%.1f,\"dist\":%.1f}",
           m.ph, m.conductividad, m.turbidez, m.distancia);
  if (mqtt.publish(MQTT_TEMA, msg)) Serial.printf("[mqtt] publicado en " MQTT_TEMA ": %s\n", msg);
  else Serial.println("[mqtt] no se pudo publicar");
}

// Devuelve el código HTTP (o un número negativo si no hubo respuesta)
int postJSON(const char *ruta, const String &cuerpo, String &respuesta) {
  String url = String(BACKEND_URL) + ruta;
  HTTPClient http;
  bool ok = urlEsHttps ? http.begin(clienteSeguro, url) : http.begin(clientePlano, url);
  if (!ok) return -100;
  http.setConnectTimeout(HTTP_TIMEOUT_MS);
  http.setTimeout(HTTP_TIMEOUT_MS);
  http.addHeader("Content-Type", "application/json");
  http.addHeader("Authorization", String("Bearer ") + DEVICE_TOKEN);
  int codigo = http.POST(cuerpo);
  respuesta = codigo > 0 ? http.getString() : http.errorToString(codigo);
  http.end();
  return codigo;
}

// =====================================================================
//  Cola FIFO (RF-20)
// =====================================================================
void encolar(const Muestra &m) {
  if (cantidad == CAPACIDAD_COLA) {
    Serial.printf("[cola] LLENA: se descarta la más antigua %s\n", cola[cabeza].lectura_id);
    cabeza = (cabeza + 1) % CAPACIDAD_COLA;
    cantidad--;
    perdidas++;
  }
  cola[(cabeza + cantidad) % CAPACIDAD_COLA] = m;
  cantidad++;
}

void retirarFrente() {
  if (cantidad == 0) return;
  cabeza = (cabeza + 1) % CAPACIDAD_COLA;
  cantidad--;
}

// =====================================================================
//  Captura (RF-15, RF-16)
// =====================================================================
void crearMuestra(Muestra &m, time_t t, float ph, float ce, float tu, float dist) {
  secuencia++;
  snprintf(m.lectura_id, sizeof(m.lectura_id), "arranque-%s-%04lu", arranque, secuencia);
  horaUTC(m.capturada_en, sizeof(m.capturada_en), t);
  m.ph            = redondear(ph, 2);
  m.conductividad = redondear(ce, 1);
  m.turbidez      = redondear(tu, 1);
  m.distancia     = redondear(dist, 1);
}

// Devuelve true si se capturó una muestra válida
bool capturar() {
  if (falloActivo()) {
    Serial.println("[captura] FALLO conductividad: lectura inválida, se omite la muestra");
    return false;
  }
  float ph = escalar(leerADC(PIN_PH), 14.0f);
  float ce = escalar(leerADC(PIN_COND), 2000.0f);
  float tu = escalar(leerADC(PIN_TURB), 100.0f);
  float dist = leerDistanciaCm();

  // Validación local: números finitos y dentro del rango físico del contrato
  if (isnan(ph) || isnan(ce) || isnan(tu) || ph < 0 || ph > 14 || ce < 0 || tu < 0) {
    Serial.println("[captura] lectura fuera de rango físico, se omite");
    return false;
  }

  Muestra m;
  crearMuestra(m, time(nullptr), ph, ce, tu, dist);
  if (httpActivo) encolar(m);          // la cola solo hace falta para HTTP
  Serial.printf("[captura] %s %s  pH=%.2f  CE=%.1f uS/cm  Turb=%.1f NTU  Dist=%.0f cm  (cola %d/%d)\n",
                m.lectura_id, m.capturada_en, m.ph, m.conductividad, m.turbidez, m.distancia,
                cantidad, CAPACIDAD_COLA);
  publicarMQTT(m);
  return true;
}

// =====================================================================
//  Envíos (RF-17, RF-19)
// =====================================================================
bool enviarEstado() {
  String cuerpo = String("{\"dispositivo_id\":\"") + DISPOSITIVO_ID + "\",";
  if (falloActivo()) cuerpo += "\"estado\":\"fallo\",\"detalle\":\"conductividad: lectura inválida\"}";
  else               cuerpo += "\"estado\":\"activo\",\"detalle\":null}";

  String resp;
  int codigo = postJSON("/estado", cuerpo, resp);
  if (codigo == 200) return true;
  Serial.printf("[estado] sin registrar (HTTP %d) %s\n", codigo, resp.c_str());
  return false;
}

// Envía la muestra más antigua. Devuelve true si hay que seguir drenando.
bool enviarSiguiente() {
  if (cantidad == 0) return false;
  const Muestra &m = cola[cabeza];

  char cuerpo[300];
  snprintf(cuerpo, sizeof(cuerpo),
           "{\"dispositivo_id\":\"%s\",\"lectura_id\":\"%s\",\"capturada_en\":\"%s\","
           "\"ph\":%.2f,\"conductividad_us_cm\":%.1f,\"turbidez_ntu\":%.1f,\"distancia_cm\":%.1f}",
           DISPOSITIVO_ID, m.lectura_id, m.capturada_en, m.ph, m.conductividad, m.turbidez, m.distancia);

  String resp;
  int codigo = postJSON("/lecturas", String(cuerpo), resp);

  if (codigo == 200 || codigo == 201) {
    enviadas++;
    Serial.printf("[envío] %s -> HTTP %d %s (quedan %d)\n", m.lectura_id, codigo, resp.c_str(), cantidad - 1);
    retirarFrente();
    leds(true, falloActivo());
    return cantidad > 0;
  }
  if (codigo == 400 || codigo == 401 || codigo == 404 || codigo == 409 || codigo == 422) {
    rechazadas++;
    Serial.printf("[envío] RECHAZADA %s -> HTTP %d %s (se retira)\n", m.lectura_id, codigo, resp.c_str());
    if (codigo == 401) Serial.println("        Revisa DEVICE_TOKEN en configuracion.h");
    if (codigo == 404) Serial.println("        Revisa DISPOSITIVO_ID y BACKEND_URL en configuracion.h");
    retirarFrente();
    leds(false, true);
    return cantidad > 0;
  }
  // Fallo temporal (sin respuesta, 5xx, 408, 429): se conserva con la misma identidad y hora
  Serial.printf("[envío] fallo temporal %s -> %d %s (se conserva, cola %d/%d)\n",
                m.lectura_id, codigo, resp.c_str(), cantidad, CAPACIDAD_COLA);
  leds(false, true);
  return false;
}

// =====================================================================
//  Ciclo de 5 segundos
// =====================================================================
void ciclo() {
  bool capturada = capturar();
  if (!httpActivo) {                     // solo MQTT: no hay estado ni cola que enviar
    leds(capturada && (!USAR_MQTT || mqtt.connected()) && !corteActivo(), !capturada || corteActivo());
    return;
  }

  if (!redDisponible()) {
    Serial.printf("[red] sin conexión: %d muestras pendientes, %lu perdidas\n", cantidad, perdidas);
    leds(false, true);
    drenando = false;
    return;
  }
  // Primero el estado actual; después se drena la cola
  bool estadoOk = enviarEstado();
  if (!estadoOk) { leds(false, true); drenando = false; return; }
  if (!capturada) leds(false, true);
  drenando = cantidad > 0;
}

// =====================================================================
//  Comandos del monitor serie
// =====================================================================
void imprimirAyuda() {
  Serial.println("Comandos: h=ayuda  e=estado  l=llenar cola con 61 muestras de prueba (RF-20)");
}

void imprimirEstado() {
  Serial.printf("[info] id=%s arranque=%s secuencia=%lu cola=%d/%d enviadas=%lu rechazadas=%lu perdidas=%lu fallo=%s corte=%s wifi=%s http=%s mqtt=%s\n",
                DISPOSITIVO_ID, arranque, secuencia, cantidad, CAPACIDAD_COLA, enviadas, rechazadas, perdidas,
                falloActivo() ? "SI" : "no", corteActivo() ? "SI" : "no",
                WiFi.status() == WL_CONNECTED ? "ok" : "no",
                httpActivo ? "si" : "no", !USAR_MQTT ? "apagado" : (mqtt.connected() ? "ok" : "sin conexion"));
}

// Simula 61 capturas pendientes espaciadas 5 s (terminan en la hora actual)
void llenarCola() {
  time_t ahora = time(nullptr);
  float ph = escalar(leerADC(PIN_PH), 14.0f);
  float ce = escalar(leerADC(PIN_COND), 2000.0f);
  float tu = escalar(leerADC(PIN_TURB), 100.0f);
  float dist = leerDistanciaCm();
  if (!httpActivo) { Serial.println("[prueba] la cola solo existe con HTTP activo (configura BACKEND_URL)"); return; }
  unsigned long perdidasAntes = perdidas;
  for (int i = 60; i >= 0; i--) {
    Muestra m;
    crearMuestra(m, ahora - (time_t)i * 5, ph, ce, tu, dist);
    encolar(m);
  }
  Serial.printf("[prueba] 61 muestras agregadas. Cola %d/%d, perdidas nuevas=%lu, más antigua=%s\n",
                cantidad, CAPACIDAD_COLA, perdidas - perdidasAntes, cola[cabeza].lectura_id);
}

void leerSerial() {
  while (Serial.available()) {
    char c = Serial.read();
    if (c == 'h' || c == 'H') imprimirAyuda();
    else if (c == 'e' || c == 'E') imprimirEstado();
    else if (c == 'l' || c == 'L') llenarCola();
  }
}

void revisarInterruptores() {
  bool f = falloActivo(), c = corteActivo();
  if (f != falloActivoAnterior) {
    Serial.println(f ? "[interruptor] FALLO de conductividad ACTIVADO" : "[interruptor] fallo de conductividad liberado: recuperación");
    falloActivoAnterior = f;
  }
  if (c != corteActivoAnterior) {
    Serial.println(c ? "[interruptor] CORTE de red simulado ACTIVADO" : "[interruptor] red restablecida: se envía la cola");
    if (c && mqtt.connected()) mqtt.disconnect();
    corteActivoAnterior = c;
  }
}

// =====================================================================
//  setup / loop
// =====================================================================
void setup() {
  Serial.begin(115200);
  delay(200);
  pinMode(PIN_FALLO, INPUT_PULLUP);
  pinMode(PIN_CORTE, INPUT_PULLUP);
  pinMode(PIN_LED_OK, OUTPUT);
  pinMode(PIN_LED_FALLO, OUTPUT);
  pinMode(PIN_TRIG, OUTPUT);
  pinMode(PIN_ECHO, INPUT);
  analogReadResolution(12);
  leds(false, false);

  snprintf(arranque, sizeof(arranque), "%04lx", (unsigned long)(esp_random() & 0xFFFF));
  Serial.println();
  Serial.println("=== HidroAlerta · estación virtual " DISPOSITIVO_ID " (datos simulados) ===");
  httpActivo = USAR_HTTP && String(BACKEND_URL).indexOf("CAMBIA-ESTA-URL") < 0;
  Serial.printf("Arranque: %s\n", arranque);
  Serial.printf("HTTP: %s\n", httpActivo ? BACKEND_URL : "apagado (pon BACKEND_URL en configuracion.h para activarlo)");
  Serial.println(USAR_MQTT ? "MQTT: " MQTT_BROKER " tema " MQTT_TEMA : "MQTT: apagado");

  urlEsHttps = String(BACKEND_URL).startsWith("https://");
  if (urlEsHttps) {
#if VALIDAR_TLS
    clienteSeguro.setCACert(CERTIFICADOS_RAIZ);
#else
    clienteSeguro.setInsecure();
    Serial.println("[tls] AVISO: validación de certificado DESACTIVADA");
#endif
  }

  conectarWiFi();
  mqtt.setServer(MQTT_BROKER, MQTT_PUERTO);
  conectarMQTT();
  sincronizarReloj();                    // el contrato exige reloj antes de capturar
  falloActivoAnterior = falloActivo();
  corteActivoAnterior = corteActivo();
  imprimirAyuda();
  proximoCiclo = millis();
}

void loop() {
  leerSerial();
  revisarInterruptores();
  conectarMQTT();
  if (USAR_MQTT) mqtt.loop();            // mantiene viva la conexión con el broker

  unsigned long ahora = millis();
  if ((long)(ahora - proximoCiclo) >= 0) {
    proximoCiclo += PERIODO_MS;
    if ((long)(ahora - proximoCiclo) >= 0) proximoCiclo = ahora + PERIODO_MS;  // se atrasó: realinear
    ciclo();
  } else if (drenando) {
    // Vacía la cola una muestra a la vez, sin bloquear la siguiente captura
    drenando = !corteActivo() && enviarSiguiente();
  }
  delay(10);
}
