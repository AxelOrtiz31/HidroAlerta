// Prueba en PC de la lógica pura del firmware: g++ -std=c++17 -I../wokwi prueba_logica.cpp -o /tmp/prueba_logica_bin && /tmp/prueba
#include <cstdio>
#include <string>
#include <cstdlib>
#include "medicion.h"
#include "cola.h"

#define VERIFICAR(c) do { if (!(c)) { printf("FALLA línea %d: %s\n", __LINE__, #c); exit(1); } } while (0)

int main() {
  // Escalas: extremos y punto medio
  VERIFICAR(adcAPh(0) == 0.0f && adcAPh(4095) == 14.0f && adcAPh(2048) == 7.0f);
  VERIFICAR(adcAEc(0) == 0.0f && adcAEc(4095) == 2000.0f && adcAEc(2048) == 1000.0f);
  VERIFICAR(adcATurb(0) == 0.0f && adcATurb(4095) == 100.0f && adcATurb(2048) == 50.0f);
  // Valores de la demo: 7,1 / 600 / 4 y turbidez 35
  VERIFICAR(adcAPh(2076) == 7.1f);
  VERIFICAR(adcAEc(1229) == 600.0f);
  VERIFICAR(adcATurb(164) == 4.0f);
  VERIFICAR(adcATurb(1433) == 35.0f);

  // Cola: 61 muestras -> sobreviven las últimas 60, 1 pérdida, orden FIFO
  ColaMuestras c;
  for (int i = 1; i <= 61; i++) {
    Muestra m{};
    snprintf(m.lectura_id, sizeof m.lectura_id, "t-%04d", i);
    c.agregar(m);
  }
  VERIFICAR(c.tamano() == 60);
  VERIFICAR(c.perdidas() == 1);
  VERIFICAR(std::string(c.frente().lectura_id) == "t-0002");
  int n = 0; std::string ult;
  while (!c.vacia()) { ult = c.frente().lectura_id; c.retirar(); n++; }
  VERIFICAR(n == 60 && ult == "t-0061");
  VERIFICAR(c.perdidas() == 1);
  printf("OK: escalas, cola FIFO 61->60, pérdidas=1\n");
}
