import smtplib
import ssl
import os
import sys
import json
import argparse
from email.message import EmailMessage

if sys.platform.startswith('win'):
    try:
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    except Exception:
        pass

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(SCRIPT_DIR, "campaigns", "fitness_gyms", "config.json")
DEFAULT_TO_EMAIL = "jainakshat6878@gmail.com"
TEST_NAME = "Anytime Fitness Melbourne"


def send_test_email(to_email: str = DEFAULT_TO_EMAIL, provider: str = "hostinger"):
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        cfg = json.load(f)

    base_dir = os.path.dirname(CONFIG_PATH)

    # Load templates
    txt_path = os.path.join(base_dir, cfg.get("body_template_path", "fitness_gyms.txt"))
    with open(txt_path, "r", encoding="utf-8") as f:
        body_text = f.read()
    body_text = (
        body_text.replace("{gym_name}", TEST_NAME)
        .replace("{names}", TEST_NAME)
        .replace("{Name}", TEST_NAME)
        .replace("{name}", TEST_NAME)
        .replace("{first_name}", "there")
    )

    html_path = os.path.join(base_dir, cfg.get("body_html_template_path", "fitness_gyms.html"))
    body_html = None
    if os.path.exists(html_path):
        with open(html_path, "r", encoding="utf-8") as f:
            body_html = f.read()
        body_html = (
            body_html.replace("{gym_name}", TEST_NAME)
            .replace("{names}", TEST_NAME)
            .replace("{Name}", TEST_NAME)
            .replace("{name}", TEST_NAME)
            .replace("{first_name}", "there")
        )

    subject = (
        cfg.get("subject", "quick question about {gym_name}")
        .replace("{gym_name}", TEST_NAME)
        .replace("{names}", TEST_NAME)
        .replace("{Name}", TEST_NAME)
    )
    from_email = cfg.get("from_email", "success@appicsoftwares.in")
    from_name = cfg.get("from_name", "Shubham")
    reply_to = cfg.get("reply_to", from_email)

    import email.utils
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = f"{from_name} <{from_email}>"
    msg["To"] = to_email
    msg["Reply-To"] = reply_to
    msg["Date"] = email.utils.formatdate(localtime=True)
    msg["Message-ID"] = email.utils.make_msgid(domain="appicsoftwares.in")
    msg.set_content(body_text)
    if body_html:
        msg.add_alternative(body_html, subtype="html")

    print("\n" + "=" * 65)
    print("  TEST EMAIL: GYM & FITNESS CLUBS CAMPAIGN")
    print("=" * 65)
    print(f"Provider: {provider.upper()}")
    print(f"From:     {from_name} <{from_email}>")
    print(f"To:       {to_email}")
    print(f"Subject:  {subject}")

    if provider.lower() == "hostinger":
        smtp_host = cfg.get("smtp_host", "smtp.hostinger.com")
        smtp_port = cfg.get("smtp_port", 465)
        smtp_user = cfg.get("smtp_user", "success@appicsoftwares.in")
        smtp_pass = os.environ.get("SMTP_PASSWORD") or cfg.get("smtp_password")
        if not smtp_pass:
            print("\n[FAILED] No SMTP password found (set SMTP_PASSWORD or configure smtp_password in config.json)\n")
            return

        print(f"Connecting to Hostinger SMTP ({smtp_host}:{smtp_port})...")
        context = ssl.create_default_context()
        try:
            with smtplib.SMTP_SSL(smtp_host, smtp_port, context=context) as server:
                server.ehlo()
                server.login(smtp_user, smtp_pass)
                server.send_message(msg)
                print(f"\n[SUCCESS] Test email sent via Hostinger to {to_email}!")
                print("--> Please check inbox / spam folder.\n")
        except Exception as e:
            print(f"\n[FAILED] Error sending via Hostinger: {e}\n")

    elif provider.lower() == "brevo":
        brevo_api_key = os.environ.get("BREVO_API_KEY") or cfg.get("brevo_api_key")
        if brevo_api_key:
            print("Sending via Brevo API...")
            import requests
            headers = {
                "api-key": brevo_api_key,
                "Content-Type": "application/json",
                "Accept": "application/json"
            }
            payload = {
                "sender": {"name": from_name, "email": from_email},
                "to": [{"email": to_email}],
                "replyTo": {"email": reply_to},
                "subject": subject,
                "textContent": body_text
            }
            if body_html:
                payload["htmlContent"] = body_html

            try:
                resp = requests.post("https://api.brevo.com/v3/smtp/email", headers=headers, json=payload, timeout=20)
                if resp.status_code in (200, 201):
                    msg_id = resp.json().get("messageId", "")
                    print(f"\n[SUCCESS] Test email sent via Brevo API to {to_email}! Message ID: {msg_id}")
                    print("--> Please check inbox / promotions folder.\n")
                else:
                    print(f"\n[FAILED] Brevo API Error ({resp.status_code}): {resp.text}\n")
            except Exception as e:
                print(f"\n[FAILED] Brevo network error: {e}\n")
        else:
            print("[FAILED] No Brevo API key found in config.json")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Send test email for Fitness Gyms campaign")
    parser.add_argument("--to", default=DEFAULT_TO_EMAIL, help="Recipient email address")
    parser.add_argument("--provider", choices=["hostinger", "brevo"], default="hostinger", help="Email provider")
    args = parser.parse_args()

    send_test_email(to_email=args.to, provider=args.provider)
