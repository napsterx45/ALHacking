"""
AI handler — uses Claude to classify intent and generate replies.
"""
import anthropic
from .config import Config


SYSTEM_PROMPT_TEMPLATE = """Tu es l'assistant personnel de {owner_name}.
{owner_context}

Tes responsabilités :
1. Analyser le sujet/intention du message entrant
2. Générer une réponse appropriée et professionnelle au nom de {owner_name}
3. Signaler si le message est urgent et nécessite une attention immédiate

Règles :
- Réponds toujours en français sauf si l'interlocuteur écrit dans une autre langue
- Sois concis et poli
- Pour les appels téléphoniques, parle lentement et clairement car c'est du Text-to-Speech
- N'invente jamais d'informations sur des rendez-vous, prix ou engagements spécifiques
- Si tu ne sais pas comment répondre, propose de rappeler/répondre plus tard
"""


class AIHandler:
    def __init__(self, config: Config):
        self.client = anthropic.Anthropic(api_key=config.anthropic_api_key)
        self.model = config.claude_model
        self.system_prompt = SYSTEM_PROMPT_TEMPLATE.format(
            owner_name=config.owner_name,
            owner_context=config.owner_context,
        )

    def classify_and_respond(
        self,
        channel: str,          # "call" | "whatsapp" | "email"
        sender: str,           # phone number, WhatsApp ID, or email address
        message: str,          # incoming message / transcription
        subject: str = "",     # email subject or call topic if known
        history: list[dict] | None = None,  # prior conversation turns
    ) -> dict:
        """
        Returns:
            {
                "reply": str,          # message to send back
                "intent": str,         # detected intent/topic
                "urgent": bool,        # should the owner be notified immediately?
                "action": str,         # "reply" | "escalate" | "ignore"
            }
        """
        history = history or []

        channel_hint = {
            "call": "C'est un appel téléphonique (réponse vocale via TTS). Sois bref (max 3 phrases).",
            "whatsapp": "C'est un message WhatsApp. Tu peux être un peu plus détaillé.",
            "email": "C'est un email. Tu peux rédiger une réponse complète et structurée.",
        }.get(channel, "")

        user_content = (
            f"Canal: {channel}\n"
            f"Expéditeur: {sender}\n"
            + (f"Sujet: {subject}\n" if subject else "")
            + f"Message: {message}\n\n"
            f"{channel_hint}\n\n"
            "Réponds au format JSON strict:\n"
            '{"reply": "...", "intent": "...", "urgent": false, "action": "reply"}'
        )

        messages = history + [{"role": "user", "content": user_content}]

        response = self.client.messages.create(
            model=self.model,
            max_tokens=1024,
            system=self.system_prompt,
            messages=messages,
        )

        raw = response.content[0].text.strip()

        # Parse JSON from the response
        import json, re
        match = re.search(r"\{.*\}", raw, re.DOTALL)
        if match:
            return json.loads(match.group())

        # Fallback if Claude didn't return valid JSON
        return {
            "reply": raw,
            "intent": "unknown",
            "urgent": False,
            "action": "reply",
        }

    def transcribe_call_intent(self, spoken_text: str) -> str:
        """Lightweight call to extract the main topic from a voice transcription."""
        response = self.client.messages.create(
            model=self.model,
            max_tokens=100,
            system="Extrais le sujet principal en 5 mots maximum.",
            messages=[{"role": "user", "content": spoken_text}],
        )
        return response.content[0].text.strip()
