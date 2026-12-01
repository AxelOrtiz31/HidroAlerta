-- HidroAlerta: perfiles de cliente, contraseña inicial y RLS por estación.
-- Aditiva: conserva perfiles y mediciones; no asigna estaciones a cuentas existentes.

create table if not exists public.perfiles (
  id uuid primary key references auth.users(id) on delete cascade,
  nombre text,
  correo text,
  created_at timestamptz not null default now()
);

alter table public.perfiles
  add column if not exists rol text not null default 'cliente',
  add column if not exists debe_cambiar_contrasena boolean not null default false,
  add column if not exists dispositivo_id text,
  add column if not exists contrasena_temporal_hash text;

do $$
begin
  if not exists (
    select 1 from pg_constraint
    where conrelid = 'public.perfiles'::regclass
      and conname = 'perfiles_rol_check'
  ) then
    alter table public.perfiles
      add constraint perfiles_rol_check check (rol in ('administrador', 'cliente'));
  end if;
  if not exists (
    select 1 from pg_constraint
    where conrelid = 'public.perfiles'::regclass
      and conname = 'perfiles_dispositivo_id_fkey'
  ) then
    alter table public.perfiles
      add constraint perfiles_dispositivo_id_fkey
      foreign key (dispositivo_id) references public.dispositivos(dispositivo_id)
      on delete set null;
  end if;
end
$$;

create index if not exists idx_hidro_perfiles_dispositivo
  on public.perfiles (dispositivo_id) where dispositivo_id is not null;

create unique index if not exists idx_hidro_administrador_unico
  on public.perfiles (rol) where rol = 'administrador';

alter table public.perfiles enable row level security;
revoke all on public.perfiles from anon, authenticated;
grant select (id, nombre, correo, created_at, rol, debe_cambiar_contrasena, dispositivo_id)
  on public.perfiles to authenticated;
drop policy if exists perfiles_select_propios on public.perfiles;
drop policy if exists perfiles_select_propio on public.perfiles;
drop policy if exists perfiles_update_propio on public.perfiles;
create policy perfiles_select_propios on public.perfiles
  for select to authenticated using (id = (select auth.uid()));

-- SECURITY DEFINER limita la consulta auxiliar a auth.uid() y omite recursión RLS.
create or replace function public.hidro_puede_ver_dispositivo(p_dispositivo_id text)
returns boolean
language sql
stable
security definer
set search_path = ''
as $$
  select exists (
    select 1
    from public.perfiles p
    where p.id = (select auth.uid())
      and p.debe_cambiar_contrasena = false
      and (
        p.rol = 'administrador'
        or (p.rol = 'cliente' and p.dispositivo_id = p_dispositivo_id)
      )
  );
$$;
revoke all on function public.hidro_puede_ver_dispositivo(text) from public;
grant execute on function public.hidro_puede_ver_dispositivo(text) to authenticated;

-- Se reemplazan las políticas de demo para que no concedan acceso a todo usuario autenticado.
drop policy if exists hidro_demo_select on public.fuentes;
drop policy if exists hidro_demo_select on public.dispositivos;
drop policy if exists hidro_demo_select on public.lecturas;
drop policy if exists hidro_demo_select on public.alertas;
drop policy if exists hidro_estacion_select on public.fuentes;
drop policy if exists hidro_estacion_select on public.dispositivos;
drop policy if exists hidro_estacion_select on public.lecturas;
drop policy if exists hidro_estacion_select on public.alertas;

create policy hidro_estacion_select on public.fuentes
  for select to authenticated using (
    exists (
      select 1 from public.dispositivos d
      where d.fuente_id = fuentes.fuente_id
        and public.hidro_puede_ver_dispositivo(d.dispositivo_id)
    )
  );
create policy hidro_estacion_select on public.dispositivos
  for select to authenticated using (public.hidro_puede_ver_dispositivo(dispositivo_id));
create policy hidro_estacion_select on public.lecturas
  for select to authenticated using (public.hidro_puede_ver_dispositivo(dispositivo_id));
create policy hidro_estacion_select on public.alertas
  for select to authenticated using (public.hidro_puede_ver_dispositivo(dispositivo_id));
