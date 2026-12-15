import os
import requests
from flask import Flask, request, jsonify

app = Flask(__name__)

BOT_TOKEN = os.environ.get("BOT_TOKEN", "9103296553:AAH8ZMBJbT-3_EMSBLKle9vWFNaeo8TmMlE")
TELEGRAM_API = f"https://api.telegram.org/bot{BOT_TOKEN}"
DEFAULT_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "5932108293")
GH_TOKEN = os.environ.get("GH_TOKEN", "").strip()
GH_REPO = os.environ.get("GH_REPO", "").strip()  # Ejemplo: tuusuario/shorts-ia-bot


def enviar_mensaje(chat_id, texto):
    if not chat_id:
        return
    try:
        requests.post(f"{TELEGRAM_API}/sendMessage", json={"chat_id": chat_id, "text": texto}, timeout=12)
    except Exception as e:
        print("Error Telegram:", e)


def disparar_github_action(chat_id, tema, estilo, subir_yt):
    if not GH_TOKEN or not GH_REPO:
        return False, "Faltan GH_TOKEN o GH_REPO en las variables de entorno de Render."

    url = f"https://api.github.com/repos/{GH_REPO}/actions/workflows/render_short.yml/dispatches"
    headers = {
        "Authorization": f"Bearer {GH_TOKEN}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28"
    }
    payload = {
        "ref": "main",
        "inputs": {
            "chat_id": str(chat_id),
            "tema": tema,
            "estilo": estilo,
            "subir_yt": "true" if subir_yt else "false"
        }
    }
    r = requests.post(url, headers=headers, json=payload, timeout=15)
    if r.status_code == 204:
        return True, "OK"
    return False, f"GitHub HTTP {r.status_code}: {r.text[:180]}"


@app.route("/", methods=["GET"])
def home():
    return f"Puente Telegram -> GitHub Actions Activo (repo={bool(GH_REPO)}, token={bool(GH_TOKEN)}).", 200


@app.route("/auto-short", methods=["GET", "POST"])
def auto_short():
    ok, msg = disparar_github_action(DEFAULT_CHAT_ID, "", "auto", True)
    return jsonify({"ok": ok, "detalle": msg}), 200 if ok else 500


@app.route(f"/{BOT_TOKEN}", methods=["POST"])
@app.route("/webhook", methods=["POST"])
def webhook():
    data = request.get_json(silent=True) or {}
    msg = data.get("message", {})
    chat_id = msg.get("chat", {}).get("id")
    texto = msg.get("text", "").strip()

    if chat_id and texto:
        partes = texto.split(None, 1)
        comando = partes[0].split("@")[0].lower()
        tema = partes[1].strip() if len(partes) > 1 else ""

        if comando == "/start":
            enviar_mensaje(chat_id, (
                "🎬 *Motor 1080p (GitHub Actions + IA Visual) Listo*\n\n"
                "Comandos:\n"
                "• `/short [tema]` → Estilo Low-Poly 3D\n"
                "• `/clay [tema]` → Estilo Plastilina Play-Doh\n"
                "• `/subir [tema]` → Genera y publica directo en YouTube"
            ))
        elif comando in ("/short", "/clay", "/subir"):
            estilo = "clay" if comando == "/clay" else ("low_poly" if comando == "/short" else "auto")
            subir_yt = (comando == "/subir")
            ok, detalle = disparar_github_action(chat_id, tema, estilo, subir_yt)
            if ok:
                etiqueta = "Plastilina Play-Doh" if estilo == "clay" else ("Low-Poly 3D" if estilo == "low_poly" else "Auto")
                enviar_mensaje(chat_id, f"🚀 Orden enviada a GitHub Actions (1080p / 30 FPS)\nEstilo: {etiqueta}\nTema: {tema or 'Aleatorio viral'}")
            else:
                enviar_mensaje(chat_id, f"❌ Error al conectar con GitHub Actions: {detalle}")

    return jsonify({"ok": True}), 200


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
