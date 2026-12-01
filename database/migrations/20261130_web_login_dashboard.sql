-- Esquema mínimo compatible con el login y el tablero web de HidroAlerta.
-- Migración aditiva para la demo. No elimina ni modifica public.perfiles.

create table if not exists public.fuentes (
  fuente_id text primary key,
  nombre text not null,
  ubicacion text not null,
  tipo text not null,
  caracteristicas text not null default '',
  creada_en timestamptz not null default now()
);

create table if not exists public.dispositivos (
  dispositivo_id text primary key,
  fuente_id text not null references public.fuentes(fuente_id),
  estado text not null default 'sin_datos'
    check (estado in ('activo', 'fallo', 'desconectado', 'sin_datos')),
  detalle text,
  ultimo_contacto timestamptz,
  creado_en timestamptz not null default now()
);

create table if not exists public.lecturas (
  dispositivo_id text not null references public.dispositivos(dispositivo_id),
  lectura_id text not null,
  fuente_id text not null references public.fuentes(fuente_id),
  capturada_en timestamptz not null,
  recibida_en timestamptz not null default now(),
  ph numeric(5, 2) not null check (ph between 0 and 14),
  conductividad_us_cm numeric(10, 2) not null check (conductividad_us_cm >= 0),
  turbidez_ntu numeric(10, 2) not null check (turbidez_ntu >= 0),
  fuera_de_rango text[] not null default '{}',
  clase_ml text check (clase_ml in ('habitual', 'atipica')),
  version_perfil text not null default 'demo-v1',
  version_modelo text not null default 'sin-modelo',
  primary key (dispositivo_id, lectura_id)
);

create index if not exists idx_hidro_lecturas_dispositivo_capturada
  on public.lecturas (dispositivo_id, capturada_en desc);

create table if not exists public.alertas (
  dispositivo_id text not null,
  lectura_id text not null,
  indicadores text[] not null,
  motivos text[] not null,
  prioridad text not null check (prioridad in ('alta', 'revision')),
  estado text not null default 'pendiente'
    check (estado in ('pendiente', 'atendida')),
  primary key (dispositivo_id, lectura_id),
  foreign key (dispositivo_id, lectura_id)
    references public.lecturas (dispositivo_id, lectura_id) on delete cascade
);

alter table public.fuentes enable row level security;
alter table public.dispositivos enable row level security;
alter table public.lecturas enable row level security;
alter table public.alertas enable row level security;

grant select on public.fuentes, public.dispositivos, public.lecturas, public.alertas to authenticated;

drop policy if exists hidro_demo_select on public.fuentes;
create policy hidro_demo_select on public.fuentes
  for select to authenticated using (fuente_id = 'canal-demo');

drop policy if exists hidro_demo_select on public.dispositivos;
create policy hidro_demo_select on public.dispositivos
  for select to authenticated using (dispositivo_id = 'esp32-01');

drop policy if exists hidro_demo_select on public.lecturas;
create policy hidro_demo_select on public.lecturas
  for select to authenticated using (dispositivo_id = 'esp32-01');

drop policy if exists hidro_demo_select on public.alertas;
create policy hidro_demo_select on public.alertas
  for select to authenticated using (dispositivo_id = 'esp32-01');

insert into public.fuentes (fuente_id, nombre, ubicacion, tipo, caracteristicas)
values (
  'canal-demo',
  'Canal de riego de demostración',
  'Valle de demostración, México',
  'riego',
  'Cauce superficial simulado'
)
on conflict (fuente_id) do nothing;

insert into public.dispositivos (dispositivo_id, fuente_id)
values ('esp32-01', 'canal-demo')
on conflict (dispositivo_id) do nothing;

do $$
begin
  if exists (select 1 from pg_publication where pubname = 'supabase_realtime') then
    if not exists (
      select 1 from pg_publication_tables
      where pubname = 'supabase_realtime' and schemaname = 'public' and tablename = 'lecturas'
    ) then
      alter publication supabase_realtime add table public.lecturas;
    end if;
    if not exists (
      select 1 from pg_publication_tables
      where pubname = 'supabase_realtime' and schemaname = 'public' and tablename = 'alertas'
    ) then
      alter publication supabase_realtime add table public.alertas;
    end if;
  end if;
end
$$;
