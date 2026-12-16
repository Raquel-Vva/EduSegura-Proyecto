from flask import Flask, render_template, request, session, redirect, url_for, flash
import psycopg2
from psycopg2 import OperationalError
from datetime import datetime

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


# ============================================================
# LOGIN
# ============================================================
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
                    cur.execute("SELECT id_profesor, nombre FROM profesores WHERE username = %s;", (usuario,))
                    res = cur.fetchone()
                    if not res:
                        flash('Tu usuario no está registrado como profesor.')
                        return redirect(url_for('login'))
                    session['profesor_id'] = res[0]
                    session['profesor_nombre'] = res[1]
                    session['rol'] = 'profesor'
                elif es_estudiante:
                    cur.execute("SELECT id, nombre FROM estudiantes WHERE username = %s;", (usuario,))
                    res = cur.fetchone()
                    if not res:
                        flash('Tu usuario no está registrado como estudiante.')
                        return redirect(url_for('login'))
                    session['estudiante_id'] = res[0]
                    session['estudiante_nombre'] = res[1]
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


# ============================================================
# ADMIN
# ============================================================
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


# ============================================================
# PROFESOR - CALIFICACIONES
# ============================================================
@app.route('/profesor', methods=['GET', 'POST'])
def dashboard_profesor():
    if session.get('rol') != 'profesor':
        return redirect(url_for('login'))

    conn = conectar(session['usuario'], session['clave'])
    cur = conn.cursor()

    identidad = obtener_identidad(cur)

    # Nombre real del profesor
    cur.execute(
        "SELECT nombre FROM profesores WHERE id_profesor = %s;",
        (session['profesor_id'],)
    )
    fila = cur.fetchone()
    profesor_nombre = fila[0] if fila else session['usuario']

    # ---------- POST: modificar nota ----------
    if request.method == 'POST':
        id_calif   = request.form.get('id_calificacion', '').strip()
        nueva_nota = request.form.get('nueva_nota', '').strip()

        if not id_calif or not nueva_nota:
            conn.rollback()
            flash('Selecciona una calificación y escribe la nueva nota.')
            return redirect(url_for('dashboard_profesor'))

        try:
            conn.commit()  # transacción limpia
            cur.execute("SET LOCAL app.profesor_id = %s;",
                        (str(session['profesor_id']),))
            cur.execute(
                "UPDATE calificaciones SET nota = %s WHERE id_calificacion = %s;",
                (nueva_nota, id_calif)
            )
            if cur.rowcount == 0:
                conn.rollback()
                flash('No se encontró la calificación o la RLS no te permite modificarla.')
            else:
                conn.commit()
                flash(f'Nota actualizada a {nueva_nota}. Trigger de auditoría disparado.')
        except Exception as e:
            conn.rollback()
            flash(f'Error en BD: {e}')

        return redirect(url_for('dashboard_profesor'))

    # ---------- GET: listar ----------
    conn.commit()
    cur.execute("SET LOCAL app.profesor_id = %s;",
                (str(session['profesor_id']),))

    cur.execute("SELECT COUNT(*) FROM calificaciones;")
    total_calif = cur.fetchone()[0]

    cur.execute("""
        SELECT cal.id_calificacion,
               e.nombre,
               e.ci,
               e.username,
               cur.nombre AS materia,
               cal.nota
        FROM calificaciones cal
        JOIN estudiantes e ON cal.estudiante_id = e.id
        JOIN cursos cur ON cal.curso_id = cur.id_curso
        ORDER BY cur.nombre, e.nombre
        LIMIT 30;
    """)
    calificaciones = cur.fetchall()

    conn.commit()
    cur.close()
    conn.close()

    return render_template(
        'profesor.html',
        calificaciones=calificaciones,
        identidad=identidad,
        profesor_nombre=profesor_nombre,
        stats=(total_calif,)
    )


# ============================================================
# PROFESOR - ASISTENCIAS
# ============================================================
@app.route('/profesor/asistencia')
def dashboard_asistencia():
    if session.get('rol') != 'profesor':
        return redirect(url_for('login'))

    fecha = request.args.get('fecha') or datetime.now().strftime('%Y-%m-%d')
    conn = None
    try:
        conn = conectar(session['usuario'], session['clave'])
        cur = conn.cursor()

        # Usar SESSION para que la variable persista durante toda la conexión
        cur.execute("SET SESSION app.profesor_id = %s;",
                    (str(session['profesor_id']),))

        identidad = obtener_identidad(cur)

        cur.execute(
            "SELECT nombre FROM profesores WHERE id_profesor = %s;",
            (session['profesor_id'],)
        )
        fila = cur.fetchone()
        profesor_nombre = fila[0] if fila else session['usuario']

        cur.execute("""
            SELECT id_curso, nombre
            FROM cursos
            WHERE id_profesor = %s
            ORDER BY nombre;
        """, (session['profesor_id'],))
        cursos = cur.fetchall()

        cur.execute("""
            SELECT i.curso_id,
                   c.nombre AS materia,
                   e.id,
                   e.nombre,
                   e.ci,
                   COALESCE(a.estado, '') AS estado
            FROM inscripciones i
            JOIN cursos c ON c.id_curso = i.curso_id
            JOIN estudiantes e ON e.id = i.estudiante_id
            LEFT JOIN asistencias a
                   ON a.estudiante_id = e.id
                  AND a.curso_id = i.curso_id
                  AND a.fecha = %s
            WHERE c.id_profesor = %s
            ORDER BY c.nombre, e.nombre;
        """, (fecha, session['profesor_id']))
        filas = cur.fetchall()

        asistencia_por_curso = {}
        for curso_id, materia, est_id, est_nombre, ci, estado in filas:
            d = asistencia_por_curso.setdefault(curso_id, {
                'materia': materia,
                'estudiantes': []
            })
            d['estudiantes'].append({
                'id': est_id,
                'nombre': est_nombre,
                'ci': ci,
                'estado': estado,
            })

        cur.execute("SELECT COUNT(*) FROM asistencias;")
        total_asist = cur.fetchone()[0]

        cur.close()
        conn.close()

        return render_template(
            'asistencia_profesor.html',
            fecha=fecha,
            cursos=cursos,
            asistencia_por_curso=asistencia_por_curso,
            identidad=identidad,
            profesor_nombre=profesor_nombre,
            stats=(total_asist,)
        )
    except Exception as e:
        if conn:
            conn.rollback()
            conn.close()
        flash(f'Error de permisos o consulta en asistencias: {e}')
        return redirect(url_for('dashboard_profesor'))

@app.route('/profesor/asistencia/guardar', methods=['POST'])
def guardar_asistencia():
    if session.get('rol') != 'profesor':
        return redirect(url_for('login'))

    fecha = request.form['fecha']
    curso_id = request.form['curso_id']

    # Recoger estados: estado_<estudiante_id>
    estados = {}
    for key, value in request.form.items():
        if key.startswith('estado_'):
            est_id = key.replace('estado_', '')
            if value in ('presente', 'ausente', 'tardanza'):
                estados[est_id] = value

    conn = conectar(session['usuario'], session['clave'])
    cur = conn.cursor()

    try:
        conn.commit()  # transacción limpia
        cur.execute("SET LOCAL app.profesor_id = %s;",
                    (str(session['profesor_id']),))

        for est_id, estado in estados.items():
            # Upsert: si ya existe (mismo estudiante, curso, fecha) actualiza; si no, inserta
            cur.execute("""
                INSERT INTO asistencias (estudiante_id, curso_id, fecha, estado)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (estudiante_id, curso_id, fecha)
                DO UPDATE SET estado = EXCLUDED.estado;
            """, (est_id, curso_id, fecha, estado))

        conn.commit()
        flash(f'Asistencia guardada para {len(estados)} estudiantes ({fecha}).')
    except Exception as e:
        conn.rollback()
        flash(f'Error al guardar asistencia: {e}')

    cur.close()
    conn.close()

    return redirect(url_for('dashboard_asistencia', fecha=fecha))


# ============================================================
# ESTUDIANTE
# ============================================================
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


# ============================================================
# LOGOUT
# ============================================================
@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))


# ============================================================
# AUDITOR
# ============================================================
# ============================================================
# AUDITOR
# ============================================================
@app.route('/auditor')
def dashboard_auditor():
    if session.get('rol') != 'auditor':
        return redirect(url_for('login'))

    conn = conectar(session['usuario'], session['clave'])
    cur = conn.cursor()

    identidad = obtener_identidad(cur)

    usuario_filtro = request.args.get('usuario', '').strip()

    cur.execute("SELECT COUNT(*) FROM calificaciones;")
    total_calif = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM log_calificaciones;")
    total_cambios = cur.fetchone()[0]

    # --- Bitácora con la estructura NUEVA (9 columnas, fecha SIN ::text) ---
    query = """
        SELECT id_log,
               fecha,
               tabla,
               accion,
               usuario_bd,
               aplicacion,
               registro_id,
               antes::text,
               despues::text
        FROM log_calificaciones
    """
    params = []
    if usuario_filtro:
        query += " WHERE usuario_bd ILIKE %s"
        params.append(f"%{usuario_filtro}%")
    query += " ORDER BY id_log DESC LIMIT 100;"

    cur.execute(query, params)
    auditoria = cur.fetchall()

    # --- Asistencias visibles para el auditor ---
    cur.execute("""
        SELECT a.id_asistencia, a.fecha, a.estado,
               e.nombre AS estudiante, c.nombre AS materia
        FROM asistencias a
        JOIN estudiantes e ON e.id = a.estudiante_id
        JOIN cursos c ON c.id_curso = a.curso_id
        ORDER BY a.fecha DESC, c.nombre, e.nombre
        LIMIT 50;
    """)
    asistencias_auditor = cur.fetchall()

    cur.close()
    conn.close()

    return render_template(
        'auditor.html',
        auditoria=auditoria,
        asistencias=asistencias_auditor,
        identidad=identidad,
        stats=(total_calif, total_cambios)
    )

# ============================================================
# SEDE (FDW)
# ============================================================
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