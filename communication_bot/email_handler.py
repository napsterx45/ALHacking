"""
Gmail handler using the Gmail API (OAuth 2.0).

Features:
- Poll for unread emails or receive push notifications via Pub/Sub
- Parse email content (plain text + HTML fallback)
- Generate AI reply and send via Gmail API
- Label processed emails to avoid duplicates
"""
import base64
import email as email_lib
import logging
import os
from email.mime.text import MIMEText

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

from .config import Config
from .ai_handler import AIHandler

logger = logging.getLogger(__name__)

SCOPES = [
    "https://www.googleapis.com/auth/gmail.modify",
    "https://www.googleapis.com/auth/gmail.send",
]

# Label applied to emails that have been auto-processed
BOT_LABEL = "AutoReplied"


class EmailHandler:
    def __init__(self, config: Config, ai: AIHandler):
        self.config = config
        self.ai = ai
        self.service = self._authenticate()
        self._bot_label_id = self._get_or_create_label(BOT_LABEL)

    # ------------------------------------------------------------------
    # Authentication
    # ------------------------------------------------------------------

    def _authenticate(self):
        creds = None
        token_file = self.config.gmail_token_file

        if os.path.exists(token_file):
            creds = Credentials.from_authorized_user_file(token_file, SCOPES)

        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
            else:
                flow = InstalledAppFlow.from_client_secrets_file(
                    self.config.gmail_credentials_file, SCOPES
                )
                creds = flow.run_local_server(port=0)
            with open(token_file, "w") as f:
                f.write(creds.to_json())

        return build("gmail", "v1", credentials=creds)

    # ------------------------------------------------------------------
    # Polling (cron / background task)
    # ------------------------------------------------------------------

    def process_unread_emails(self, max_results: int = 10) -> list[dict]:
        """Fetch unread emails, generate replies, send them, mark as read."""
        query = f"is:unread -label:{BOT_LABEL}"
        results = (
            self.service.users()
            .messages()
            .list(userId="me", q=query, maxResults=max_results)
            .execute()
        )
        messages = results.get("messages", [])
        processed = []

        for msg_ref in messages:
            try:
                result = self._process_single_email(msg_ref["id"])
                processed.append(result)
            except Exception as exc:
                logger.error("Failed to process email %s: %s", msg_ref["id"], exc)

        return processed

    def _process_single_email(self, msg_id: str) -> dict:
        msg = self.service.users().messages().get(userId="me", id=msg_id, format="full").execute()

        sender, subject, body = self._parse_message(msg)
        logger.info("Processing email from %s | Subject: %s", sender, subject)

        ai_result = self.ai.classify_and_respond(
            channel="email",
            sender=sender,
            message=body,
            subject=subject,
        )

        if ai_result.get("action") != "ignore":
            self._send_reply(msg_id, sender, subject, ai_result["reply"])

        # Mark as read + label as auto-replied
        self.service.users().messages().modify(
            userId="me",
            id=msg_id,
            body={
                "removeLabelIds": ["UNREAD"],
                "addLabelIds": [self._bot_label_id],
            },
        ).execute()

        return {
            "id": msg_id,
            "sender": sender,
            "subject": subject,
            "intent": ai_result.get("intent"),
            "urgent": ai_result.get("urgent", False),
            "replied": ai_result.get("action") != "ignore",
        }

    # ------------------------------------------------------------------
    # Parsing
    # ------------------------------------------------------------------

    def _parse_message(self, msg: dict) -> tuple[str, str, str]:
        headers = {h["name"]: h["value"] for h in msg["payload"].get("headers", [])}
        sender = headers.get("From", "unknown")
        subject = headers.get("Subject", "(sans objet)")
        body = self._extract_body(msg["payload"])
        return sender, subject, body

    def _extract_body(self, payload: dict) -> str:
        """Recursively extract plain text from MIME payload."""
        mime_type = payload.get("mimeType", "")
        if mime_type == "text/plain":
            data = payload.get("body", {}).get("data", "")
            return base64.urlsafe_b64decode(data).decode("utf-8", errors="replace")

        if mime_type == "text/html":
            data = payload.get("body", {}).get("data", "")
            html = base64.urlsafe_b64decode(data).decode("utf-8", errors="replace")
            # Strip HTML tags for a basic plain-text representation
            import re
            return re.sub(r"<[^>]+>", " ", html).strip()

        # Multipart — recurse into parts
        for part in payload.get("parts", []):
            text = self._extract_body(part)
            if text:
                return text

        return ""

    # ------------------------------------------------------------------
    # Sending
    # ------------------------------------------------------------------

    def _send_reply(self, original_id: str, to: str, original_subject: str, body: str) -> None:
        subject = original_subject if original_subject.startswith("Re:") else f"Re: {original_subject}"
        mime = MIMEText(body, "plain", "utf-8")
        mime["To"] = to
        mime["Subject"] = subject

        raw = base64.urlsafe_b64encode(mime.as_bytes()).decode()

        self.service.users().messages().send(
            userId="me",
            body={"raw": raw, "threadId": original_id},
        ).execute()

    # ------------------------------------------------------------------
    # Labels
    # ------------------------------------------------------------------

    def _get_or_create_label(self, name: str) -> str:
        labels = self.service.users().labels().list(userId="me").execute().get("labels", [])
        for label in labels:
            if label["name"] == name:
                return label["id"]

        created = (
            self.service.users()
            .labels()
            .create(userId="me", body={"name": name, "labelListVisibility": "labelShow"})
            .execute()
        )
        return created["id"]
