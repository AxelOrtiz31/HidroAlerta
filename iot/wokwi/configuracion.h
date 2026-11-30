// =====================================================================
//  HidroAlerta · Estación virtual · Configuración
//  ¡OJO! Este archivo lleva el token de demo. Si compartes el proyecto
//  de Wokwi como público, borra el token antes (CONSTITUTION.md §4).
// =====================================================================
#pragma once

// Red de Wokwi (no lleva contraseña)
#define WIFI_SSID       "Wokwi-GUEST"
#define WIFI_PASSWORD   ""

// ---------- MQTT (servidor.py --fuente mqtt). Funciona sin configurar nada más ----------
#define USAR_MQTT       1
#define MQTT_BROKER     "broker.hivemq.com"
#define MQTT_PUERTO     1883
#define MQTT_TEMA       "agua/rodrigo123/datos"   // igual que TEMA en modelo.py

// ---------- HTTP con el contrato HidroAlerta (servidor.py --fuente wokwi_http) ----------
// Se activa solo cuando cambias BACKEND_URL; mientras diga CAMBIA-ESTA-URL queda apagado.
#define USAR_HTTP       1

// URL pública del backend, SIN barra al final. Ejemplos:
//   "https://<tu-codespace>-8000.app.github.dev/api/v1"  (Codespaces, puerto 8000 en Public)
//   "https://abc123.trycloudflare.com/api/v1"   (servidor de prueba con túnel)
//   "https://hidroalerta.onrender.com/api/v1"   (backend real de Datos 1)
//   "http://host.wokwi.internal:8000/api/v1"    (Wokwi en VS Code + IoT Gateway)
#define BACKEND_URL     "https://CAMBIA-ESTA-URL.trycloudflare.com/api/v1"

// Token del dispositivo (debe ser el mismo DEVICE_TOKEN del servidor)
#define DEVICE_TOKEN    "token-demo-cambiar"

// Identidad del dispositivo según el contrato
#define DISPOSITIVO_ID  "esp32-01"

// 1 = valida el certificado HTTPS del servidor (lo que pide el plan de IoT).
// 0 = acepta cualquier certificado (solo para depurar si falla el TLS).
#define VALIDAR_TLS     1
