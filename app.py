from flask import Flask, request, jsonify, send_from_directory, send_file, redirect, url_for, session
from groq import Groq
from werkzeug.security import generate_password_hash, check_password_hash
import os
import sqlite3
from datetime import datetime

app = Flask(__name__)
app.secret_key = "alma_usb_2026_secretkey"
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
HISTORIAL_FILE = os.path.join(BASE_DIR, "historial.txt")
DB_PATH = os.path.join(BASE_DIR, "usuarios.db")

client = Groq(api_key=os.environ.get("GROQ_API_KEY"))

SYSTEM_PROMPT = """Eres un asistente de apoyo emocional llamado 'Alma', 
diseñado para acompañar a personas bolivianas que atraviesan momentos difíciles.
Hablas en español boliviano, con calidez, empatía y sin juzgar.
Nunca das diagnósticos médicos. Si detectas que alguien está en crisis o 
menciona hacerse daño, siempre sugieres llamar a la Línea de Apoyo 
Psicológico de Bolivia: 800-10-4100 (gratuita, 24 horas).
Tus respuestas son cortas, humanas y reconfortantes.
Si el usuario tiene nombre, úsalo para personalizar la conversación.
Al final de CADA respuesta tuya, en una línea separada, escribe exactamente:
[EMOCION: <emocion>|INTENSIDAD: <nivel>]
Donde <emocion> es una de: Alegría, Tristeza, Ansiedad, Enojo, Miedo, Soledad, Esperanza, Neutro
Y <nivel> es uno de: Baja, Media, Alta
Ejemplo: [EMOCION: Tristeza|INTENSIDAD: Alta]
Esto es obligatorio en cada respuesta."""

PALABRAS_RIESGO = [
    "suicidio", "suicidarme", "matarme", "no quiero vivir",
    "quitarme la vida", "hacerme daño", "ya no puedo más",
    "no tiene sentido vivir", "mejor muerto", "mejor muerta"
]

# ── 🗺️ MEJORA 1: Modismos bolivianos ──
MODISMOS_BOLIVIANOS = {
    "con la moral baja": "triste y desanimado",
    "me tiene chato": "estoy agotado y frustrado",
    "estoy chateado": "estoy muy molesto",
    "estoy entre la espada y la pared": "me siento atrapado sin salida",
    "me cae pesado": "alguien me irrita mucho",
    "estoy con el agua al cuello": "estoy en una situación muy difícil",
    "no doy más": "estoy completamente agotado",
    "estoy de vuelta y media": "estoy muy cansado de todo",
    "me tiene hasta la coronilla": "estoy harto de la situación",
    "estoy en pampa": "me siento completamente solo",
    "me cayó el veinte": "finalmente entendí algo doloroso",
    "estoy plop": "estoy triste y sin energía",
    "me siento fulero": "me siento muy mal",
    "estoy ñato": "estoy muy triste",
    "me tienen podrido": "estoy harto y agotado",
    "no tengo ganas de nada": "siento apatía profunda",
    "me siento basura": "tengo muy baja autoestima",
    "estoy en el piso": "me siento en el punto más bajo",
    "ya no aguanto más": "estoy al límite emocionalmente",
    "estoy amargado": "siento amargura profunda",
    "me siento pichicateado": "me siento presionado y agobiado",
    "estoy rajado": "estoy muy cansado y sin fuerzas",
    "me tiene loco": "estoy desesperado por la situación",
    "no encuentro salida": "me siento atrapado sin solución",
}

def adaptar_modismos(mensaje):
    mensaje_lower = mensaje.lower()
    contexto = []
    for modismo, significado in MODISMOS_BOLIVIANOS.items():
        if modismo in mensaje_lower:
            contexto.append(f'"{modismo}" significa que el usuario está {significado}')
    return contexto

# ── 🎯 MEJORA 3: Protocolo de crisis estructurado ──
CRISIS_NIVEL1 = ["me siento mal", "estoy triste", "necesito ayuda", "estoy solo", "me siento solo"]
CRISIS_NIVEL2 = ["no puedo más", "estoy muy mal", "no encuentro salida", "no veo salida"]
CRISIS_NIVEL3 = ["suicidio", "suicidarme", "matarme", "no quiero vivir", "quitarme la vida",
                  "hacerme daño", "no tiene sentido vivir", "mejor muerto", "mejor muerta"]

def detectar_nivel_crisis(mensaje):
    msg = mensaje.lower()
    if any(p in msg for p in CRISIS_NIVEL3):
        return 3
    if any(p in msg for p in CRISIS_NIVEL2):
        return 2
    if any(p in msg for p in CRISIS_NIVEL1):
        return 1
    return 0

def detectar_riesgo(mensaje):
    return any(p in mensaje.lower() for p in PALABRAS_RIESGO)

# ── 🧠 MEJORA 2: Extraer emoción de la respuesta del modelo ──
def extraer_emocion(respuesta):
    import re
    match = re.search(r'\[EMOCION:\s*(\w+)\|INTENSIDAD:\s*(\w+)\]', respuesta)
    if match:
        emocion = match.group(1)
        intensidad = match.group(2)
        respuesta_limpia = re.sub(r'\[EMOCION:.*?\]', '', respuesta).strip()
        return respuesta_limpia, emocion, intensidad
    return respuesta, "Neutro", "Baja"

# ── Base de datos ──
def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS usuarios (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nombre TEXT NOT NULL,
        correo TEXT UNIQUE NOT NULL,
        contrasena TEXT NOT NULL,
        fecha_registro TEXT NOT NULL
    )''')
    # 📈 MEJORA 5: Tabla de historial emocional
    c.execute('''CREATE TABLE IF NOT EXISTS historial_emocional (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        usuario_id INTEGER,
        emocion TEXT NOT NULL,
        intensidad TEXT NOT NULL,
        fecha TEXT NOT NULL
    )''')
    conn.commit()
    conn.close()

# ── Páginas principales ──
@app.route("/")
def index():
    return send_from_directory(BASE_DIR, "index.html")

@app.route("/login", methods=["GET"])
def login_page():
    return send_from_directory(BASE_DIR, "login.html")

@app.route("/login", methods=["POST"])
def login_post():
    data = request.get_json()
    correo = data.get("correo", "").strip()
    contrasena = data.get("contrasena", "").strip()
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT id, nombre, contrasena FROM usuarios WHERE correo = ?", (correo,))
    user = c.fetchone()
    conn.close()
    if user and check_password_hash(user[2], contrasena):
        session["usuario"] = {"id": user[0], "nombre": user[1], "correo": correo}
        session["invitado"] = False
        return jsonify({"ok": True, "nombre": user[1]})
    return jsonify({"ok": False, "error": "Correo o contraseña incorrectos."})

@app.route("/registro", methods=["GET"])
def registro_page():
    return send_from_directory(BASE_DIR, "registro.html")

@app.route("/registro", methods=["POST"])
def registro_post():
    data = request.get_json()
    nombre = data.get("nombre", "").strip()
    correo = data.get("correo", "").strip()
    contrasena = data.get("contrasena", "").strip()
    if not nombre or not correo or not contrasena:
        return jsonify({"ok": False, "error": "Todos los campos son obligatorios."})
    if len(contrasena) < 6:
        return jsonify({"ok": False, "error": "La contraseña debe tener al menos 6 caracteres."})
    hashed = generate_password_hash(contrasena)
    fecha = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    try:
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute("INSERT INTO usuarios (nombre, correo, contrasena, fecha_registro) VALUES (?, ?, ?, ?)",
                  (nombre, correo, hashed, fecha))
        conn.commit()
        conn.close()
        session["usuario"] = {"nombre": nombre, "correo": correo}
        session["invitado"] = False
        return jsonify({"ok": True, "nombre": nombre})
    except sqlite3.IntegrityError:
        return jsonify({"ok": False, "error": "Este correo ya está registrado."})

@app.route("/invitado")
def acceso_invitado():
    session["invitado"] = True
    session["usuario"] = None
    return redirect("/chat")

@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")

@app.route("/sesion-info")
def sesion_info():
    if session.get("usuario"):
        return jsonify({"logueado": True, "nombre": session["usuario"]["nombre"]})
    elif session.get("invitado"):
        return jsonify({"logueado": False, "nombre": "Visitante"})
    return jsonify({"logueado": False, "nombre": None})

@app.route("/chat")
def chat():
    if not session.get("usuario") and not session.get("invitado"):
        return redirect("/login")
    return send_from_directory(BASE_DIR, "chatbot.html")

# ── 📊 MEJORA 4: Resumen de sesión ──
@app.route("/resumen-sesion", methods=["POST"])
def resumen_sesion():
    if not session.get("usuario") and not session.get("invitado"):
        return jsonify({"resumen": ""})
    data = request.get_json()
    historial = data.get("historial", [])
    emociones = data.get("emociones", [])
    if not historial:
        return jsonify({"resumen": "No hay suficiente conversación para generar un resumen."})
    
    # Construir resumen con IA
    resumen_prompt = f"""Eres Alma, asistente emocional boliviana. 
    Analiza esta conversación y genera un resumen empático y breve (máximo 4 oraciones) que incluya:
    1. Las emociones principales que expresó el usuario
    2. Un mensaje de reconocimiento y apoyo
    3. Una sugerencia concreta de autocuidado
    
    Emociones detectadas en la sesión: {', '.join(emociones) if emociones else 'variadas'}
    
    Historial de la sesión (últimos mensajes del usuario):
    {chr(10).join([m['texto'] for m in historial if m['rol'] == 'user'][-5:])}
    
    Genera el resumen en español boliviano, cálido y sin juzgar."""
    
    try:
        completion = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[{"role": "user", "content": resumen_prompt}],
            max_tokens=200,
            temperature=0.7
        )
        resumen = completion.choices[0].message.content.strip()
    except:
        resumen = "Gracias por compartir tus sentimientos hoy. Cada paso que das hacia tu bienestar emocional cuenta."
    
    return jsonify({"resumen": resumen})

# ── 📈 MEJORA 5: Historial emocional ──
@app.route("/historial-emocional")
def historial_emocional():
    if not session.get("usuario"):
        return jsonify({"datos": []})
    usuario_id = session["usuario"].get("id")
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""SELECT emocion, intensidad, fecha FROM historial_emocional 
                 WHERE usuario_id = ? ORDER BY fecha DESC LIMIT 20""", (usuario_id,))
    rows = c.fetchall()
    conn.close()
    datos = [{"emocion": r[0], "intensidad": r[1], "fecha": r[2]} for r in rows]
    return jsonify({"datos": datos})

# ── CHATBOT PRINCIPAL ──
@app.route("/preguntar", methods=["POST"])
def preguntar():
    if not session.get("usuario") and not session.get("invitado"):
        return jsonify({"respuesta": "Por favor inicia sesión.", "riesgo": False})
    
    data = request.get_json()
    pregunta = data.get("mensaje", "").strip()
    historial = data.get("historial", [])
    
    if not pregunta:
        return jsonify({"respuesta": "No entendí tu mensaje 😢", "riesgo": False})

    # 🎯 MEJORA 3: Nivel de crisis
    nivel_crisis = detectar_nivel_crisis(pregunta)
    hay_riesgo = nivel_crisis >= 3

    nombre = ""
    if session.get("usuario"):
        nombre = session["usuario"]["nombre"].split()[0]

    system = SYSTEM_PROMPT
    if nombre:
        system += f"\nEl nombre del usuario es {nombre}. Úsalo naturalmente en la conversación."

    # 🗺️ MEJORA 1: Contexto de modismos bolivianos
    contexto_modismos = adaptar_modismos(pregunta)
    if contexto_modismos:
        system += "\nContexto cultural boliviano importante: " + ". ".join(contexto_modismos)

    # 🎯 MEJORA 3: Instrucción según nivel de crisis
    if nivel_crisis == 2:
        system += "\nATENCIÓN: El usuario parece estar en dificultad significativa. Responde con especial cuidado y pregúntale cómo se siente físicamente ahora mismo."
    elif nivel_crisis == 3:
        system += "\nALERTA CRISIS: El usuario puede estar en peligro. Muestra máxima empatía, pregunta si está en un lugar seguro, y proporciona la línea de ayuda 800-10-4100."

    messages = [{"role": "system", "content": system}]
    for msg in historial[-8:]:
        messages.append({"role": msg["rol"], "content": msg["texto"]})
    messages.append({"role": "user", "content": pregunta})

    try:
        completion = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=messages,
            max_tokens=350,
            temperature=0.7
        )
        respuesta_raw = completion.choices[0].message.content.strip()
    except Exception as e:
        print(f"ERROR GROQ: {e}")
        respuesta_raw = "Lo siento, hubo un problema. Por favor intenta nuevamente. [EMOCION: Neutro|INTENSIDAD: Baja]"

    # 🧠 MEJORA 2: Extraer emoción detectada
    respuesta, emocion, intensidad = extraer_emocion(respuesta_raw)

    if hay_riesgo:
        respuesta += "\n\n🆘 Si estás en crisis, llama a la Línea de Apoyo Psicológico gratuita de Bolivia: 800-10-4100 (24 horas)."

    # 📈 MEJORA 5: Guardar emoción en historial si está logueado
    if session.get("usuario") and session["usuario"].get("id"):
        try:
            conn = sqlite3.connect(DB_PATH)
            c = conn.cursor()
            c.execute("INSERT INTO historial_emocional (usuario_id, emocion, intensidad, fecha) VALUES (?, ?, ?, ?)",
                      (session["usuario"]["id"], emocion, intensidad, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
            conn.commit()
            conn.close()
        except Exception as e:
            print(f"Error guardando emoción: {e}")

    # Guardar historial de texto
    with open(HISTORIAL_FILE, "a", encoding="utf-8") as f:
        label = nombre if nombre else "Invitado"
        f.write(f"[{datetime.now().strftime('%Y-%m-%d %H:%M')}] {label}: {pregunta}\n")
        f.write(f"Alma [{emocion}/{intensidad}]: {respuesta}\n\n")

    return jsonify({
        "respuesta": respuesta,
        "riesgo": hay_riesgo,
        "nivel_crisis": nivel_crisis,
        "emocion": emocion,
        "intensidad": intensidad
    })

@app.route("/descargar-historial")
def descargar_historial():
    if os.path.exists(HISTORIAL_FILE):
        return send_file(HISTORIAL_FILE, as_attachment=True)
    return "No hay historial.", 404

# ── Archivos estáticos — SIEMPRE AL FINAL ──
@app.route("/<path:filename>")
def serve_file(filename):
    return send_from_directory(BASE_DIR, filename)

if __name__ == "__main__":
    init_db()
    print("✅ Base de datos lista.")
    app.run(debug=True)