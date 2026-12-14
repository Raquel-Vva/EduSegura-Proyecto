-- ============================================================
-- 04_rls.sql - Row Level Security en calificaciones y asistencias
-- ============================================================
ALTER TABLE calificaciones ENABLE ROW LEVEL SECURITY;
ALTER TABLE asistencias   ENABLE ROW LEVEL SECURITY;
ALTER TABLE calificaciones FORCE ROW LEVEL SECURITY;
ALTER TABLE asistencias   FORCE ROW LEVEL SECURITY;

-- ---------- CALIFICACIONES ----------
-- admin_sistema: ve y modifica todo
CREATE POLICY pol_admin_calif ON calificaciones
FOR ALL TO admin_sistema
USING (true) WITH CHECK (true);

-- profesor_rol: solo calificaciones de SUS cursos (SELECT, INSERT, UPDATE)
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

-- estudiante_rol: solo SUS calificaciones (solo lectura)
CREATE POLICY pol_estudiante_calif ON calificaciones
FOR SELECT TO estudiante_rol
USING (estudiante_id = current_setting('app.estudiante_id', true)::INTEGER);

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

--revisa quien es el dueño
select tableowner from pg_tables where tablename = 'calificaciones';

ALTER TABLE calificaciones OWNER TO postgres;
