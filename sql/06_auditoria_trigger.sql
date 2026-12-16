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
FOR EACH ROW EXECUTE FUNCTION fn_auditar_calificacion();