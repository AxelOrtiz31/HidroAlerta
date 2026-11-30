-- =====================================================================
-- Hidro Alerta - Script de base de datos para Supabase (PostgreSQL)
-- Ejecutar completo en: Supabase > SQL Editor > New query
-- =====================================================================

-- ---------------------------------------------------------------------
-- 1. TABLAS
-- ---------------------------------------------------------------------

create table if not exists public.instituciones (
  id          uuid primary key default gen_random_uuid(),
  nombre      text not null unique,
  tipo        text not null check (tipo in ('ambiental','agricola','riego','otro')),
  created_at  timestamptz not null default now()
);

-- Perfil ligado a auth.users (Supabase Auth guarda las credenciales)
create table if not exists public.perfiles (
  id              uuid primary key references auth.users(id) on delete cascade,
  nombre          text,
  correo          text,
  rol             text not null default 'consulta'
                  check (rol in ('administrador','analista','consulta')),
  institucion_id  uuid references public.instituciones(id) on delete set null,
  activo          boolean not null default true,
  created_at      timestamptz not null default now()
);

create table if not exists public.estaciones (
  id                uuid primary key default gen_random_uuid(),
  nombre            text not null,
  latitud           double precision,
  longitud          double precision,
  tipo              text not null check (tipo in ('ambiental_industrial','riego')),
  institucion_id    uuid references public.instituciones(id) on delete set null,
  estado            text not null default 'activa'
                    check (estado in ('activa','inactiva','mantenimiento')),
  -- Se guarda el HASH de la clave del dispositivo, nunca la clave en texto plano
  device_key_hash   text unique,
  ultima_lectura    timestamptz,
  created_at        timestamptz not null default now()
);

create table if not exists public.lecturas (
  id             bigint generated always as identity primary key,
  estacion_id    uuid not null references public.estaciones(id) on delete cascade,
  ts             timestamptz not null default now(),
  ph             numeric(5,2),
  conductividad  numeric(8,3),   -- mS/cm
  turbidez       numeric(8,2),   -- NTU
  nivel          numeric(8,2),   -- cm
  temperatura    numeric(5,2)    -- grados C
);

create index if not exists idx_lecturas_estacion_ts
  on public.lecturas (estacion_id, ts desc);

create table if not exists public.umbrales (
  id            uuid primary key default gen_random_uuid(),
  parametro     text not null
                check (parametro in ('ph','conductividad','turbidez','nivel','temperatura')),
  tipo_uso      text not null check (tipo_uso in ('ambiental_industrial','riego')),
  minimo        numeric,
  maximo        numeric,
  definido_por  uuid references public.perfiles(id) on delete set null,
  updated_at    timestamptz not null default now(),
  unique (parametro, tipo_uso)
);

create table if not exists public.predicciones (
  id                      uuid primary key default gen_random_uuid(),
  estacion_id             uuid not null references public.estaciones(id) on delete cascade,
  parametro               text not null
                          check (parametro in ('ph','conductividad','turbidez','nivel','temperatura')),
  generada_en             timestamptz not null default now(),
  ts_objetivo             timestamptz not null,
  valor_pronosticado      numeric,
  horas_para_salir_rango  numeric,   -- null si no se espera salir de rango
  modelo                  text
);

create index if not exists idx_predicciones_estacion
  on public.predicciones (estacion_id, generada_en desc);

create table if not exists public.alertas (
  id            uuid primary key default gen_random_uuid(),
  estacion_id   uuid not null references public.estaciones(id) on delete cascade,
  tipo          text not null check (tipo in ('medicion','pronostico')),
  parametro     text not null
                check (parametro in ('ph','conductividad','turbidez','nivel','temperatura')),
  severidad     text not null default 'media'
                check (severidad in ('baja','media','alta','critica')),
  estado        text not null default 'nueva' check (estado in ('nueva','atendida')),
  valor         numeric,
  mensaje       text,
  creada_en     timestamptz not null default now(),
  atendida_por  uuid references public.perfiles(id) on delete set null,
  atendida_en   timestamptz
);

create index if not exists idx_alertas_estacion_estado
  on public.alertas (estacion_id, estado, creada_en desc);

create table if not exists public.bitacora (
  id          bigint generated always as identity primary key,
  usuario_id  uuid references public.perfiles(id) on delete set null,
  accion      text not null,
  tabla       text,
  detalle     jsonb,
  creada_en   timestamptz not null default now()
);

-- ---------------------------------------------------------------------
-- 2. FUNCIONES AUXILIARES PARA RLS
-- ---------------------------------------------------------------------

create or replace function public.es_admin()
returns boolean
language sql stable security definer set search_path = ''
as $$
  select exists (
    select 1 from public.perfiles
    where id = (select auth.uid()) and rol = 'administrador' and activo
  );
$$;

create or replace function public.mi_institucion()
returns uuid
language sql stable security definer set search_path = ''
as $$
  select institucion_id from public.perfiles
  where id = (select auth.uid()) and activo;
$$;

create or replace function public.puede_ver_estacion(p_estacion uuid)
returns boolean
language sql stable security definer set search_path = ''
as $$
  select public.es_admin()
      or exists (
        select 1 from public.estaciones e
        where e.id = p_estacion
          and e.institucion_id is not null
          and e.institucion_id = public.mi_institucion()
      );
$$;

-- ---------------------------------------------------------------------
-- 3. CREAR PERFIL AUTOMATICAMENTE AL REGISTRAR UN USUARIO
-- ---------------------------------------------------------------------

create or replace function public.handle_new_user()
returns trigger
language plpgsql security definer set search_path = ''
as $$
begin
  insert into public.perfiles (id, correo, nombre)
  values (new.id, new.email, coalesce(new.raw_user_meta_data->>'nombre', new.email));
  return new;
end;
$$;

drop trigger if exists on_auth_user_created on auth.users;
create trigger on_auth_user_created
  after insert on auth.users
  for each row execute function public.handle_new_user();

-- ---------------------------------------------------------------------
-- 4. ALERTAS AUTOMATICAS POR MEDICION FUERA DE RANGO
-- ---------------------------------------------------------------------

create or replace function public.evaluar_lectura()
returns trigger
language plpgsql security definer set search_path = ''
as $$
declare
  r        record;
  v        numeric;
  rango    numeric;
  exceso   numeric;
  sev      text;
begin
  update public.estaciones set ultima_lectura = new.ts where id = new.estacion_id;

  for r in
    select u.parametro, u.minimo, u.maximo
    from public.umbrales u
    join public.estaciones e on e.id = new.estacion_id and e.tipo = u.tipo_uso
  loop
    v := (to_jsonb(new) ->> r.parametro)::numeric;
    continue when v is null;

    if (r.minimo is not null and v < r.minimo) or (r.maximo is not null and v > r.maximo) then
      rango  := greatest(coalesce(r.maximo, v) - coalesce(r.minimo, v), 1);
      exceso := case
                  when r.minimo is not null and v < r.minimo then r.minimo - v
                  else v - r.maximo
                end;
      sev := case
               when exceso / rango > 0.5 then 'critica'
               when exceso / rango > 0.2 then 'alta'
               else 'media'
             end;

      -- Evita duplicar alertas: una nueva por parametro y estacion a la vez
      if not exists (
        select 1 from public.alertas a
        where a.estacion_id = new.estacion_id
          and a.parametro = r.parametro
          and a.tipo = 'medicion'
          and a.estado = 'nueva'
      ) then
        insert into public.alertas (estacion_id, tipo, parametro, severidad, valor, mensaje)
        values (
          new.estacion_id, 'medicion', r.parametro, sev, v,
          format('%s fuera de rango: %s (permitido %s a %s)',
                 r.parametro, v, coalesce(r.minimo::text,'-'), coalesce(r.maximo::text,'-'))
        );
      end if;
    end if;
  end loop;

  return new;
end;
$$;

drop trigger if exists trg_evaluar_lectura on public.lecturas;
create trigger trg_evaluar_lectura
  after insert on public.lecturas
  for each row execute function public.evaluar_lectura();

-- ---------------------------------------------------------------------
-- 5. AGREGADOS PARA EL DASHBOARD KPI (promedios/max/min por hora)
-- ---------------------------------------------------------------------

create materialized view if not exists public.lecturas_hora as
select
  estacion_id,
  date_trunc('hour', ts)  as hora,
  avg(ph)::numeric(5,2)             as ph_prom,
  min(ph)                           as ph_min,
  max(ph)                           as ph_max,
  avg(conductividad)::numeric(8,3)  as cond_prom,
  max(conductividad)                as cond_max,
  avg(turbidez)::numeric(8,2)       as turb_prom,
  max(turbidez)                     as turb_max,
  avg(nivel)::numeric(8,2)          as nivel_prom,
  avg(temperatura)::numeric(5,2)    as temp_prom,
  count(*)                          as n_lecturas
from public.lecturas
group by estacion_id, date_trunc('hour', ts);

create unique index if not exists idx_lecturas_hora
  on public.lecturas_hora (estacion_id, hora);

-- Refrescar con pg_cron (Database > Extensions > pg_cron) o desde tu script de ML:
--   select public.refrescar_lecturas_hora();
create or replace function public.refrescar_lecturas_hora()
returns void
language sql security definer set search_path = ''
as $$
  refresh materialized view concurrently public.lecturas_hora;
$$;

-- La vista materializada no admite RLS: se expone solo mediante esta vista filtrada
create or replace view public.v_lecturas_hora
with (security_invoker = false) as
select * from public.lecturas_hora
where public.puede_ver_estacion(estacion_id);

revoke all on public.lecturas_hora from anon, authenticated;
grant select on public.v_lecturas_hora to authenticated;

-- ---------------------------------------------------------------------
-- 6. ROW LEVEL SECURITY
-- ---------------------------------------------------------------------

alter table public.instituciones enable row level security;
alter table public.perfiles      enable row level security;
alter table public.estaciones    enable row level security;
alter table public.lecturas      enable row level security;
alter table public.umbrales      enable row level security;
alter table public.predicciones  enable row level security;
alter table public.alertas       enable row level security;
alter table public.bitacora      enable row level security;

-- instituciones
create policy "instituciones_select" on public.instituciones
  for select to authenticated using (true);
create policy "instituciones_admin" on public.instituciones
  for all to authenticated using (public.es_admin()) with check (public.es_admin());

-- perfiles
create policy "perfiles_select" on public.perfiles
  for select to authenticated
  using (id = (select auth.uid()) or public.es_admin());
create policy "perfiles_admin" on public.perfiles
  for all to authenticated using (public.es_admin()) with check (public.es_admin());

-- estaciones
create policy "estaciones_select" on public.estaciones
  for select to authenticated using (public.puede_ver_estacion(id));
create policy "estaciones_admin" on public.estaciones
  for all to authenticated using (public.es_admin()) with check (public.es_admin());

-- lecturas (solo lectura para usuarios; los sensores escriben con la service role
-- desde la Edge Function, que se salta RLS)
create policy "lecturas_select" on public.lecturas
  for select to authenticated using (public.puede_ver_estacion(estacion_id));

-- umbrales
create policy "umbrales_select" on public.umbrales
  for select to authenticated using (true);
create policy "umbrales_admin" on public.umbrales
  for all to authenticated using (public.es_admin()) with check (public.es_admin());

-- predicciones (las escribe el script de ML con la service role)
create policy "predicciones_select" on public.predicciones
  for select to authenticated using (public.puede_ver_estacion(estacion_id));

-- alertas: admin y analistas de la institucion pueden marcarlas como atendidas
create policy "alertas_select" on public.alertas
  for select to authenticated using (public.puede_ver_estacion(estacion_id));
create policy "alertas_update" on public.alertas
  for update to authenticated
  using (
    public.es_admin() or (
      public.puede_ver_estacion(estacion_id) and exists (
        select 1 from public.perfiles p
        where p.id = (select auth.uid()) and p.rol = 'analista' and p.activo
      )
    )
  )
  with check (public.puede_ver_estacion(estacion_id));

-- bitacora
create policy "bitacora_select" on public.bitacora
  for select to authenticated using (public.es_admin());
create policy "bitacora_insert" on public.bitacora
  for insert to authenticated with check (usuario_id = (select auth.uid()));

-- ---------------------------------------------------------------------
-- 7. REALTIME (el dashboard se actualiza solo)
-- ---------------------------------------------------------------------

alter publication supabase_realtime add table public.lecturas;
alter publication supabase_realtime add table public.alertas;

-- ---------------------------------------------------------------------
-- 8. DATOS INICIALES (ajusta los umbrales con la normatividad aplicable)
-- ---------------------------------------------------------------------

insert into public.instituciones (nombre, tipo) values
  ('PROFEPA', 'ambiental'),
  ('CONAGUA', 'ambiental'),
  ('SADER',   'agricola')
on conflict (nombre) do nothing;

-- Valores de EJEMPLO. conductividad en mS/cm, turbidez en NTU, nivel en cm.
insert into public.umbrales (parametro, tipo_uso, minimo, maximo) values
  ('ph',            'riego',                6.5, 8.4),
  ('conductividad', 'riego',                0,   3.0),
  ('turbidez',      'riego',                0,   50),
  ('temperatura',   'riego',                5,   35),
  ('ph',            'ambiental_industrial', 6.0, 9.0),
  ('conductividad', 'ambiental_industrial', 0,   3.0),
  ('turbidez',      'ambiental_industrial', 0,   100),
  ('temperatura',   'ambiental_industrial', 5,   40)
on conflict (parametro, tipo_uso) do nothing;

-- ---------------------------------------------------------------------
-- 9. PRIMER ADMINISTRADOR
-- ---------------------------------------------------------------------
-- 1) Crea tu usuario en Authentication > Users (o registrate desde la app).
-- 2) Ejecuta esto con tu correo para volverte administrador:
--
-- update public.perfiles set rol = 'administrador' where correo = 'tu_correo@ejemplo.com';
