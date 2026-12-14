-- ============================================================
-- 00_esquema_sede.sql
-- IMPORTANTE: Este script se debe ejecutar en una base de datos 
-- NUEVA llamada 'edusegura_sede', NO en 'edusegura'.
-- ============================================================
CREATE TABLE inventario_libros (
    id_libro SERIAL PRIMARY KEY,
    titulo VARCHAR(100),
    stock INTEGER
);

INSERT INTO inventario_libros (titulo, stock) VALUES
('Álgebra de Baldor', 50),
('Física Conceptual - Hewitt', 30),
('Biología - Audesirk', 20);

CREATE ROLE lector_fdw LOGIN PASSWORD 'Lector2026$';
GRANT USAGE ON SCHEMA public TO lector_fdw;
GRANT SELECT ON inventario_libros TO lector_fdw;