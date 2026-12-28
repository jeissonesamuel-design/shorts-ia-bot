import hashlib
import hmac
import os
import threading
import requests
from flask import Flask, request, jsonify

app = Flask(__name__)

BOT_TOKEN = os.environ.get("BOT_TOKEN", "").strip()
TELEGRAM_API = f"https://api.telegram.org/bot{BOT_TOKEN}" if BOT_TOKEN else ""
DEFAULT_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
GH_TOKEN = os.environ.get("GH_TOKEN", "").strip()
GH_REPO = os.environ.get("GH_REPO", "").strip()  # Ejemplo: tuusuario/shorts-ia-bot
AUTO_SHORT_SECRET = os.environ.get("AUTO_SHORT_SECRET", "").strip()

# Secreto del webhook derivado del token (no hay que configurar nada)
PUBLIC_URL = (os.environ.get("PUBLIC_URL") or os.environ.get("RENDER_EXTERNAL_URL") or "").strip().rstrip("/")
WEBHOOK_SECRET = hashlib.sha256(f"webhook:{BOT_TOKEN}".encode()).hexdigest()


def registrar_webhook():
    if not (BOT_TOKEN and PUBLIC_URL):
        print("AVISO: sin PUBLIC_URL el webhook no queda protegido.", flush=True)
        return
    try:
        r = requests.post(f"{TELEGRAM_API}/setWebhook",
                          json={"url": f"{PUBLIC_URL}/webhook", "secret_token": WEBHOOK_SECRET}, timeout=12)
        print("Webhook registrado:", r.json().get("ok"), flush=True)
    except (requests.RequestException, ValueError) as e:
        print("No se pudo registrar el webhook:", type(e).__name__, flush=True)


def enviar_mensaje(chat_id, texto):
    if not chat_id or not BOT_TOKEN:
        print("Telegram no configurado: falta BOT_TOKEN o chat_id.", flush=True)
        return False
    try:
        response = requests.post(f"{TELEGRAM_API}/sendMessage", json={"chat_id": chat_id, "text": texto}, timeout=12)
        response.raise_for_status()
        return True
    except requests.RequestException as e:
        print("Error Telegram:", e, flush=True)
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
        r = requests.post(url, headers=headers, json=payload, timeout=15)
        if r.status_code == 204:
            return True, "OK"
        return False, f"GitHub HTTP {r.status_code}: {r.text[:180]}"
    except requests.RequestException as exc:
        return False, f"No se pudo contactar con GitHub: {exc}"


def procesar_actualizacion(data):
    try:
        msg = data.get("message") or data.get("edited_message") or {}
        chat_id = (msg.get("chat") or {}).get("id")
        texto = (msg.get("text") or "").strip()
        if not chat_id or not texto:
            return

        if str(chat_id) != DEFAULT_CHAT_ID:
            enviar_mensaje(chat_id, f"Bot privado. Tu ID de chat es {chat_id}. Si eres el dueño, ponlo en TELEGRAM_CHAT_ID en Render.")
            return

        partes = texto.split(None, 1)
        comando = partes[0].split("@")[0].lower()
        tema = partes[1].strip() if len(partes) > 1 else ""

        if comando == "/start":
            enviar_mensaje(chat_id, "🎬 ¡Vamos a crear un short 3D estilo «En este pueblo…» (Roblox R6 pastel)! Con personajes cúbicos articulados, avenida colorida, voz neuronal, música de misterio y subtítulos centrados palabra por palabra.")
            ok, detalle = disparar_github_action(chat_id, "", "En este pueblo Roblox R6 3D", False)
            if ok:
                enviar_mensaje(chat_id, "🚀 ¡Producción iniciada! Te enviaré el MP4 con título y hashtags apenas termine. También puedes escribir `/pueblo tu idea` o cualquier tema directo.")
            else:
                enviar_mensaje(chat_id, f"❌ No pude iniciar la producción: {detalle}")
        elif comando in ("/pueblo", "/short", "/clay", "/subir"):
            if comando == "/pueblo":
                estilo = "En este pueblo Roblox R6 3D"
            elif comando == "/clay":
                estilo = "clay"
            elif comando == "/short":
                estilo = "low_poly"
            else:
                estilo = "En este pueblo Roblox R6 3D"
            subir_yt = (comando == "/subir")
            ok, detalle = disparar_github_action(chat_id, tema, estilo, subir_yt)
            if ok:
                enviar_mensaje(chat_id, f"🚀 Producción 3D iniciada ({estilo}). Tema: {tema or 'historia sorpresa de pueblo'}")
            else:
                enviar_mensaje(chat_id, f"❌ No pude iniciar la producción: {detalle}")
        elif not comando.startswith("/"):
            ok, detalle = disparar_github_action(chat_id, texto, "En este pueblo Roblox R6 3D", False)
            if ok:
                enviar_mensaje(chat_id, f"🎥 ¡Recibido! Voy a crear una historia 3D estilo «En este pueblo…» (Roblox R6) sobre: {texto}. Te enviaré el vídeo al terminar.")
            else:
                enviar_mensaje(chat_id, f"❌ No pude iniciar la producción: {detalle}")
    except Exception as exc:
        print(f"Error procesando actualización de Telegram: {exc}", flush=True)


@app.route("/", methods=["GET"])
def home():
    return f"Puente Telegram -> GitHub Actions Activo (repo={bool(GH_REPO)}, token={bool(GH_TOKEN)}).", 200


@app.route("/auto-short", methods=["GET", "POST"])
def auto_short():
    if not AUTO_SHORT_SECRET:
        return jsonify({"ok": False, "detalle": "AUTO_SHORT_SECRET no está configurado."}), 503
    auth = request.headers.get("Authorization", "")
    if auth != f"Bearer {AUTO_SHORT_SECRET}":
        return jsonify({"ok": False, "detalle": "No autorizado."}), 401
    if not DEFAULT_CHAT_ID:
        return jsonify({"ok": False, "detalle": "Falta TELEGRAM_CHAT_ID en Render."}), 503
    ok, msg = disparar_github_action(DEFAULT_CHAT_ID, "", "auto", True)
    return jsonify({"ok": ok, "detalle": msg}), 200 if ok else 502


@app.route("/webhook", methods=["POST"])
def webhook():
    recibido = request.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
    if PUBLIC_URL and not hmac.compare_digest(recibido.encode(), WEBHOOK_SECRET.encode()):
        return jsonify({"ok": False}), 403
    data = request.get_json(silent=True) or {}
    threading.Thread(target=procesar_actualizacion, args=(data,), daemon=True).start()
    return jsonify({"ok": True}), 200


@app.errorhandler(Exception)
def manejar_error(exc):
    app.logger.exception("Error interno de la aplicación", exc_info=exc)
    return jsonify({"ok": False, "error": "internal_error"}), 200


registrar_webhook()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
