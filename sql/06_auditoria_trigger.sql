CREATE OR REPLACE FUNCTION fn_auditar_calificacion()
RETURNS TRIGGER AS $$
BEGIN
    IF (TG_OP = 'UPDATE') THEN
        INSERT INTO log_calificaciones (usuario_bd, accion, id_estudiante, nota_vieja, nota_nueva)
        VALUES (session_user, 'UPDATE', OLD.estudiante_id, OLD.nota, NEW.nota);
        RETURN NEW;
    ELSIF (TG_OP = 'INSERT') THEN
        INSERT INTO log_calificaciones (usuario_bd, accion, id_estudiante, nota_vieja, nota_nueva)
        VALUES (session_user, 'INSERT', NEW.estudiante_id, NULL, NEW.nota);
        RETURN NEW;
    ELSIF (TG_OP = 'DELETE') THEN
        INSERT INTO log_calificaciones (usuario_bd, accion, id_estudiante, nota_vieja, nota_nueva)
        VALUES (session_user, 'DELETE', OLD.estudiante_id, OLD.nota, NULL);
        RETURN OLD;
    END IF;
    RETURN NULL;
END;
$$ LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public;

GRANT SELECT ON log_calificaciones TO admin_sistema; 
GRANT SELECT ON log_calificaciones TO auditor_rol;

DROP TRIGGER IF EXISTS trg_auditar_calificacion ON calificaciones;
CREATE TRIGGER trg_auditar_calificacion
AFTER INSERT OR UPDATE OR DELETE ON calificaciones
FOR EACH ROW EXECUTE FUNCTION fn_auditar_calificacion();-- ============================================================
-- 06_auditoria_trigger.sql (VERSIÓN CORREGIDA)
-- ============================================================

-- 1. Función del trigger con la estructura NUEVA (JSON)
CREATE OR REPLACE FUNCTION fn_auditar_calificacion()
RETURNS TRIGGER AS $$
BEGIN
    IF (TG_OP = 'UPDATE') THEN
        INSERT INTO log_calificaciones (tabla, accion, usuario_bd, aplicacion, registro_id, antes, despues)
        VALUES (TG_TABLE_NAME, 'UPDATE', session_user,
                COALESCE(NULLIF(current_setting('application_name', true), ''), 'Interfaz EduSegura'),
                OLD.id_calificacion, to_jsonb(OLD), to_jsonb(NEW));
        RETURN NEW;
    ELSIF (TG_OP = 'INSERT') THEN
        INSERT INTO log_calificaciones (tabla, accion, usuario_bd, aplicacion, registro_id, antes, despues)
        VALUES (TG_TABLE_NAME, 'INSERT', session_user,
                COALESCE(NULLIF(current_setting('application_name', true), ''), 'Interfaz EduSegura'),
                NEW.id_calificacion, NULL, to_jsonb(NEW));
        RETURN NEW;
    ELSIF (TG_OP = 'DELETE') THEN
        INSERT INTO log_calificaciones (tabla, accion, usuario_bd, aplicacion, registro_id, antes, despues)
        VALUES (TG_TABLE_NAME, 'DELETE', session_user,
                COALESCE(NULLIF(current_setting('application_name', true), ''), 'Interfaz EduSegura'),
                OLD.id_calificacion, to_jsonb(OLD), NULL);
        RETURN OLD;
    END IF;
    RETURN NULL;
END;
$$ LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public;

-- 2. Dueño correcto y permisos de escritura (arregla "permiso denegado")
ALTER FUNCTION fn_auditar_calificacion() OWNER TO postgres;

-- Permisos para que el dueño de la función (postgres) pueda insertar en el log
GRANT INSERT, SELECT ON log_calificaciones TO postgres;
GRANT USAGE, SELECT ON SEQUENCE log_calificaciones_id_log_seq TO postgres;

-- Permisos de solo lectura para los roles
GRANT SELECT ON log_calificaciones TO admin_sistema;
GRANT SELECT ON log_calificaciones TO auditor_rol;

-- 3. Recrear el trigger
DROP TRIGGER IF EXISTS trg_auditar_calificacion ON calificaciones;
CREATE TRIGGER trg_auditar_calificacion
AFTER INSERT OR UPDATE OR DELETE ON calificaciones
FOR EACH ROW EXECUTE FUNCTION fn_auditar_calificacion();