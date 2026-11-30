// =====================================================================
//  HidroAlerta · Estación virtual · Configuración
//  ¡OJO! Este archivo lleva el token de demo. Si compartes el proyecto
//  de Wokwi como público, borra el token antes (CONSTITUTION.md §4).
// =====================================================================
#pragma once

// Red de Wokwi (no lleva contraseña)
#define WIFI_SSID       "Wokwi-GUEST"
#define WIFI_PASSWORD   ""

// URL pública del backend, SIN barra al final. Ejemplos:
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
