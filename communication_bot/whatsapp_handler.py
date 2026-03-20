"""
WhatsApp Business Cloud API handler (Meta).

Webhook flow:
  GET  /webhooks/whatsapp  → verify token challenge (Meta setup)
  POST /webhooks/whatsapp  → receive messages → AI reply → send via API
"""
import logging
import httpx

from .config import Config
from .ai_handler import AIHandler

logger = logging.getLogger(__name__)

META_API_URL = "https://graph.facebook.com/v19.0"

# In-memory conversation history per sender (whatsapp_id → list of turns)
# For production, replace with Redis/DB
_conversations: dict[str, list[dict]] = {}


class WhatsAppHandler:
    def __init__(self, config: Config, ai: AIHandler):
        self.config = config
        self.ai = ai
        self._headers = {
            "Authorization": f"Bearer {config.whatsapp_token}",
            "Content-Type": "application/json",
        }

    # ------------------------------------------------------------------
    # Webhook handlers
    # ------------------------------------------------------------------

    def verify_webhook(self, mode: str, token: str, challenge: str) -> str | None:
        """Returns the challenge string if verification passes, else None."""
        if mode == "subscribe" and token == self.config.whatsapp_verify_token:
            return challenge
        return None

    def process_incoming(self, payload: dict) -> None:
        """Process a raw webhook POST payload from Meta."""
        try:
            entry = payload["entry"][0]
            changes = entry["changes"][0]["value"]
            messages = changes.get("messages", [])
            if not messages:
                return

            msg = messages[0]
            sender_id = msg["from"]
            msg_type = msg.get("type", "text")

            if msg_type == "text":
                text = msg["text"]["body"]
            elif msg_type == "audio":
                text = "[Message vocal — veuillez envoyer un message texte]"
            else:
                text = f"[Type de message non supporté: {msg_type}]"

            self._handle_message(sender_id, text)

        except (KeyError, IndexError) as exc:
            logger.warning("Unexpected WhatsApp payload structure: %s", exc)

    # ------------------------------------------------------------------
    # Core logic
    # ------------------------------------------------------------------

    def _handle_message(self, sender_id: str, text: str) -> None:
        history = _conversations.get(sender_id, [])

        ai_result = self.ai.classify_and_respond(
            channel="whatsapp",
            sender=sender_id,
            message=text,
            history=history,
        )

        reply = ai_result.get("reply", "Merci pour votre message.")

        # Update history (keep last 10 turns to avoid context bloat)
        history.append({"role": "user", "content": text})
        history.append({"role": "assistant", "content": reply})
        _conversations[sender_id] = history[-20:]

        self.send_message(sender_id, reply)

    # ------------------------------------------------------------------
    # Outbound
    # ------------------------------------------------------------------

    def send_message(self, to: str, text: str) -> dict:
        """Send a text message via the WhatsApp Cloud API."""
        url = f"{META_API_URL}/{self.config.whatsapp_phone_number_id}/messages"
        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": to,
            "type": "text",
            "text": {"preview_url": False, "body": text},
        }
        with httpx.Client() as client:
            resp = client.post(url, json=payload, headers=self._headers, timeout=10)
            resp.raise_for_status()
            return resp.json()

    def send_template(self, to: str, template_name: str, language_code: str = "fr") -> dict:
        """Send an approved template message (e.g. for first contact)."""
        url = f"{META_API_URL}/{self.config.whatsapp_phone_number_id}/messages"
        payload = {
            "messaging_product": "whatsapp",
            "to": to,
            "type": "template",
            "template": {
                "name": template_name,
                "language": {"code": language_code},
            },
        }
        with httpx.Client() as client:
            resp = client.post(url, json=payload, headers=self._headers, timeout=10)
            resp.raise_for_status()
            return resp.json()
