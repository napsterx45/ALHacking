"""
FastAPI webhook server.

Endpoints:
  POST /webhooks/call/incoming   — Twilio: new inbound call
  POST /webhooks/call/gather     — Twilio: caller speech result
  GET  /webhooks/whatsapp        — Meta: webhook verification
  POST /webhooks/whatsapp        — Meta: incoming WhatsApp message
  POST /admin/email/process      — Manual trigger to process unread emails
  GET  /health                   — Health check
"""
import logging
from contextlib import asynccontextmanager
from typing import Any

import uvicorn
from fastapi import FastAPI, Form, HTTPException, Query, Request, Response
from fastapi.responses import JSONResponse, PlainTextResponse

from .ai_handler import AIHandler
from .call_handler import CallHandler
from .config import load_config
from .email_handler import EmailHandler
from .whatsapp_handler import WhatsAppHandler

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Dependency setup at startup
# ---------------------------------------------------------------------------

_handlers: dict[str, Any] = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    config = load_config()
    ai = AIHandler(config)
    _handlers["ai"] = ai
    _handlers["call"] = CallHandler(config, ai)
    _handlers["whatsapp"] = WhatsAppHandler(config, ai)
    _handlers["email"] = EmailHandler(config, ai)
    logger.info("All handlers initialised.")
    yield
    _handlers.clear()


app = FastAPI(title="Communication Automation Bot", lifespan=lifespan)


def get_call() -> CallHandler:
    return _handlers["call"]


def get_whatsapp() -> WhatsAppHandler:
    return _handlers["whatsapp"]


def get_email() -> EmailHandler:
    return _handlers["email"]


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------

@app.get("/health")
def health():
    return {"status": "ok"}


# ---------------------------------------------------------------------------
# Twilio — Calls
# ---------------------------------------------------------------------------

@app.post("/webhooks/call/incoming")
def call_incoming():
    """Initial webhook when a call arrives. Returns TwiML greeting."""
    twiml = get_call().twiml_greet_and_gather()
    return Response(content=twiml, media_type="application/xml")


@app.post("/webhooks/call/gather")
def call_gather(
    From: str = Form(...),
    SpeechResult: str = Form(""),
    Confidence: float = Form(0.0),
):
    """Called by Twilio after capturing the caller's speech."""
    logger.info("Call from %s | Speech: %s (conf=%.2f)", From, SpeechResult, Confidence)

    if not SpeechResult:
        twiml = (
            '<Response>'
            '<Say language="fr-FR" voice="Polly.Lea-Neural">'
            "Je n'ai pas pu comprendre votre message. Veuillez rappeler ou envoyer un SMS."
            "</Say>"
            "<Hangup/>"
            "</Response>"
        )
        return Response(content=twiml, media_type="application/xml")

    twiml = get_call().twiml_respond(caller=From, speech_result=SpeechResult)
    return Response(content=twiml, media_type="application/xml")


# ---------------------------------------------------------------------------
# Meta — WhatsApp
# ---------------------------------------------------------------------------

@app.get("/webhooks/whatsapp")
def whatsapp_verify(
    hub_mode: str = Query(alias="hub.mode", default=""),
    hub_verify_token: str = Query(alias="hub.verify_token", default=""),
    hub_challenge: str = Query(alias="hub.challenge", default=""),
):
    """Meta webhook verification (one-time setup)."""
    challenge = get_whatsapp().verify_webhook(hub_mode, hub_verify_token, hub_challenge)
    if challenge is None:
        raise HTTPException(status_code=403, detail="Verification failed")
    return PlainTextResponse(challenge)


@app.post("/webhooks/whatsapp")
async def whatsapp_incoming(request: Request):
    """Receive WhatsApp messages."""
    payload = await request.json()
    logger.info("WhatsApp payload received")
    get_whatsapp().process_incoming(payload)
    return JSONResponse({"status": "ok"})


# ---------------------------------------------------------------------------
# Admin — Email processing
# ---------------------------------------------------------------------------

@app.post("/admin/email/process")
def email_process(max_results: int = Query(default=10, le=50)):
    """Manually trigger processing of unread emails."""
    results = get_email().process_unread_emails(max_results=max_results)
    return {"processed": len(results), "details": results}


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main():
    from .config import load_config
    cfg = load_config()
    uvicorn.run("communication_bot.app:app", host=cfg.host, port=cfg.port, reload=False)


if __name__ == "__main__":
    main()
