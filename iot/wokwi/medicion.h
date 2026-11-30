// Conversión de ADC (0–4095) a unidades del contrato. Sin dependencias de Arduino.
#pragma once
#include <math.h>

const int ADC_MAX = 4095;
const float PH_MAX = 14.0f;
const float EC_MAX_US_CM = 2000.0f;
const float TURB_MAX_NTU = 100.0f;

inline float redondear(float v, int decimales) {
  float k = 1.0f;
  for (int i = 0; i < decimales; i++) k *= 10.0f;
  return roundf(v * k) / k;
}

// Escala lineal; los extremos 0 y 4095 son lecturas válidas.
inline float adcAPh(int adc)   { return redondear(adc * PH_MAX / ADC_MAX, 1); }
inline float adcAEc(int adc)   { return redondear(adc * EC_MAX_US_CM / ADC_MAX, 0); }
inline float adcATurb(int adc) { return redondear(adc * TURB_MAX_NTU / ADC_MAX, 1); }
