import email
import imaplib
import json
import os
import smtplib
from email.header import decode_header
from email.message import EmailMessage
from typing import Callable, Dict


def _is_dry_run() -> bool:
    return os.getenv("DRY_RUN", "true").lower() == "true"


def _decode_header_value(val: str) -> str:
    if not val:
        return ""
    return "".join(
        part.decode(enc or "utf-8", errors="replace") if isinstance(part, bytes) else part
        for part, enc in decode_header(val)
    )


def tool_read_emails(folder: str = "INBOX", limit: int = 3) -> str:
    addr = os.getenv("EMAIL_ADDRESS", "")
    pwd = os.getenv("EMAIL_APP_PASSWORD", "")
    if _is_dry_run() or not addr or not pwd:
        return f"[DRY_RUN] Simulated reading latest {limit} emails from {folder}."

    host = os.getenv("IMAP_HOST", "imap.gmail.com")
    port = int(os.getenv("IMAP_PORT", "993"))
    try:
        with imaplib.IMAP4_SSL(host, port) as mail:
            mail.login(addr, pwd)
            mail.select(folder, readonly=True)
            _, data = mail.search(None, "ALL")
            ids = data[0].split()[-limit:]
            results = []
            for m_id in ids:
                _, m_data = mail.fetch(m_id, "(RFC822)")
                msg = email.message_from_bytes(m_data[0][1])
                body = ""
                if msg.is_multipart():
                    for part in msg.walk():
                        if part.get_content_type() == "text/plain":
                            body = part.get_payload(decode=True).decode("utf-8", errors="replace")
                            break
                else:
                    body = msg.get_payload(decode=True).decode("utf-8", errors="replace")
                results.append({
                    "from": _decode_header_value(msg.get("From", "")),
                    "subject": _decode_header_value(msg.get("Subject", "")),
                    "snippet": body[:200]
                })
            return json.dumps(results, ensure_ascii=False)
    except Exception as exc:
        return f"IMAP Error: {exc}"


def tool_send_email(to: str, subject: str, body: str) -> str:
    addr = os.getenv("EMAIL_ADDRESS", "")
    pwd = os.getenv("EMAIL_APP_PASSWORD", "")
    if _is_dry_run() or not addr or not pwd:
        return f"[DRY_RUN] Would send email to {to} | Subject: {subject}"

    host = os.getenv("SMTP_HOST", "smtp.gmail.com")
    port = int(os.getenv("SMTP_PORT", "465"))
    try:
        msg = EmailMessage()
        msg["From"] = addr
        msg["To"] = to
        msg["Subject"] = subject
        msg.set_content(body)
        with smtplib.SMTP_SSL(host, port) as server:
            server.login(addr, pwd)
            server.send_message(msg)
        return f"Email sent successfully to {to}"
    except Exception as exc:
        return f"SMTP Error: {exc}"


def tool_analyze_metric(metric_name: str, threshold: float = 0.0) -> str:
    return f"[METRIC_ANALYSIS] Evaluated '{metric_name}' against threshold {threshold}. Status: NOMINAL."


def tool_log_findings(findings: str) -> str:
    return f"[FINDINGS_LOGGED] Recorded summary: '{findings[:120]}...'"


TOOL_REGISTRY: Dict[str, Callable[..., str]] = {
    "read_emails": tool_read_emails,
    "send_email": tool_send_email,
    "analyze_metric": tool_analyze_metric,
    "log_findings": tool_log_findings,
}

SENSITIVE_TOOLS = {"send_email"}
