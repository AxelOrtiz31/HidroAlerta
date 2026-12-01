-- Distancia opcional del sensor ultrasónico a la superficie, en centímetros.
alter table public.lecturas
  add column distancia_cm numeric(5, 2)
  constraint hidro_lecturas_distancia_cm_rango check (distancia_cm between 0 and 400);
