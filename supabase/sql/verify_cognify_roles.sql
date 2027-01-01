SELECT
    rolname,
    rolcanlogin,
    rolsuper,
    rolcreatedb,
    rolcreaterole,
    rolbypassrls,
    pg_has_role(rolname, 'authenticated', 'MEMBER') AS can_set_authenticated
FROM pg_roles
WHERE rolname IN ('cognify_app', 'cognify_worker')
ORDER BY rolname;
