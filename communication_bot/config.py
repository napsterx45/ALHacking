import os
from dataclasses import dataclass


@dataclass
class Config:
    # Anthropic / Claude
    anthropic_api_key: str
    claude_model: str

    # Twilio (calls + optional SMS)
    twilio_account_sid: str
    twilio_auth_token: str
    twilio_phone_number: str  # E.164 format, e.g. +33612345678

    # WhatsApp Business (Meta Cloud API)
    whatsapp_token: str           # Bearer token from Meta developer console
    whatsapp_phone_number_id: str # Phone number ID (not the number itself)
    whatsapp_verify_token: str    # Webhook verify token you set in Meta console

    # Gmail
    gmail_credentials_file: str   # Path to OAuth2 credentials JSON
    gmail_token_file: str         # Path where the access token is cached

    # Server
    host: str
    port: int
    base_url: str                 # Public URL (e.g. ngrok) for webhook callbacks

    # Bot identity
    owner_name: str
    owner_context: str            # Short description of who you are / what topics to handle


def load_config() -> Config:
    return Config(
        anthropic_api_key=os.environ["ANTHROPIC_API_KEY"],
        claude_model=os.environ.get("CLAUDE_MODEL", "claude-sonnet-4-6"),

        twilio_account_sid=os.environ["TWILIO_ACCOUNT_SID"],
        twilio_auth_token=os.environ["TWILIO_AUTH_TOKEN"],
        twilio_phone_number=os.environ["TWILIO_PHONE_NUMBER"],

        whatsapp_token=os.environ["WHATSAPP_TOKEN"],
        whatsapp_phone_number_id=os.environ["WHATSAPP_PHONE_NUMBER_ID"],
        whatsapp_verify_token=os.environ["WHATSAPP_VERIFY_TOKEN"],

        gmail_credentials_file=os.environ.get("GMAIL_CREDENTIALS_FILE", "credentials.json"),
        gmail_token_file=os.environ.get("GMAIL_TOKEN_FILE", "token.json"),

        host=os.environ.get("HOST", "0.0.0.0"),
        port=int(os.environ.get("PORT", "8000")),
        base_url=os.environ["BASE_URL"],

        owner_name=os.environ.get("OWNER_NAME", "Le propriétaire"),
        owner_context=os.environ.get(
            "OWNER_CONTEXT",
            "Cette personne est occupée. Réponds de manière professionnelle et concise.",
        ),
    )
