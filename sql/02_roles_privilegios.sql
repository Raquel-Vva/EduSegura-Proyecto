-- Eliminar roles si existen (desconectar primero)
DROP ROLE IF EXISTS admin_sistema;
DROP ROLE IF EXISTS auditor_rol;
DROP ROLE IF EXISTS profesor_rol;
DROP ROLE IF EXISTS estudiante_rol;

-- Roles con LOGIN y contraseña (SCRAM se aplica automáticamente)
CREATE ROLE admin_sistema LOGIN PASSWORD 'Admin2026$';
CREATE ROLE auditor_rol LOGIN PASSWORD 'Audit2026$';
CREATE ROLE profesor_rol LOGIN PASSWORD 'Prof2026$';
CREATE ROLE estudiante_rol LOGIN PASSWORD 'Est2026$';

-- Permiso base para usar el esquema
GRANT USAGE ON SCHEMA public TO admin_sistema, profesor_rol, estudiante_rol;

-- ADMIN: acceso total a las tablas
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO admin_sistema;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO admin_sistema;
GRANT SELECT ON estudiantes TO admin_sistema;
GRANT SELECT ON log_calificaciones TO admin_sistema;
GRANT SELECT ON log_calificaciones TO auditor_rol, admin_sistema;

-- AUDITOR: Solo lectura de todas las tablas, sin permiso de modificar nada
GRANT USAGE ON SCHEMA public TO auditor_rol;
GRANT SELECT ON estudiantes, cursos, calificaciones, asistencias TO auditor_rol;
GRANT SELECT ON vista_estudiantes_masked TO auditor_rol;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO auditor_rol;
GRANT SELECT ON asistencias TO auditor_rol;

-- PROFESOR: solo lectura de estudiantes y calificaciones, y escritura de notas
GRANT SELECT ON estudiantes, cursos, inscripciones TO profesor_rol;
GRANT SELECT, UPDATE ON calificaciones TO profesor_rol;
GRANT SELECT, INSERT, UPDATE ON asistencias TO profesor_rol;
GRANT USAGE, SELECT ON SEQUENCE calificaciones_id_calificacion_seq TO profesor_rol;
GRANT SELECT ON profesores TO profesor_rol;


-- ESTUDIANTE: solo lectura de sus cursos y sus calificaciones (RLS filtrará filas)
GRANT SELECT ON cursos, calificaciones, asistencias, estudiantes TO estudiante_rol;

-- Revocar accesos públicos por defecto
REVOKE ALL ON ALL TABLES IN SCHEMA public FROM PUBLIC;

-- Política para que el auditor vea TODAS las filas de asistencias
CREATE POLICY pol_auditor_asist ON asistencias
FOR SELECT TO auditor_rol
USING (true);

-- Permisos adicionales para el admin
GRANT SELECT ON profesores TO admin_sistema;
GRANT SELECT ON log_calificaciones TO admin_sistema;