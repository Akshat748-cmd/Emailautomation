import smtplib
import ssl
import os
import sys
import json
from email.message import EmailMessage

if sys.platform.startswith('win'):
    try:
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    except Exception:
        pass

CONFIG_PATH = 'campaigns/real_estate/config_brevo.json'
TO_EMAIL = 'jainakshat6878@gmail.com'
TEST_NAME = 'Akshat'

def send_test_brevo_smtp():
    with open(CONFIG_PATH, 'r', encoding='utf-8') as f:
        cfg = json.load(f)

    smtp_host = "smtp-relay.brevo.com"
    smtp_port = 587
    smtp_user = cfg.get("brevo_smtp_user", "ac53r2001@smtp-brevo.com")
    smtp_password = cfg.get("brevo_smtp_password")
    from_email = cfg.get("from_email")
    from_name = cfg.get("from_name", "Shubham")
    subject = cfg.get("subject")
    reply_to = cfg.get("reply_to", from_email)

    base_dir = os.path.dirname(os.path.abspath(CONFIG_PATH))

    # Load plain text
    txt_path = os.path.join(base_dir, cfg['body_template_path'])
    with open(txt_path, 'r', encoding='utf-8') as f:
        body_text = f.read()
    body_text = body_text.replace('{Name}', TEST_NAME).replace('{name}', TEST_NAME)

    # Load HTML
    html_path_key = cfg.get('body_html_template_path', '')
    body_html = None
    if html_path_key:
        html_path = os.path.join(base_dir, html_path_key)
        if os.path.exists(html_path):
            with open(html_path, 'r', encoding='utf-8') as f:
                body_html = f.read()
            body_html = body_html.replace('{Name}', TEST_NAME).replace('{name}', TEST_NAME)

    print(f"\n--- Brevo SMTP Relay Test ---")
    print(f"From:    {from_name} <{from_email}>")
    print(f"To:      {TO_EMAIL}")
    print(f"Subject: {subject}")
    print(f"SMTP:    {smtp_host}:{smtp_port} (STARTTLS)")

    msg = EmailMessage()
    msg['Subject'] = subject
    msg['From'] = f"{from_name} <{from_email}>"
    msg['To'] = TO_EMAIL
    msg['Reply-To'] = reply_to
    msg.set_content(body_text)
    if body_html:
        msg.add_alternative(body_html, subtype='html')

    context = ssl.create_default_context()
    try:
        print(f"\nConnecting to Brevo SMTP relay...")
        with smtplib.SMTP(smtp_host, smtp_port) as server:
            server.ehlo()
            server.starttls(context=context)
            server.ehlo()
            server.login(smtp_user, smtp_password)
            print(f"Authenticated as: {smtp_user}")
            server.send_message(msg)
            print(f"\n[SUCCESS] Email sent via Brevo SMTP relay to {TO_EMAIL}!")
            print(f"--> Check inbox now!\n")
    except Exception as e:
        print(f"\n[FAILED] {e}\n")

if __name__ == '__main__':
    send_test_brevo_smtp()
