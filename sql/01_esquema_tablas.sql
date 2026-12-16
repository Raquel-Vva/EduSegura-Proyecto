-- Eliminar si existen (orden inverso por las FK)
DROP TABLE IF EXISTS log_calificaciones CASCADE;
DROP TABLE IF EXISTS asistencias CASCADE;
DROP TABLE IF EXISTS calificaciones CASCADE;
DROP TABLE IF EXISTS inscripciones CASCADE;
DROP TABLE IF EXISTS cursos CASCADE;
DROP TABLE IF EXISTS profesores CASCADE;
DROP TABLE IF EXISTS departamentos CASCADE;
DROP TABLE IF EXISTS estudiantes CASCADE;

-- 1. Departamentos (áreas académicas)
---Aqui se cambio
CREATE TABLE departamentos (
    id_depto SERIAL PRIMARY KEY,
    nombre_depto VARCHAR(50) NOT NULL UNIQUE
);

-- 2. Profesores
CREATE TABLE profesores (
    id_profesor SERIAL PRIMARY KEY,
    nombre VARCHAR(100) NOT NULL,
	username VARCHAR(50) UNIQUE,
    id_depto INTEGER REFERENCES departamentos(id_depto)
);

-- 3. Cursos / Materias (SIN precio - colegio público)
CREATE TABLE cursos (
    id_curso SERIAL PRIMARY KEY,
    nombre VARCHAR(100) NOT NULL UNIQUE,
    id_profesor INTEGER REFERENCES profesores(id_profesor)
);

-- 4. Estudiantes (SIN carrera, CON grado)
CREATE TABLE estudiantes (
    id SERIAL PRIMARY KEY,
    nombre VARCHAR(100) NOT NULL,
    username VARCHAR(50) UNIQUE,
	ci VARCHAR(8) UNIQUE NOT NULL,
    email VARCHAR(80) UNIQUE NOT NULL,
    telefono VARCHAR(20),
    grado VARCHAR(20) NOT NULL CHECK (grado IN (
        '1ro Secundaria','2do Secundaria','3ro Secundaria',
        '4to Secundaria','5to Secundaria','6to Secundaria'
    ))
);

-- 5. Inscripciones
CREATE TABLE inscripciones (
    estudiante_id INTEGER REFERENCES estudiantes(id) ON DELETE CASCADE,
    curso_id INTEGER REFERENCES cursos(id_curso) ON DELETE CASCADE,
    PRIMARY KEY (estudiante_id, curso_id)
);

-- 6. Calificaciones (sensible)
CREATE TABLE calificaciones (
    id_calificacion SERIAL PRIMARY KEY,
    estudiante_id INTEGER NOT NULL REFERENCES estudiantes(id) ON DELETE CASCADE,
    curso_id INTEGER NOT NULL REFERENCES cursos(id_curso) ON DELETE CASCADE,
    nota NUMERIC(4,2) CHECK (nota >= 0 AND nota <= 100),
    fecha_registro TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (estudiante_id, curso_id)
);

-- 7. Asistencias (sensible)
CREATE TABLE asistencias (
    id_asistencia SERIAL PRIMARY KEY,
    estudiante_id INTEGER NOT NULL REFERENCES estudiantes(id) ON DELETE CASCADE,
    curso_id INTEGER NOT NULL REFERENCES cursos(id_curso) ON DELETE CASCADE,
    fecha DATE NOT NULL,
    estado VARCHAR(10) CHECK (estado IN ('presente','ausente','tardanza'))
);

-- 8. Log de auditoría (versión nueva con JSON)
CREATE TABLE log_calificaciones (
    id_log SERIAL PRIMARY KEY,
    fecha TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    tabla VARCHAR(50) DEFAULT 'calificaciones',
    accion VARCHAR(20),
    usuario_bd VARCHAR(50),
    aplicacion VARCHAR(100) DEFAULT 'Interfaz EduSegura',
    registro_id INTEGER,
    antes JSONB,
    despues JSONB
);
GRANT SELECT ON log_calificaciones TO admin_sistema;
GRANT SELECT ON log_calificaciones TO auditor_rol;
GRANT INSERT, SELECT ON log_calificaciones TO postgres;
GRANT USAGE, SELECT ON SEQUENCE log_calificaciones_id_log_seq TO postgres;