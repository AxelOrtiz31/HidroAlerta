-- Las políticas de estación se aplican solamente a sesiones autenticadas.
revoke execute on function public.hidro_puede_ver_dispositivo(text) from anon;
