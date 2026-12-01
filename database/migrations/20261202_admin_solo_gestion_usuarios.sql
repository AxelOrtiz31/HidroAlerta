-- La cuenta administradora conserva la gestión de usuarios, sin acceso a lecturas.
-- Reemplaza el predicado usado por las políticas RLS existentes en REST y Realtime.
-- No modifica clientes, asignaciones, registros históricos ni Auth.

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
      and p.rol = 'cliente'
      and p.debe_cambiar_contrasena = false
      and p.dispositivo_id = p_dispositivo_id
  );
$$;

revoke all on function public.hidro_puede_ver_dispositivo(text) from public;
grant execute on function public.hidro_puede_ver_dispositivo(text) to authenticated;
