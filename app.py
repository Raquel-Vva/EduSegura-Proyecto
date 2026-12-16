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
        client_encoding='UTF8'
    )


def obtener_identidad(cur):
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

            if usuario == 'admin_sistema':
                session['rol'] = 'admin'
            elif usuario == 'auditor_rol':
                session['rol'] = 'auditor'
            else:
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
            cur.close()
            conn.close()

            return redirect(url_for({
                'admin': 'dashboard_admin',
                'profesor': 'dashboard_profesor',
                'estudiante': 'dashboard_estudiante',
                'auditor': 'dashboard_auditor'
            }.get(session['rol'], 'login')))

        except Exception as e:
            print(f"ERROR DE CONEXIÓN: {e}")
            flash('Usuario o contraseña incorrectos.')
            return redirect(url_for('login'))

    return render_template('login.html')


@app.route('/admin')
def dashboard_admin():
    if session.get('rol') != 'admin':
        return redirect(url_for('login'))

    conn = conectar(session['usuario'], session['clave'])
    cur = conn.cursor()

    identidad = obtener_identidad(cur)

    # --- Estadísticas ---
    cur.execute("SELECT COUNT(*) FROM estudiantes;")
    total_est = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM cursos;")
    total_cursos = cur.fetchone()[0]
    cur.execute("SELECT ROUND(AVG(nota), 2) FROM calificaciones;")
    promedio_general = cur.fetchone()[0] or 0.00

    # --- Estudiantes (vista enmascarada) ---
    cur.execute("SELECT * FROM vista_estudiantes_masked ORDER BY id;")
    estudiantes = cur.fetchall()

    # --- Profesores + materias que imparten ---
    cur.execute("""
        SELECT p.id_profesor, p.nombre, p.username,
               COALESCE(string_agg(DISTINCT c.nombre, ', ' ORDER BY c.nombre), 'Sin asignar') AS materias
        FROM profesores p
        LEFT JOIN cursos c ON c.id_profesor = p.id_profesor
        GROUP BY p.id_profesor, p.nombre, p.username
        ORDER BY p.id_profesor;
    """)
    profesores = cur.fetchall()
    profesores_cols = [d[0] for d in cur.description]

    # --- Cursos con profesor ---
    cur.execute("""
        SELECT c.id_curso, c.nombre,
               COALESCE(p.nombre, 'Sin asignar') AS profesor
        FROM cursos c
        LEFT JOIN profesores p ON p.id_profesor = c.id_profesor
        ORDER BY c.id_curso;
    """)
    cursos = cur.fetchall()

    # --- Promedios por materia ---
    cur.execute("""
        SELECT c.nombre AS materia,
               COUNT(cal.id_calificacion) AS total,
               ROUND(AVG(cal.nota), 2) AS promedio,
               COUNT(*) FILTER (WHERE cal.nota >= 51) AS aprobados,
               COUNT(*) FILTER (WHERE cal.nota < 51)  AS reprobados
        FROM cursos c
        LEFT JOIN calificaciones cal ON cal.curso_id = c.id_curso
        GROUP BY c.nombre
        ORDER BY c.nombre;
    """)
    promedios_materias = cur.fetchall()

    # --- Notas pivotadas por estudiante (con grado y materia) ---
    cur.execute("""
        SELECT e.id, e.nombre, e.grado, c.nombre AS materia, cal.nota
        FROM estudiantes e
        LEFT JOIN calificaciones cal ON cal.estudiante_id = e.id
        LEFT JOIN cursos c ON c.id_curso = cal.curso_id
        ORDER BY e.grado, e.nombre, c.nombre;
    """)
    filas = cur.fetchall()

    # ============================================================
    # ESTRUCTURA: grado -> { estudiantes, materias, notas }
    # ============================================================
    grados = {}

    # 1) De calificaciones
    for est_id, nombre, grado, materia, nota in filas:
        g = grados.setdefault(grado, {
            'estudiantes': {},
            'materias': set(),
            'notas': {},
        })
        g['estudiantes'][est_id] = nombre
        if materia:
            g['materias'].add(materia)
            g['notas'].setdefault(est_id, {})[materia] = nota

    # 2) De inscripciones (para materias aunque no haya notas)
    cur.execute("""
        SELECT DISTINCT e.grado, c.nombre
        FROM estudiantes e
        JOIN inscripciones i ON i.estudiante_id = e.id
        JOIN cursos c ON c.id_curso = i.curso_id
        ORDER BY e.grado, c.nombre;
    """)
    for grado, materia in cur.fetchall():
        if grado not in grados:
            grados[grado] = {'estudiantes': {}, 'materias': set(), 'notas': {}}
        grados[grado]['materias'].add(materia)

    # 3) Convertir set -> list ordenada (UNA sola vez, al final)
    for g in grados.values():
        g['materias'] = sorted(g['materias'])

    # --- Datos completos de estudiantes por grado (SIN DUPLICADOS) ---
    cur.execute("""
        SELECT DISTINCT ON (e.id)
               e.grado,
               e.id, e.nombre, e.ci, e.email, e.telefono, e.username
        FROM estudiantes e
        JOIN inscripciones i ON i.estudiante_id = e.id
        ORDER BY e.id, e.grado, e.nombre;
    """)
    inscritos = cur.fetchall()

    alumnos_por_grado = {}
    for fila in inscritos:
        grado = fila[0]
        datos_est = fila[1:]
        alumnos_por_grado.setdefault(grado, []).append(datos_est)

          # --- ASISTENCIAS resumidas por grado y estudiante ---
    cur.execute("""
        SELECT e.grado,
               e.id, e.nombre,
               COUNT(*) FILTER (WHERE a.estado = 'presente') AS presentes,
               COUNT(*) FILTER (WHERE a.estado = 'tardanza') AS tardanzas,
               COUNT(*) FILTER (WHERE a.estado = 'ausente')  AS ausentes,
               COUNT(*) AS total
        FROM asistencias a
        JOIN estudiantes e ON e.id = a.estudiante_id
        GROUP BY e.grado, e.id, e.nombre
        ORDER BY e.grado, e.nombre;
    """)
    filas_asist = cur.fetchall()

    asistencias_por_grado = {}
    for grado, est_id, nombre, presentes, tardanzas, ausentes, total in filas_asist:
        asistencias_por_grado.setdefault(grado, []).append(
            (est_id, nombre, presentes, tardanzas, ausentes, total)
        )

    cur.close()
    conn.close()

    return render_template(
        'admin.html',
        estudiantes=estudiantes,
        profesores=profesores,
        profesores_cols=profesores_cols,
        identidad=identidad,
        stats=(total_est, total_cursos, promedio_general),
        cursos=cursos,
        grados=grados,
        alumnos_por_grado=alumnos_por_grado,
        promedios_materias=promedios_materias,
        asistencias_por_grado=asistencias_por_grado,
    )


@app.route('/profesor', methods=['GET', 'POST'])
def dashboard_profesor():
    if session.get('rol') != 'profesor':
        return redirect(url_for('login'))

    conn = conectar(session['usuario'], session['clave'])
    cur = conn.cursor()

    cur.execute("SET SESSION app.profesor_id = %s;", (str(session['profesor_id']),))
    identidad = obtener_identidad(cur)

    if request.method == 'POST':
        id_calif = request.form['id_calificacion']
        nueva_nota = request.form['nueva_nota']
        try:
            cur.execute(
                "UPDATE calificaciones SET nota = %s WHERE id_calificacion = %s;",
                (nueva_nota, id_calif)
            )
            conn.commit()
            flash(f'Nota actualizada a {nueva_nota}. El Trigger de auditoría se disparó.')
        except Exception as e:
            conn.rollback()
            flash(f'Error en BD: {e}')
        return redirect(url_for('dashboard_profesor'))

    cur.execute("SELECT COUNT(*) FROM calificaciones;")
    total_calif = cur.fetchone()[0]

    cur.execute("""
        SELECT c.id_calificacion, e.nombre, cur.nombre AS materia, c.nota
        FROM calificaciones c
        JOIN estudiantes e ON c.estudiante_id = e.id
        JOIN cursos cur ON c.curso_id = cur.id_curso
        ORDER BY cur.nombre, e.nombre
        LIMIT 30;
    """)
    calificaciones = cur.fetchall()

    cur.close()
    conn.close()

    return render_template(
        'profesor.html',
        calificaciones=calificaciones,
        identidad=identidad,
        stats=(total_calif,)
    )


@app.route('/estudiante')
def dashboard_estudiante():
    if session.get('rol') != 'estudiante':
        return redirect(url_for('login'))

    conn = conectar(session['usuario'], session['clave'])
    cur = conn.cursor()

    cur.execute("SET SESSION app.estudiante_id = %s;", (str(session['estudiante_id']),))
    identidad = obtener_identidad(cur)

    cur.execute("""
        SELECT cal.id_calificacion, cur.nombre AS materia, cal.nota
        FROM calificaciones cal
        JOIN cursos cur ON cal.curso_id = cur.id_curso
        ORDER BY cur.nombre;
    """)
    calificaciones = cur.fetchall()

    cur.execute("SELECT ROUND(AVG(nota), 2) FROM calificaciones;")
    nota_final = cur.fetchone()[0] or 0.00

    cur.execute(
        "SELECT * FROM vista_estudiantes_masked WHERE id = %s;",
        (session['estudiante_id'],)
    )
    perfil = cur.fetchone()

    cur.close()
    conn.close()

    return render_template(
        'estudiante.html',
        calificaciones=calificaciones,
        perfil=perfil,
        identidad=identidad,
        nota_final=nota_final
    )


@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))


@app.route('/auditor')
def dashboard_auditor():
    if session.get('rol') != 'auditor':
        return redirect(url_for('login'))

    conn = conectar(session['usuario'], session['clave'])
    cur = conn.cursor()

    identidad = obtener_identidad(cur)

    cur.execute("SELECT COUNT(*) FROM calificaciones;")
    total_calif = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM log_calificaciones;")
    total_cambios = cur.fetchone()[0]

    cur.execute("""
        SELECT id_log, usuario_bd, accion, id_estudiante, nota_vieja, nota_nueva, fecha
        FROM log_calificaciones
        ORDER BY fecha DESC;
    """)
    auditoria = cur.fetchall()

    cur.close()
    conn.close()

    return render_template(
        'auditor.html',
        auditoria=auditoria,
        identidad=identidad,
        stats=(total_calif, total_cambios)
    )


@app.route('/sede')
def dashboard_sede():
    if session.get('rol') != 'admin':
        return redirect(url_for('login'))

    conn = conectar(session['usuario'], session['clave'])
    cur = conn.cursor()

    cur.execute("SELECT * FROM inventario_remoto;")
    inventario = cur.fetchall()

    cur.close()
    conn.close()

    return render_template('sede.html', inventario=inventario)


if __name__ == '__main__':
    app.run(host='127.0.0.1', port=5050, debug=True)