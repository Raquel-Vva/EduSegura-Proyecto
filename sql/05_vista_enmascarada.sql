-- ============================================================
-- 05_vista_enmascarada.sql
-- ============================================================
CREATE OR REPLACE FUNCTION mask_nombre(nombre TEXT)
RETURNS TEXT AS $$
SELECT LEFT(nombre, 1) || REPEAT('*', GREATEST(LENGTH(nombre) - 1, 0))
$$ LANGUAGE SQL IMMUTABLE;

CREATE OR REPLACE FUNCTION mask_ci(ci TEXT)
RETURNS TEXT AS $$
SELECT REPEAT('*', GREATEST(LENGTH(ci) - 3, 0)) || RIGHT(ci, 3)
$$ LANGUAGE SQL IMMUTABLE;

CREATE OR REPLACE FUNCTION mask_email(email TEXT)
RETURNS TEXT AS $$
SELECT LEFT(email, 1) || '****@' || SPLIT_PART(email, '@', 2)
$$ LANGUAGE SQL IMMUTABLE;

CREATE OR REPLACE FUNCTION mask_telefono(tel TEXT)
RETURNS TEXT AS $$
SELECT 'XXXXXX' || RIGHT(tel, 2)
$$ LANGUAGE SQL IMMUTABLE;

GRANT USAGE ON SCHEMA public TO profesor_rol, estudiante_rol;
GRANT SELECT ON estudiantes, cursos, inscripciones TO profesor_rol;
GRANT SELECT, UPDATE ON calificaciones TO profesor_rol;
GRANT SELECT ON cursos, calificaciones, asistencias TO estudiante_rol;

-- Vista enmascarada (admin ve todo, los demás ven enmascarado)
CREATE OR REPLACE VIEW vista_estudiantes_masked AS
SELECT
    id,
    CASE WHEN current_user = 'admin_sistema' THEN nombre ELSE mask_nombre(nombre) END AS nombre,
    CASE WHEN current_user = 'admin_sistema' THEN ci       ELSE mask_ci(ci)             END AS ci,
    CASE WHEN current_user = 'admin_sistema' THEN email    ELSE mask_email(email)       END AS email,
    CASE WHEN current_user = 'admin_sistema' THEN telefono ELSE mask_telefono(telefono) END AS telefono,
    grado
FROM estudiantes;

GRANT SELECT ON vista_estudiantes_masked TO estudiante_rol, profesor_rol;
GRANT SELECT ON vista_estudiantes_masked TO admin_sistema;