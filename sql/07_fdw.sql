-- === CONECTADO A edusegura ===
CREATE EXTENSION IF NOT EXISTS postgres_fdw;

DROP SERVER IF EXISTS servidor_sede CASCADE;
CREATE SERVER servidor_sede
FOREIGN DATA WRAPPER postgres_fdw
OPTIONS (host 'localhost', dbname 'edusegura_sede', port '5432');

CREATE USER MAPPING FOR admin_sistema
SERVER servidor_sede
OPTIONS (user 'lector_fdw', password 'Lector2026$');

DROP FOREIGN TABLE IF EXISTS inventario_remoto;
CREATE FOREIGN TABLE inventario_remoto (
    id_libro INTEGER,
    titulo VARCHAR(100),
    stock INTEGER
) SERVER servidor_sede OPTIONS (table_name 'inventario_libros');

GRANT SELECT ON inventario_remoto TO admin_sistema;
