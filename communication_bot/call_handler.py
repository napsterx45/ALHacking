"""
Twilio Voice handler.

Flow:
  1. Incoming call  → /webhooks/call/incoming  → greet + gather (speech)
  2. Speech result  → /webhooks/call/gather    → classify with AI → TTS response
  3. If urgent      → send SMS to owner's real number

iOS setup: forward your iPhone calls to the Twilio number via
  Settings → Phone → Call Forwarding (when unavailable/busy).
"""
from twilio.rest import Client
from twilio.twiml.voice_response import VoiceResponse, Gather

from .config import Config
from .ai_handler import AIHandler


class CallHandler:
    def __init__(self, config: Config, ai: AIHandler):
        self.client = Client(config.twilio_account_sid, config.twilio_auth_token)
        self.config = config
        self.ai = ai

    # ------------------------------------------------------------------
    # TwiML generators (called by the FastAPI routes)
    # ------------------------------------------------------------------

    def twiml_greet_and_gather(self) -> str:
        """TwiML for the initial greeting — prompts caller to speak."""
        response = VoiceResponse()
        gather = Gather(
            input="speech",
            action=f"{self.config.base_url}/webhooks/call/gather",
            method="POST",
            language="fr-FR",
            speech_timeout="auto",
            timeout=5,
        )
        gather.say(
            f"Bonjour, vous êtes bien en contact avec le service de messagerie de "
            f"{self.config.owner_name}. "
            "Veuillez énoncer l'objet de votre appel après le bip.",
            language="fr-FR",
            voice="Polly.Lea-Neural",
        )
        response.append(gather)
        # Fallback if no speech detected
        response.say(
            "Je n'ai pas reçu de réponse. Laissez un message après le bip ou rappelez plus tard.",
            language="fr-FR",
            voice="Polly.Lea-Neural",
        )
        return str(response)

    def twiml_respond(self, caller: str, speech_result: str) -> str:
        """Generate TwiML after receiving the caller's speech."""
        ai_result = self.ai.classify_and_respond(
            channel="call",
            sender=caller,
            message=speech_result,
        )

        reply_text = ai_result.get("reply", "Merci pour votre appel. Au revoir.")

        response = VoiceResponse()
        response.say(reply_text, language="fr-FR", voice="Polly.Lea-Neural")

        if ai_result.get("urgent"):
            self._notify_owner_sms(caller, speech_result, ai_result.get("intent", ""))

        response.hangup()
        return str(response)

    # ------------------------------------------------------------------
    # Outbound helpers
    # ------------------------------------------------------------------

    def make_call(self, to: str, message: str) -> str:
        """Initiate an outbound call that reads a message via TTS."""
        twiml = f'<Response><Say language="fr-FR" voice="Polly.Lea-Neural">{message}</Say></Response>'
        call = self.client.calls.create(
            twiml=twiml,
            to=to,
            from_=self.config.twilio_phone_number,
        )
        return call.sid

    def _notify_owner_sms(self, caller: str, message: str, intent: str) -> None:
        """Send an SMS alert to the owner when a call is flagged urgent."""
        owner_number = self.config.twilio_phone_number  # owner's real number stored separately
        body = (
            f"[URGENT] Appel de {caller}\n"
            f"Sujet: {intent}\n"
            f"Message: {message[:200]}"
        )
        self.client.messages.create(
            body=body,
            from_=self.config.twilio_phone_number,
            to=owner_number,
        )
