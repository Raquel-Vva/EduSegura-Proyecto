from flask import Flask, render_template, request, session, redirect, url_for, flash
import psycopg2
from psycopg2 import OperationalError

app = Flask(__name__)
app.secret_key = 'edusegura-clave-secreta-2026'

DB_HOST = '127.0.0.1'
DB_NAME = 'edusegura'

def conectar(usuario, clave):
    return psycopg2.connect(
        host=DB_HOST, dbname=DB_NAME, user=usuario, password=clave,
        application_name='Interfaz EduSegura', connect_timeout=5,
        options="-c client_encoding=UTF8"
    )

def obtener_identidad(cur):
    """Obtiene los datos de la conexión para mostrarlos en pantalla (como el Lic.)"""
    cur.execute("SELECT current_user, session_user, current_setting('application_name', true);")
    return cur.fetchone()

@app.route('/')
def index():
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        usuario = request.form['usuario']
        clave = request.form['clave']
        
        try:
            conn = conectar(usuario, clave)
            cur = conn.cursor()

            # Validar roles fijos
            if usuario == 'admin_sistema':
                session['rol'] = 'admin'
            elif usuario == 'auditor_rol':
                session['rol'] = 'auditor'
            else:
                # Verificar dinámicamente si es profesor o estudiante
                cur.execute("SELECT pg_has_role(current_user, 'profesor_rol', 'MEMBER');")
                es_profesor = cur.fetchone()[0]
                
                cur.execute("SELECT pg_has_role(current_user, 'estudiante_rol', 'MEMBER');")
                es_estudiante = cur.fetchone()[0]

                if es_profesor:
                    cur.execute("SELECT id_profesor FROM profesores WHERE username = %s;", (usuario,))
                    res = cur.fetchone()
                    session['profesor_id'] = res[0] if res else 1
                    session['rol'] = 'profesor'
                elif es_estudiante:
                    cur.execute("SELECT id FROM estudiantes WHERE username = %s;", (usuario,))
                    res = cur.fetchone()
                    session['estudiante_id'] = res[0] if res else 1
                    session['rol'] = 'estudiante'
                else:
                    flash('Rol no reconocido en el sistema.')
                    return redirect(url_for('login'))

            session['usuario'] = usuario
            session['clave'] = clave
            cur.close(); conn.close()

            return redirect(url_for({
                'admin': 'dashboard_admin',
                'profesor': 'dashboard_profesor',
                'estudiante': 'dashboard_estudiante',
                'auditor': 'dashboard_auditor'
            }.get(session['rol'], 'login')))
            
        except Exception as e:
            print(f"ERROR DE CONEXIÓN: {e}") # Mira la terminal para ver el error real
            flash('Usuario o contraseña incorrectos.')
            return redirect(url_for('login'))
    return render_template('login.html')

@app.route('/admin')
def dashboard_admin():
    if session.get('rol') != 'admin': return redirect(url_for('login'))
    conn = conectar(session['usuario'], session['clave'])
    cur = conn.cursor()
    
    identidad = obtener_identidad(cur)
    
    # Estadísticas generales
    cur.execute("SELECT COUNT(*) FROM estudiantes;")
    total_est = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM cursos;")
    total_cursos = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM calificaciones;")
    total_calif = cur.fetchone()[0]
    
    # Obtener estudiantes (enmascarados por la vista)
    cur.execute("SELECT * FROM vista_estudiantes_masked ORDER BY id;")
    estudiantes = cur.fetchall()
    
    # Obtener la lista de profesores
    cur.execute("SELECT id_profesor, nombre, username FROM profesores ORDER BY id_profesor;")
    profesores = cur.fetchall()
        # Cursos con su profesor asignado
    cur.execute("""
        SELECT c.id_curso, c.nombre,
               COALESCE(p.nombre, 'Sin asignar') AS profesor
        FROM cursos c
        LEFT JOIN profesores p ON p.id_profesor = c.id_profesor
        ORDER BY c.id_curso;
    """)
    cursos = cur.fetchall()

    # Estudiantes inscritos por curso (con su nota si existe)
    cur.execute("""
        SELECT i.curso_id, e.id, e.nombre, e.grado,
               COALESCE(cal.nota::TEXT, '—') AS nota
        FROM inscripciones i
        JOIN estudiantes e ON e.id = i.estudiante_id
        LEFT JOIN calificaciones cal
               ON cal.estudiante_id = i.estudiante_id
              AND cal.curso_id     = i.curso_id
        ORDER BY i.curso_id, e.nombre;
    """)
    inscritos = cur.fetchall()
    
    cur.close(); conn.close()

    alumnos_por_curso = {}
    for curso_id, est_id, nombre, grado, nota in inscritos:
        alumnos_por_curso.setdefault(curso_id, []).append(
            (est_id, nombre, grado, nota)
        )
    
    # Le pasamos 'profesores' al HTML. Quitamos 'auditoria'.
    return render_template('admin.html',
    estudiantes=estudiantes,
    profesores=profesores,
    identidad=identidad,
    stats=(total_est, total_cursos, total_calif),
    cursos=cursos,
    alumnos_por_curso=alumnos_por_curso)

@app.route('/profesor', methods=['GET', 'POST'])
def dashboard_profesor():
    if session.get('rol') != 'profesor': return redirect(url_for('login'))
    conn = conectar(session['usuario'], session['clave'])
    cur = conn.cursor()
    
    cur.execute("SET SESSION app.profesor_id = %s;", (str(session['profesor_id']),))
    identidad = obtener_identidad(cur)
    
    if request.method == 'POST':
        id_calif = request.form['id_calificacion']
        nueva_nota = request.form['nueva_nota']
        try:
            cur.execute("UPDATE calificaciones SET nota = %s WHERE id_calificacion = %s;", (nueva_nota, id_calif))
            conn.commit()
            flash(f'Nota actualizada a {nueva_nota}. El Trigger de auditoría se disparó.')
        except Exception as e:
            conn.rollback()
            flash(f'Error en BD: {e}')
        return redirect(url_for('dashboard_profesor'))

    # Estadísticas
    cur.execute("SELECT COUNT(*) FROM calificaciones;")
    total_calif = cur.fetchone()[0]
    
    # CONSULTA ACTUALIZADA: Unir con cursos para ver el nombre de la materia
    cur.execute("""
        SELECT c.id_calificacion, e.nombre, cur.nombre AS materia, c.nota 
        FROM calificaciones c 
        JOIN estudiantes e ON c.estudiante_id = e.id 
        JOIN cursos cur ON c.curso_id = cur.id_curso
        ORDER BY cur.nombre, e.nombre 
        LIMIT 30;
    """)
    calificaciones = cur.fetchall()
    cur.close(); conn.close()
    return render_template('profesor.html', calificaciones=calificaciones, identidad=identidad, stats=(total_calif,))

@app.route('/estudiante')
def dashboard_estudiante():
    if session.get('rol') != 'estudiante': return redirect(url_for('login'))
    conn = conectar(session['usuario'], session['clave'])
    cur = conn.cursor()
    
    cur.execute("SET SESSION app.estudiante_id = %s;", (str(session['estudiante_id']),))
    identidad = obtener_identidad(cur)
    
    # CONSULTA ACTUALIZADA: Unir con cursos para ver el nombre de la materia
    cur.execute("""
        SELECT cal.id_calificacion, cur.nombre AS materia, cal.nota 
        FROM calificaciones cal
        JOIN cursos cur ON cal.curso_id = cur.id_curso
        ORDER BY cur.nombre;
    """)
    calificaciones = cur.fetchall()
    
    # CÁLCULO DE NOTA FINAL (RLS hace que solo promedie SUS notas)
    cur.execute("SELECT ROUND(AVG(nota), 2) FROM calificaciones;")
    nota_final = cur.fetchone()[0] or 0.00
    
    cur.execute("SELECT * FROM vista_estudiantes_masked WHERE id = %s;", (session['estudiante_id'],))
    perfil = cur.fetchone()
    
    cur.close(); conn.close()
    return render_template('estudiante.html', calificaciones=calificaciones, perfil=perfil, identidad=identidad, nota_final=nota_final)

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

@app.route('/auditor')
def dashboard_auditor():
    if session.get('rol') != 'auditor': return redirect(url_for('login'))
    conn = conectar(session['usuario'], session['clave'])
    cur = conn.cursor()
    
    identidad = obtener_identidad(cur)
    
    # Estadísticas para el auditor
    cur.execute("SELECT COUNT(*) FROM calificaciones;")
    total_calif = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM log_calificaciones;")
    total_cambios = cur.fetchone()[0]
    
    # Obtener la bitácora (quién, qué hizo y cuándo)
    cur.execute("""
        SELECT id_log, usuario_bd, accion, id_estudiante, nota_vieja, nota_nueva, fecha 
        FROM log_calificaciones 
        ORDER BY fecha DESC;
    """)
    auditoria = cur.fetchall()
    
    cur.close(); conn.close()
    return render_template('auditor.html', auditoria=auditoria, identidad=identidad, stats=(total_calif, total_cambios))

@app.route('/sede')
def dashboard_sede():
    if session.get('rol') != 'admin': return redirect(url_for('login'))
    conn = conectar(session['usuario'], session['clave'])
    cur = conn.cursor()
    
    # Consultar la tabla remota (FDW)
    cur.execute("SELECT * FROM inventario_remoto;")
    inventario = cur.fetchall()
    
    cur.close(); conn.close()
    return render_template('sede.html', inventario=inventario)

if __name__ == '__main__':
    app.run(host='127.0.0.1', port=5050, debug=True)

