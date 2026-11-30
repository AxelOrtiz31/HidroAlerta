// Cola FIFO de muestras pendientes (RF-20). Sin dependencias de Arduino.
#pragma once
#include <stdint.h>
#include <string.h>

const int COLA_CAPACIDAD = 60;

struct Muestra {
  char lectura_id[32];
  char capturada_en[24];  // "2026-11-30T18:00:00Z"
  float ph;
  float conductividad_us_cm;
  float turbidez_ntu;
};

class ColaMuestras {
 public:
  // Si está llena descarta la más antigua y cuenta la pérdida.
  void agregar(const Muestra &m) {
    if (n_ == COLA_CAPACIDAD) {
      cabeza_ = (cabeza_ + 1) % COLA_CAPACIDAD;
      n_--;
      perdidas_++;
    }
    datos_[(cabeza_ + n_) % COLA_CAPACIDAD] = m;
    n_++;
  }
  bool vacia() const { return n_ == 0; }
  int tamano() const { return n_; }
  uint32_t perdidas() const { return perdidas_; }
  const Muestra &frente() const { return datos_[cabeza_]; }
  void retirar() {
    if (n_ == 0) return;
    cabeza_ = (cabeza_ + 1) % COLA_CAPACIDAD;
    n_--;
  }

 private:
  Muestra datos_[COLA_CAPACIDAD];
  int cabeza_ = 0;
  int n_ = 0;
  uint32_t perdidas_ = 0;
};
