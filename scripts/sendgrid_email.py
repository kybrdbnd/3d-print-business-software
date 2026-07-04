#!/usr/bin/env python3
# Standard Library
import json
import mimetypes
import os
from base64 import b64encode
from pathlib import Path
from typing import Any, Dict, List, Optional

# Third Party
from dotenv import load_dotenv
from sendgrid import SendGridAPIClient
from sendgrid.helpers.mail import (
    Attachment,
    Disposition,
    FileContent,
    FileName,
    FileType,
    Mail,
)

load_dotenv()

SENDGRID_API_KEY = os.environ.get("SENDGRID_API_KEY", "your_sendgrid_api_key_here")
TO_EMAIL = "pranavpuri.p@hotmail.com"
SUBJECT = "Order Update"
TEMPLATE_NAME = "order_received.html"
FROM_EMAIL = "pranavpuri.p@hotmail.com"
CONTEXT_FILE = None
CONTEXT_JSON = json.dumps(
    {
        "invoice_number": "INV-001",
        "order_name": "Order 1",
        "total_cost": "150.50",
        "email_id": "customer1@example.com",
        "phone_number": "555-0101",
        "status": "In Progress",
        "date": "2026-07-04",
        "items": [
            {"name": "PLA Filament", "quantity": 2, "unit_price": 500.0},
            {"name": "Build Plate", "quantity": 1, "unit_price": 10.0},
        ],
    }
)
ATTACHMENTS: Optional[List[Dict[str, str]]] = [
    {"path": "../invoice/invoice_INV-001.pdf", "filename": "invoice_INV-001.pdf"}
]


def parse_context(
    context_json: Optional[str], context_file: Optional[str]
) -> Dict[str, Any]:
    if context_file:
        path = Path(context_file)
        if not path.exists():
            raise FileNotFoundError(f"Context file not found: {context_file}")
        return json.loads(path.read_text(encoding="utf-8"))
    if context_json:
        return json.loads(context_json)
    raise ValueError("Either CONTEXT_JSON or CONTEXT_FILE must be provided.")


def parse_attachments(
    attachment_paths: Optional[List[Dict[str, str]]],
) -> Optional[List[Dict[str, str]]]:
    if not attachment_paths:
        return None
    attachments = []
    for attachment in attachment_paths:
        path = Path(attachment["path"])
        if not path.exists():
            raise FileNotFoundError(f"Attachment not found: {path}")
        attachments.append(
            {"path": str(path), "filename": attachment.get("filename", path.name)}
        )
    return attachments


def build_message(
    from_email: str,
    to_email: str,
    subject: str,
    html_content: str,
    attachments: Optional[List[Dict[str, str]]] = None,
) -> Mail:
    message = Mail(
        from_email=from_email,
        to_emails=to_email,
        subject=subject,
        html_content=html_content,
    )

    if attachments:
        for attachment_data in attachments:
            path = Path(attachment_data["path"])
            filename = attachment_data.get("filename", path.name)
            mime_type = mimetypes.guess_type(str(path))[0] or "application/octet-stream"
            with path.open("rb") as f:
                content = f.read()
            encoded = b64encode(content).decode("utf-8")
            message.add_attachment(
                Attachment(
                    FileContent(encoded),
                    FileName(filename),
                    FileType(mime_type),
                    Disposition("attachment"),
                )
            )

    return message


def main() -> int:
    api_key = SENDGRID_API_KEY
    if not api_key or api_key == "your_sendgrid_api_key_here":
        print(
            "ERROR: SendGrid API key is not configured. Set SENDGRID_API_KEY or hard-code it in the script."
        )
        return 1

    try:
        context = parse_context(CONTEXT_JSON, CONTEXT_FILE)
    except Exception as exc:
        print(f"ERROR: Failed to parse context: {exc}")
        return 1

    attachments = None
    try:
        attachments = parse_attachments(ATTACHMENTS)
    except Exception as exc:
        print(f"ERROR: Failed to parse attachments: {exc}")
        return 1

    from_email = FROM_EMAIL
    html_content = json.dumps(context)

    print(
        f"Sending email via SendGrid to={TO_EMAIL} subject={SUBJECT} template={TEMPLATE_NAME} attachments={[a['filename'] for a in attachments] if attachments else []}"
    )

    message = build_message(
        from_email=from_email,
        to_email=TO_EMAIL,
        subject=SUBJECT,
        html_content=html_content,
        attachments=attachments,
    )

    try:
        client = SendGridAPIClient(api_key)
        response = client.send(message)
        print(
            f"Email sent successfully to={TO_EMAIL} status_code={response.status_code}"
        )
        return 0
    except Exception as exc:
        error_body = getattr(exc, "body", None)
        error_status = getattr(exc, "status_code", None)
        print(f"ERROR: Failed to send email ({exc.__class__.__name__}): {exc}")
        if error_status is not None:
            print(f"HTTP Status: {error_status}")
        if error_body is not None:
            print(f"Error body: {error_body}")
        print("Check your SendGrid API key, sender address, and account permissions.")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
