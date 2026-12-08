import smtplib
import ssl
import os
import sys
import json

if sys.platform.startswith('win'):
    try:
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    except Exception:
        pass
from email.message import EmailMessage

CONFIG_PATH = 'campaigns/real_estate/config.json'
TO_EMAIL = 'jainakshat6878@gmail.com'
TEST_NAME = 'Akshat'

def send_test():
    with open(CONFIG_PATH, 'r', encoding='utf-8') as f:
        cfg = json.load(f)

    smtp_host = cfg['smtp_host']
    smtp_port = cfg['smtp_port']
    smtp_user = cfg['smtp_user']
    smtp_password = cfg['smtp_password']
    from_email = cfg['from_email']
    from_name = cfg['from_name']
    subject = cfg['subject']

    base_dir = os.path.dirname(os.path.abspath(CONFIG_PATH))

    # Load plain text template
    txt_path = os.path.join(base_dir, cfg['body_template_path'])
    with open(txt_path, 'r', encoding='utf-8') as f:
        body_text = f.read()
    body_text = body_text.replace('{Name}', TEST_NAME).replace('{name}', TEST_NAME)

    # Load HTML template
    html_path = os.path.join(base_dir, cfg['body_html_template_path'])
    body_html = None
    if html_path and os.path.exists(html_path):
        with open(html_path, 'r', encoding='utf-8') as f:
            body_html = f.read()
        body_html = body_html.replace('{Name}', TEST_NAME).replace('{name}', TEST_NAME)

    print(f"\n--- Hostinger Real Estate Test Email ---")
    print(f"From:    {from_name} <{from_email}>")
    print(f"To:      {TO_EMAIL}")
    print(f"Subject: {subject}")
    print(f"SMTP:    {smtp_host}:{smtp_port}")

    msg = EmailMessage()
    msg['Subject'] = subject
    msg['From'] = f"{from_name} <{from_email}>"
    msg['To'] = TO_EMAIL
    msg['Reply-To'] = cfg.get('reply_to', from_email)
    msg.set_content(body_text)
    if body_html:
        msg.add_alternative(body_html, subtype='html')

    context = ssl.create_default_context()
    try:
        print(f"\nConnecting to Hostinger SMTP...")
        with smtplib.SMTP_SSL(smtp_host, smtp_port, context=context) as server:
            server.ehlo()
            server.login(smtp_user, smtp_password)
            print("Authenticated. Sending...")
            server.send_message(msg)
            print(f"\n[SUCCESS] Email sent to {TO_EMAIL} via Hostinger!")
            print(f"--> Now check inbox vs promotions tab.\n")
    except Exception as e:
        print(f"\n[FAILED] {e}\n")

if __name__ == '__main__':
    send_test()
