import json
import logging
import os
import re
import secrets
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from PIL import Image, UnidentifiedImageError
from post import render, MAX_BYTES
from agent import Session, confirm, coordinates, react

HELP = """Puc gestionar botigues de la campanya activa i revisar refranys.
Prova «Quines botigues hi ha?», «Afegeix Forn Nou», «Canvia l’adreça del Forn Nou a Carrer Major, 7» o «Quins refranys estan pendents?».
Comparteix una ubicació i indica a quina botiga correspon. Les coordenades desades seran públiques.
Envia una foto amb el nom de la botiga al peu o escriu /post Forn Nou i envia la foto.
Confirma els canvis amb el botó. /cancel per esborrar la conversa."""


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


client = build_opener(NoRedirect())


class HealthHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/health":
            self.send_error(404)
            return
        payload = b'{"status":"ok"}'
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, format, *args):
        pass


def start_health_server(port):
    server = ThreadingHTTPServer(("0.0.0.0", port), HealthHandler)
    server.daemon_threads = True
    Thread(target=server.serve_forever, name="health-http", daemon=True).start()
    return server

class ServiceHTTPError(Exception):
    def __init__(self, service, status):
        self.service = service
        self.status = status
        super().__init__(service, status)


def request(url, body=None, token=None, method="POST"):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    data = json.dumps(body).encode() if body is not None else None
    with client.open(Request(url, data, headers, method=method), timeout=40) as response:
        return json.load(response)


def api(method, path, body=None):
    base = os.environ["NADAL_API_URL"].rstrip("/")
    try:
        return request(base + "/" + path, body, os.environ["NADAL_ADMIN_TOKEN"], method)
    except HTTPError as error:
        raise ServiceHTTPError("API", error.code) from None


def model(messages, tools):
    model_id = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")
    payload = {
        "model": model_id,
        "messages": messages, "tools": tools, "parallel_tool_calls": False,
        "store": False,
    }
    if model_id == "gpt-6-luna":
        payload["reasoning_effort"] = "none"
    try:
        data = request("https://api.openai.com/v1/chat/completions", payload,
                       os.environ["OPENAI_API_KEY"])
    except HTTPError as error:
        raise ServiceHTTPError("OpenAI", error.code) from None
    return data["choices"][0]["message"]


def telegram(action, **params):
    try:
        result = request("https://api.telegram.org/bot" + os.environ["TELEGRAM_BOT_TOKEN"]
                         + "/" + action, params)
    except HTTPError as error:
        raise ServiceHTTPError("Telegram", error.code) from None
    if not result["ok"]:
        raise RuntimeError("Telegram")
    return result["result"]


def download_photo(file_id):
    info = telegram("getFile", file_id=file_id)
    if info.get("file_size", 0) > MAX_BYTES:
        raise ValueError("La foto supera els 20 MB.")
    url = "https://api.telegram.org/file/bot" + os.environ["TELEGRAM_BOT_TOKEN"]
    with client.open(url + "/" + info["file_path"], timeout=40) as response:
        return response.read(MAX_BYTES + 1)


def send_post(user, png):
    boundary = secrets.token_hex(24)
    body = (
        f'--{boundary}\r\nContent-Disposition: form-data; name="chat_id"\r\n\r\n{user}\r\n'
        f'--{boundary}\r\nContent-Disposition: form-data; name="document"; filename="patrocinador.png"\r\n'
        'Content-Type: image/png\r\n\r\n'
    ).encode() + png + f"\r\n--{boundary}--\r\n".encode()
    url = "https://api.telegram.org/bot" + os.environ["TELEGRAM_BOT_TOKEN"] + "/sendDocument"
    headers = {"Content-Type": "multipart/form-data; boundary=" + boundary}
    with client.open(Request(url, body, headers), timeout=60) as response:
        if not json.load(response)["ok"]:
            raise RuntimeError("Telegram")


def handle_post(user, message, session):
    photos = message.get("photo", [])
    document = message.get("document", {})
    photo = photos[-1] if photos else document
    caption = (message.get("caption") or message.get("text", "")).strip()
    command = caption.split()[:1] == ["/post"]
    if not (photo or command or session.photo_id or session.post_name is not None):
        return False

    session.proposal = None
    session.expires = time.monotonic() + 600
    if document and document.get("mime_type") not in ("image/png", "image/jpeg", "image/webp"):
        telegram("sendMessage", chat_id=user, text="Envia una foto JPEG, PNG o WebP.")
        return True
    if command:
        session.post_name = ""
    if photo:
        session.photo_id = photo["file_id"]
    if caption:
        session.post_name = re.sub(
            r"^(?:/post|(?:genera|crea|fes) (?:un |el )?post (?:per a|per|de))\s*",
            "", caption, flags=re.IGNORECASE).strip()
    if not session.photo_id:
        telegram("sendMessage", chat_id=user, text="Envia la fotografia del patrocinador.")
    elif not session.post_name or len(session.post_name) > 90:
        telegram("sendMessage", chat_id=user, text="Quin nom hi posem? Escriu fins a 90 caràcters.")
    else:
        try:
            png = render(session.post_name, download_photo(session.photo_id))
            send_post(user, png)
        except (UnidentifiedImageError, Image.DecompressionBombError, ValueError, OSError, RuntimeError):
            telegram("sendMessage", chat_id=user,
                     text="No he pogut generar o enviar el post. Prova una foto JPEG o PNG de fins a 20 MB.")
        finally:
            session.photo_id = session.post_name = None
    return True


def handle(update, allowed, sessions):
    callback = update.get("callback_query", {})
    message = callback.get("message") or update.get("message", {})
    chat = message.get("chat", {})
    user = (callback or message).get("from", {}).get("id")
    if user not in allowed or chat.get("type") != "private" or chat.get("id") != user:
        return
    now = time.monotonic()
    if user not in sessions or now >= sessions[user].expires:
        sessions[user] = Session()
    session = sessions[user]
    buttons = None
    try:
        if callback:
            telegram("answerCallbackQuery", callback_query_id=callback["id"])
            action, _, nonce = callback.get("data", "").partition(":")
            reply = confirm(session, action, nonce, api)
        else:
            text = message.get("text", "").strip()
            location = message.get("location") or message.get("venue", {}).get("location")
            if text in ("/start", "/help", "/cancel"):
                sessions.pop(user, None)
                reply = HELP if text != "/cancel" else "Conversa esborrada."
            elif handle_post(user, message, session):
                return
            elif text or location:
                if location:
                    session.location = coordinates(location["latitude"], location["longitude"])
                    text = "He compartit una ubicació de Telegram."
                reply = react(session, text, model, api)
                session.expires = time.monotonic() + 600
                if session.proposal:
                    nonce = session.proposal.nonce
                    buttons = {"inline_keyboard": [[
                        {"text": "Confirma", "callback_data": "ok:" + nonce},
                        {"text": "Cancel·la", "callback_data": "cancel:" + nonce},
                    ]]}
            else:
                reply = HELP
    except ServiceHTTPError as error:
        logging.warning("%s HTTP %s", error.service, error.status)
        if error.service == "OpenAI":
            reply = {
                400: "OpenAI ha rebutjat la petició. Revisa OPENAI_MODEL i que el model admeti eines.",
                401: "OpenAI no ha acceptat OPENAI_API_KEY. Revisa la clau a Coolify.",
                429: "OpenAI ha limitat o esgotat la quota. Revisa la facturació i els límits del projecte.",
            }.get(error.status, f"OpenAI ha respost amb HTTP {error.status}. Consulta els logs del bot.")
        elif error.service == "API":
            reply = {
                401: "El backend ha rebutjat NADAL_ADMIN_TOKEN. Comprova que coincideixi amb Coolify.",
                404: "No s’ha trobat la ruta al backend. Comprova que Coolify tingui el desplegament actual.",
                409: "Ja hi ha una botiga amb aquest nom.",
                412: "La botiga ha canviat. Consulta-la de nou.",
                422: "El backend ha rebutjat les dades. Revisa el nom, l’adreça i les coordenades.",
            }.get(error.status, f"El backend ha respost amb HTTP {error.status}. Comprova els logs d’API.")
        else:
            reply = f"Telegram ha respost amb HTTP {error.status}. Comprova el token del bot i els seus logs."
    except (OSError, ValueError, KeyError, TypeError, IndexError, RuntimeError) as error:
        logging.warning("Error de servei %s", type(error).__name__)
        reply = "No he pogut completar la petició. Consulta la llista abans de repetir el canvi."
    for start in range(0, len(reply), 2000):
        params = {"reply_markup": buttons} if buttons and start == 0 else {}
        telegram("sendMessage", chat_id=user, text=reply[start:start + 2000], **params)


def main():
    for key in ("NADAL_API_URL", "TELEGRAM_BOT_TOKEN", "TELEGRAM_ADMIN_IDS",
                "OPENAI_API_KEY", "NADAL_ADMIN_TOKEN"):
        if not os.getenv(key, "").strip():
            raise SystemExit("Falta configurar " + key)
    if not os.environ["NADAL_API_URL"].startswith("https://"):
        raise SystemExit("Cal HTTPS per a NADAL_API_URL")
    port = int(os.getenv("PORT", "10000"))
    start_health_server(port)
    logging.info("Health check disponible al port %s", port)
    allowed = {int(uid) for uid in os.environ["TELEGRAM_ADMIN_IDS"].split(",")}
    sessions = {}
    offset = 0
    while True:
        try:
            updates = telegram("getUpdates", offset=offset, timeout=25,
                               allowed_updates=["message", "callback_query"])
            for update in updates:
                offset = update["update_id"] + 1
                handle(update, allowed, sessions)
        except Exception as error:
            # Els errors HTTP poden incloure el token de Telegram a l'URL.
            status = getattr(error, "status", getattr(error, "code", ""))
            if isinstance(error, ServiceHTTPError):
                logging.warning("%s HTTP %s durant el polling", error.service, status)
            else:
                logging.warning("Error de connexió %s (%s)", type(error).__name__, status)
            time.sleep(5)


if __name__ == "__main__":
    main()
