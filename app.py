import os
import threading
import requests
from flask import Flask, request, jsonify

app = Flask(__name__)

BOT_TOKEN = os.environ.get("BOT_TOKEN", "").strip()
TELEGRAM_API = f"https://api.telegram.org/bot{BOT_TOKEN}" if BOT_TOKEN else ""
DEFAULT_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
GH_TOKEN = os.environ.get("GH_TOKEN", "").strip()
GH_REPO = os.environ.get("GH_REPO", "").strip()
AUTO_SHORT_SECRET = os.environ.get("AUTO_SHORT_SECRET", "").strip()


def enviar_mensaje(chat_id, texto):
    if not chat_id or not BOT_TOKEN:
        print("Telegram no configurado: falta BOT_TOKEN o chat_id.", flush=True)
        return False
    try:
        response = requests.post(
            f"{TELEGRAM_API}/sendMessage",
            json={"chat_id": chat_id, "text": texto},
            timeout=10,
        )
        if not response.ok:
            print(f"Error Telegram HTTP {response.status_code}: {response.text[:300]}", flush=True)
            return False
        return True
    except requests.RequestException as exc:
        print(f"Error enviando mensaje a Telegram: {exc}", flush=True)
        return False


def disparar_github_action(chat_id, tema, estilo, subir_yt):
    if not GH_TOKEN or not GH_REPO:
        return False, "Faltan GH_TOKEN o GH_REPO en las variables de entorno de Render."
    if not BOT_TOKEN:
        return False, "Falta BOT_TOKEN en las variables de entorno de Render."
    if "/" not in GH_REPO or GH_REPO.startswith("/") or GH_REPO.endswith("/"):
        return False, "GH_REPO debe tener el formato propietario/repositorio."

    url = f"https://api.github.com/repos/{GH_REPO}/actions/workflows/render_short.yml/dispatches"
    headers = {
        "Authorization": f"Bearer {GH_TOKEN}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    payload = {
        "ref": "main",
        "inputs": {
            "chat_id": str(chat_id),
            "tema": tema,
            "estilo": estilo,
            "subir_yt": "true" if subir_yt else "false",
        },
    }
    try:
        response = requests.post(url, headers=headers, json=payload, timeout=12)
        if response.status_code == 204:
            return True, "OK"
        return False, f"GitHub HTTP {response.status_code}: {response.text[:250]}"
    except requests.RequestException as exc:
        return False, f"No se pudo contactar con GitHub: {exc}"


def procesar_actualizacion(data):
    try:
        msg = data.get("message") or data.get("edited_message") or {}
        chat_id = (msg.get("chat") or {}).get("id")
        texto = (msg.get("text") or "").strip()
        if not chat_id or not texto:
            return

        partes = texto.split(None, 1)
        comando = partes[0].split("@")[0].lower()
        tema = partes[1].strip() if len(partes) > 1 else ""

        if comando == "/start":
            enviar_mensaje(chat_id,
                "🎬 Motor de videos listo.\n\n"
                "Comandos disponibles:\n"
                "/short [tema] - Video estilo Low-Poly 3D\n"
                "/clay [tema] - Video estilo plastilina\n"
                "/subir [tema] - Generar y publicar en YouTube"
            )
        elif comando in ("/short", "/clay", "/subir"):
            estilo = "clay" if comando == "/clay" else ("low_poly" if comando == "/short" else "auto")
            subir_yt = comando == "/subir"
            enviar_mensaje(chat_id, "⏳ Recibí tu solicitud. Estoy enviándola a GitHub Actions...")
            ok, detalle = disparar_github_action(chat_id, tema, estilo, subir_yt)
            if ok:
                etiqueta = "Plastilina" if estilo == "clay" else ("Low-Poly 3D" if estilo == "low_poly" else "Automático")
                enviar_mensaje(chat_id, f"🚀 Orden enviada a GitHub Actions.\nEstilo: {etiqueta}\nTema: {tema or 'Aleatorio'}")
            else:
                enviar_mensaje(chat_id, f"❌ No se pudo iniciar la generación.\n{detalle}")
        else:
            enviar_mensaje(chat_id, "No reconozco ese comando. Escribe /start para ver los comandos disponibles.")
    except Exception as exc:
        print(f"Error procesando actualización de Telegram: {exc}", flush=True)


@app.route("/", methods=["GET"])
def home():
    return f"Puente Telegram -> GitHub Actions Activo (repo={bool(GH_REPO)}, token={bool(GH_TOKEN)}).", 200


@app.route("/webhook", methods=["POST"])
def webhook():
    # Telegram necesita una respuesta rápida; el trabajo se procesa aparte para
    # evitar que Render cierre la conexión y devuelva 502 mientras espera a GitHub.
    data = request.get_json(silent=True) or {}
    threading.Thread(target=procesar_actualizacion, args=(data,), daemon=True).start()
    return jsonify({"ok": True}), 200


@app.route("/auto-short", methods=["GET", "POST"])
def auto_short():
    if not AUTO_SHORT_SECRET:
        return jsonify({"ok": False, "detalle": "AUTO_SHORT_SECRET no está configurado."}), 503
    if request.headers.get("Authorization", "") != f"Bearer {AUTO_SHORT_SECRET}":
        return jsonify({"ok": False, "detalle": "No autorizado."}), 401
    if not DEFAULT_CHAT_ID:
        return jsonify({"ok": False, "detalle": "Falta TELEGRAM_CHAT_ID en Render."}), 503
    ok, detalle = disparar_github_action(DEFAULT_CHAT_ID, "", "auto", True)
    return jsonify({"ok": ok, "detalle": detalle}), 200 if ok else 502


@app.errorhandler(Exception)
def manejar_error(exc):
    app.logger.exception("Error interno de la aplicación", exc_info=exc)
    return jsonify({"ok": False, "error": "internal_error"}), 200


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
