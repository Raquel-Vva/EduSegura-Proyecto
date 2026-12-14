-- 1. Limpiar datos previos (mantiene estructura y permisos)
TRUNCATE log_calificaciones, asistencias, calificaciones,
         inscripciones, cursos, profesores, departamentos, estudiantes
         RESTART IDENTITY CASCADE;

-- Función auxiliar para elegir de un arreglo (1-indexado)
CREATE OR REPLACE FUNCTION pick(arr TEXT[], idx INT) RETURNS TEXT AS $$
    SELECT arr[((idx - 1) % array_length(arr, 1)) + 1];
$$ LANGUAGE SQL IMMUTABLE;

-- 1. Departamentos (6 áreas académicas del colegio)
INSERT INTO departamentos (nombre_depto) VALUES
('Ciencias Exactas'),
('Ciencias Naturales'),
('Lengua y Literatura'),
('Ciencias Sociales'),
('Idiomas'),
('Educación Física y Artes');

-- 2. Profesores (10)
INSERT INTO profesores (nombre, id_depto) VALUES
('Roberto Mamani Quispe',      1),
('Patricia Flores Condori',    1),
('Fernando Choque Apaza',      2),
('Silvia Ticona Huanca',       2),
('Andrés Cusi Chura',          3),
('Claudia Nina Paredes',       3),
('Jorge Callisaya Yujra',      4),
('Marcela Coaquira Colque',    5),
('Hugo Cáceres Soria',         5),
('Cecilia Loayza Zapata',      6);

-- 3. Cursos / Materias (15 reales, SIN precio)
INSERT INTO cursos (nombre, id_profesor) VALUES
('Matemáticas',        1),
('Álgebra',            1),
('Física',             2),
('Química',            2),
('Biología',           3),
('Ciencias Naturales', 4),
('Lenguaje',           5),
('Literatura',         5),
('Historia',           7),
('Geografía',          7),
('Inglés',             8),
('Francés',            9),
('Educación Física',  10),
('Artes Plásticas',    6),
('Música',             6);

-- 4. Estudiantes (120 con nombres realistas bolivianos)
INSERT INTO estudiantes (nombre, ci, email, telefono, grado)
SELECT
    -- Nombre completo: nombre + apellido1 + apellido2
    CASE WHEN i % 2 = 0
         THEN pick(ARRAY['María','Ana','Laura','Carla','Sofía','Daniela','Valeria','Andrea','Paola','Gabriela','Rosa','Lucía','Carolina','Fernanda','Camila','Jimena','Natalia','Verónica','Patricia','Silvia','Marcela','Claudia','Elena','Isabel','Teresa','Mónica','Beatriz','Alicia','Lorena','Cecilia'], i)
         ELSE pick(ARRAY['Juan','Carlos','Luis','Pedro','José','Miguel','Diego','Jorge','Roberto','Fernando','Alejandro','Mario','Javier','Sergio','Rodrigo','Cristian','Andrés','Daniel','Eduardo','Gabriel','Marco','Raúl','Hugo','Iván','Pablo','Óscar','Rubén','Alberto','Ricardo','Víctor'], i)
    END || ' ' ||
    pick(ARRAY['Mamani','Quispe','Condori','Flores','Choque','Vargas','Rojas','Ticona','Apaza','Huanca','Chura','Nina','Paredes','Cusi','Hilaquita','Coaquira','Colque','Cáceres','Soria','Loayza','Zapata','Tapia','Aguilar','Mendoza','Gutiérrez','López','Rodríguez','Pérez','García','Fernández','Vásquez','Ríos','Sánchez','Callisaya','Yujra'], i * 3) || ' ' ||
    pick(ARRAY['Mamani','Quispe','Condori','Flores','Choque','Vargas','Rojas','Ticona','Apaza','Huanca','Chura','Nina','Paredes','Cusi','Hilaquita','Coaquira','Colque','Cáceres','Soria','Loayza','Zapata','Tapia','Aguilar','Mendoza','Gutiérrez','López','Rodríguez','Pérez','García','Fernández','Vásquez','Ríos','Sánchez','Callisaya','Yujra'], i * 7),
    -- CI de 8 dígitos variable
    LPAD(((3000000 + i * 15371) % 9000000)::TEXT, 8, '0'),
    -- Email: nombre.apellido + i + @gmail.com
    LOWER(
        CASE WHEN i % 2 = 0
             THEN pick(ARRAY['maria','ana','laura','carla','sofia','daniela','valeria','andrea','paola','gabriela','rosa','lucia','carolina','fernanda','camila','jimena','natalia','veronica','patricia','silvia','marcela','claudia','elena','isabel','teresa','monica','beatriz','alicia','lorena','cecilia'], i)
             ELSE pick(ARRAY['juan','carlos','luis','pedro','jose','miguel','diego','jorge','roberto','fernando','alejandro','mario','javier','sergio','rodrigo','cristian','andres','daniel','eduardo','gabriel','marco','raul','hugo','ivan','pablo','oscar','ruben','alberto','ricardo','victor'], i)
        END || '.' ||
        LOWER(pick(ARRAY['mamani','quispe','condori','flores','choque','vargas','rojas','ticona','apaza','huanca','chura','nina','paredes','cusi','hilaquita','coaquira','colque','caceres','soria','loayza','zapata','tapia','aguilar','mendoza','gutierrez','lopez','rodriguez','perez','garcia','fernandez','vasquez','rios','sanchez','callisaya','yujra'], i * 3))
        || i || '@gmail.com'
    ),
    -- Teléfono móvil boliviano (8 dígitos, empieza en 6 o 7)
    (CASE WHEN i % 2 = 0 THEN '6' ELSE '7' END) || LPAD(((i * 5431) % 10000000)::TEXT, 7, '0'),
    -- Grado (6 niveles de secundaria, 20 alumnos por nivel)
    CASE ((i - 1) / 20)
        WHEN 0 THEN '1ro Secundaria'
        WHEN 1 THEN '2do Secundaria'
        WHEN 2 THEN '3ro Secundaria'
        WHEN 3 THEN '4to Secundaria'
        WHEN 4 THEN '5to Secundaria'
        ELSE        '6to Secundaria'
    END
FROM generate_series(1, 120) AS i;

-- 5. Inscripciones: cada estudiante en 8 materias distintas (~960 filas)
INSERT INTO inscripciones (estudiante_id, curso_id)
SELECT e, ((e * 7 + n * 2) % 15) + 1
FROM generate_series(1, 120) e,
     generate_series(1, 8) n
ON CONFLICT DO NOTHING;

-- 6. Calificaciones: una por cada inscripción (notas 45-100)
INSERT INTO calificaciones (estudiante_id, curso_id, nota)
SELECT estudiante_id, curso_id,
       ROUND((45 + random() * 55)::NUMERIC, 2)
FROM inscripciones
ON CONFLICT DO NOTHING;

-- 7. Asistencias: 5 fechas por inscripción
INSERT INTO asistencias (estudiante_id, curso_id, fecha, estado)
SELECT
    i.estudiante_id,
    i.curso_id,
    CURRENT_DATE - d.n,
    CASE
        WHEN (i.estudiante_id + i.curso_id + d.n) % 5 = 0 THEN 'ausente'
        WHEN (i.estudiante_id + i.curso_id + d.n) % 7 = 0 THEN 'tardanza'
        ELSE 'presente'
    END
FROM inscripciones i
CROSS JOIN generate_series(1, 5) AS d(n);

SELECT COUNT(*) AS total_estudiantes FROM estudiantes;           -- 120
SELECT COUNT(*) AS total_cursos FROM cursos;                     -- 15
SELECT COUNT(*) AS total_inscripciones FROM inscripciones;       -- ~960
SELECT COUNT(*) AS total_calificaciones FROM calificaciones;     -- ~960
SELECT COUNT(*) AS total_asistencias FROM asistencias;           -- ~4800

-- Muestra 10 estudiantes realistas
SELECT id, nombre, ci, email, telefono, grado FROM estudiantes ORDER BY id LIMIT 10;

-- 8. GENERACIÓN DE USERNAMES Y CREACIÓN DINÁMICA DE ROLES

-- Generar username para profesores (ej. profrm001)
UPDATE profesores 
SET username = 'prof' || LOWER(LEFT(split_part(nombre, ' ', 1), 1) || LEFT(split_part(nombre, ' ', 2), 1) || LPAD(id_profesor::text, 3, '0'))
WHERE username IS NULL;

-- Generar username para estudiantes (ej. estjm710 usando los últimos 3 del CI)
UPDATE estudiantes 
SET username = 'est' || LOWER(LEFT(split_part(nombre, ' ', 1), 1) || LEFT(split_part(nombre, ' ', 2), 1) || RIGHT(ci, 3))
WHERE username IS NULL;

-- Crear los usuarios reales en PostgreSQL automáticamente
DO $$
DECLARE r RECORD;
BEGIN
    -- Crear roles para profesores (heredan de profesor_rol)
    FOR r IN SELECT username FROM profesores WHERE username IS NOT NULL LOOP
        EXECUTE format('DROP ROLE IF EXISTS %I;', r.username);
        EXECUTE format('CREATE ROLE %I LOGIN PASSWORD %L IN ROLE profesor_rol;', r.username, 'Prof2026$');
    END LOOP;
    
    -- Crear roles para estudiantes (heredan de estudiante_rol)
    FOR r IN SELECT username FROM estudiantes WHERE username IS NOT NULL LOOP
        EXECUTE format('DROP ROLE IF EXISTS %I;', r.username);
        EXECUTE format('CREATE ROLE %I LOGIN PASSWORD %L IN ROLE estudiante_rol;', r.username, 'Est2026$');
    END LOOP;
END $$;
