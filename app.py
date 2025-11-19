from flask import Flask, render_template, request, redirect, url_for, session, flash
import random
from datetime import timedelta, datetime
from tinydb import TinyDB

# Base de datos JSON simple
db = TinyDB('scores.json')

# Configuración de la app Flask
app = Flask(__name__)
app.secret_key = "dev-secret-change-me"
app.permanent_session_lifetime = timedelta(hours=2)


# ------------------------------
# FUNCIONES AUXILIARES
# ------------------------------

def generar_lista_numeros(digitos: int, cantidad: int):
    """Genera una lista de números aleatorios de cierta cantidad y dígitos."""
    ini = 10**(digitos - 1)
    fin = 10**digitos - 1
    return [str(random.randint(ini, fin)) for _ in range(cantidad)]


def limpiar_sesion():
    """Limpia las variables de sesión al terminar el juego."""
    keys = ["name", "digits", "count", "attempt", "score", "numbers"]
    for k in keys:
        session.pop(k, None)


def ultimos_resultados(n=3):
    """Devuelve los últimos n resultados (más recientes primero)."""
    registros = db.all()
    if registros:
        registros = sorted(registros, key=lambda r: r.get("ts", ""), reverse=True)
        return registros[:n]
    return []


# ------------------------------
# RUTAS DE LA APLICACIÓN
# ------------------------------

@app.route("/", methods=["GET", "POST"])
def index():
    """Pantalla principal con formulario + tabla lateral de últimos jugadores."""
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        digits = int(request.form.get("digits", 3))
        count = int(request.form.get("count", 5))

        if not name:
            flash("Por favor ingresa tu nombre.")
            return redirect(url_for("index"))

        if digits not in (3, 4, 5):
            flash("Selecciona un número de dígitos válido (3, 4 o 5).")
            return redirect(url_for("index"))

        if not (1 <= count <= 20):
            flash("La cantidad de números debe estar entre 1 y 20.")
            return redirect(url_for("index"))

        # Inicializar juego
        session.permanent = True
        session["name"] = name
        session["digits"] = digits
        session["count"] = count
        session["attempt"] = 0
        session["score"] = 0
        session["numbers"] = generar_lista_numeros(digits, count)

        return redirect(url_for("play"))

    # GET — Mostrar los últimos 3 resultados
    ultimos = ultimos_resultados(3)
    return render_template("index.html", ultimos=ultimos)


@app.route("/play", methods=["GET", "POST"])
def play():
    """Pantalla de juego donde el usuario memoriza y responde."""
    if "name" not in session:
        return redirect(url_for("index"))

    if request.method == "POST":
        user_raw = request.form.get("answers", "").strip()
        correct_list = session.get("numbers", [])
        attempt = session.get("attempt", 0)
        score = session.get("score", 0)

        if not user_raw:
            flash("Ingresa tus respuestas separadas por espacios o comas.")
            return redirect(url_for("play"))

        # Normalizar entradas (acepta espacios o comas)
        user_list = [x.strip() for x in user_raw.replace(",", " ").split() if x.strip()]

        # Comparar respuestas
        correct = sum(1 for u, c in zip(user_list, correct_list) if u == c)

        # Actualizar puntaje e intento
        score += correct
        attempt += 1
        session["score"] = score
        session["attempt"] = attempt

        flash(f"Intento {attempt}: {correct} correctos de {len(correct_list)}.")

        # Si completó los 3 intentos, va al resultado final
        if attempt >= 3:
            return redirect(url_for("result"))
        else:
            # Nuevo set de números para el siguiente intento
            digits = session["digits"]
            count = session["count"]
            session["numbers"] = generar_lista_numeros(digits, count)
            return redirect(url_for("play"))

    # GET — Muestra números actuales
    return render_template("play.html",
                           name=session["name"],
                           digits=session["digits"],
                           count=session["count"],
                           numbers=session["numbers"],
                           attempt=session["attempt"],
                           score=session["score"])


@app.route("/result")
def result():
    """Pantalla final que muestra el puntaje y guarda el resultado."""
    if "name" not in session:
        return redirect(url_for("index"))

    data = {
        "name": session.get("name"),
        "digits": session.get("digits"),
        "count": session.get("count"),
        "attempt": session.get("attempt"),
        "score": session.get("score"),
        "max_score": session.get("count", 0) * 3
    }

    # Calcular porcentaje y mensaje según desempeño
    max_score = data["max_score"]
    porcentaje = (data["score"] / max_score) * 100 if max_score > 0 else 0

    if porcentaje >= 80:
        mensaje = "¡Excelente memoria! ??"
        color = "success"
    elif porcentaje >= 50:
        mensaje = "¡Bien hecho! Puedes mejorar un poco. ??"
        color = "warning"
    else:
        mensaje = "Sigue practicando ?? Tu memoria mejorará con cada intento."
        color = "danger"

    # Guardar resultado del jugador
    db.insert({
        "name": data["name"],
        "digits": data["digits"],
        "count": data["count"],
        "score": data["score"],
        "ts": datetime.utcnow().isoformat()
    })

    limpiar_sesion()
    return render_template("result.html", mensaje=mensaje, color=color, **data)


@app.errorhandler(404)
def not_found(e):
    """Redirige cualquier ruta no existente al inicio."""
    return redirect(url_for("index"))


# ------------------------------
# EJECUCIÓN LOCAL
# ------------------------------

if __name__ == "__main__":
    app.run(debug=True, port=8000)
