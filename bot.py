import os
import logging
import requests

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)

TELEGRAM_TOKEN = os.environ["TELEGRAM_TOKEN"]
OPENROUTER_API_KEY = os.environ["OPENROUTER_API_KEY"]
MODEL = os.environ.get("OPENROUTER_MODEL", "meta-llama/llama-3.2-3b-instruct:free")
SYSTEM_PROMPT = os.environ.get("SYSTEM_PROMPT", "Eres un asistente útil y conciso. Responde siempre en el idioma del usuario.")

TELEGRAM_API = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}"
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

def tg_get(method, params=None):
    r = requests.get(f"{TELEGRAM_API}/{method}", params=params, timeout=30)
    r.raise_for_status()
    return r.json()

def tg_post(method, json=None):
    r = requests.post(f"{TELEGRAM_API}/{method}", json=json, timeout=30)
    r.raise_for_status()
    return r.json()

def send_message(chat_id, text):
    tg_post("sendMessage", {"chat_id": chat_id, "text": text})

def send_typing(chat_id):
    tg_post("sendChatAction", {"chat_id": chat_id, "action": "typing"})

def ask_openrouter(user_message: str) -> str:
    headers = {
        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
        "Content-Type": "application/json",
        "HTTP-Referer": "https://github.com/gustavocfuentes/palantirgun",
        "X-Title": "PalantirGun Bot",
    }
    payload = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_message},
        ],
    }
    r = requests.post(OPENROUTER_URL, headers=headers, json=payload, timeout=60)
    r.raise_for_status()
    data = r.json()
    return data["choices"][0]["message"]["content"].strip()

def handle_update(update: dict):
    message = update.get("message") or update.get("edited_message")
    if not message:
        return
    chat_id = message["chat"]["id"]
    text = message.get("text", "").strip()
    if not text:
        return
    if text.startswith("/start"):
        send_message(chat_id, "Hola! Soy un bot impulsado por IA. Escríbeme lo que quieras.")
        return
    if text.startswith("/help"):
        send_message(chat_id, f"Modelo actual: {MODEL}\nEscríbeme cualquier pregunta y te responderé.")
        return
    send_typing(chat_id)
    try:
        reply = ask_openrouter(text)
    except Exception as e:
        log.error("OpenRouter error: %s", e)
        send_message(chat_id, "Lo siento, hubo un error al procesar tu mensaje. Intenta de nuevo.")
        return
    send_message(chat_id, reply)

def run_polling():
    log.info("Iniciando bot con modelo %s", MODEL)
    offset = None
    while True:
        try:
            params = {"timeout": 30, "allowed_updates": ["message", "edited_message"]}
            if offset is not None:
                params["offset"] = offset
            resp = tg_get("getUpdates", params)
            updates = resp.get("result", [])
            for update in updates:
                try:
                    handle_update(update)
                except Exception as e:
                    log.error("Error handling update %s: %s", update.get("update_id"), e)
                offset = update["update_id"] + 1
        except requests.exceptions.RequestException as e:
            log.warning("Network error: %s", e)
        except Exception as e:
            log.error("Polling error: %s", e)

if __name__ == "__main__":
    run_polling()
