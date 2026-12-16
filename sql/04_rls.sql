-- ============================================================
-- 04_rls.sql - Row Level Security en calificaciones y asistencias
-- ============================================================
BEGIN;

ALTER TABLE calificaciones ENABLE ROW LEVEL SECURITY;
ALTER TABLE asistencias   ENABLE ROW LEVEL SECURITY;
ALTER TABLE calificaciones FORCE ROW LEVEL SECURITY;
ALTER TABLE asistencias   FORCE ROW LEVEL SECURITY;

-- Asegurar dueño para FORCE RLS
ALTER TABLE calificaciones OWNER TO postgres;
ALTER TABLE asistencias   OWNER TO postgres;

-- Eliminar políticas previas si se vuelve a ejecutar el script
DROP POLICY IF EXISTS pol_admin_calif ON calificaciones;
DROP POLICY IF EXISTS pol_profesor_calif ON calificaciones;
DROP POLICY IF EXISTS pol_estudiante_calif ON calificaciones;
DROP POLICY IF EXISTS pol_auditor_calif ON calificaciones;

DROP POLICY IF EXISTS pol_admin_asist ON asistencias;
DROP POLICY IF EXISTS pol_profesor_asist ON asistencias;
DROP POLICY IF EXISTS pol_estudiante_asist ON asistencias;
DROP POLICY IF EXISTS pol_auditor_asist ON asistencias;

-- ---------- CALIFICACIONES ----------
CREATE POLICY pol_admin_calif ON calificaciones
FOR ALL TO admin_sistema
USING (true) WITH CHECK (true);

CREATE POLICY pol_profesor_calif ON calificaciones
FOR ALL TO profesor_rol
USING (
    curso_id IN (SELECT id_curso FROM cursos
                 WHERE id_profesor = current_setting('app.profesor_id', true)::INTEGER)
)
WITH CHECK (
    curso_id IN (SELECT id_curso FROM cursos
                 WHERE id_profesor = current_setting('app.profesor_id', true)::INTEGER)
);

CREATE POLICY pol_estudiante_calif ON calificaciones
FOR SELECT TO estudiante_rol
USING (estudiante_id = current_setting('app.estudiante_id', true)::INTEGER);

CREATE POLICY pol_auditor_calif ON calificaciones
FOR SELECT TO auditor_rol
USING (true);

-- ---------- ASISTENCIAS ----------
CREATE POLICY pol_admin_asist ON asistencias
FOR ALL TO admin_sistema
USING (true) WITH CHECK (true);

CREATE POLICY pol_profesor_asist ON asistencias
FOR ALL TO profesor_rol
USING (
    curso_id IN (SELECT id_curso FROM cursos
                 WHERE id_profesor = current_setting('app.profesor_id', true)::INTEGER)
)
WITH CHECK (
    curso_id IN (SELECT id_curso FROM cursos
                 WHERE id_profesor = current_setting('app.profesor_id', true)::INTEGER)
);

CREATE POLICY pol_estudiante_asist ON asistencias
FOR SELECT TO estudiante_rol
USING (estudiante_id = current_setting('app.estudiante_id', true)::INTEGER);

CREATE POLICY pol_auditor_asist ON asistencias
FOR SELECT TO auditor_rol
USING (true);

COMMIT;
