import smtplib
import ssl
import os
import json
from email.message import EmailMessage

CONFIG_PATH = 'campaigns/waste_management/config_followup.json'
TEST_RECIPIENT = 'jainakshat6878@gmail.com'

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
    
    # Load templates
    base_dir = os.path.dirname(os.path.abspath(CONFIG_PATH))
    txt_path = os.path.join(base_dir, cfg['body_template_path'])
    html_path = os.path.join(base_dir, cfg['body_html_template_path'])
    
    with open(txt_path, 'r', encoding='utf-8') as f:
        body_text = f.read()
        
    with open(html_path, 'r', encoding='utf-8') as f:
        body_html = f.read()

    print(f"Preparing test follow-up email...")
    print(f"From: {from_name} <{from_email}>")
    print(f"To: {TEST_RECIPIENT}")
    print(f"Subject: {subject}")
    print(f"SMTP Server: {smtp_host}:{smtp_port}")
    
    msg = EmailMessage()
    msg['Subject'] = subject
    msg['From'] = f"{from_name} <{from_email}>"
    msg['To'] = TEST_RECIPIENT
    msg['Reply-To'] = cfg.get('reply_to', from_email)
    
    msg.set_content(body_text)
    msg.add_alternative(body_html, subtype='html')

    context = ssl.create_default_context()
    try:
        print(f"Connecting to Hostinger SMTP...")
        with smtplib.SMTP_SSL(smtp_host, smtp_port, context=context) as server:
            server.login(smtp_user, smtp_password)
            print("Authenticated successfully. Sending test email...")
            server.send_message(msg)
            print(f"\n[SUCCESS] Test follow-up email sent to {TEST_RECIPIENT}!")
    except Exception as e:
        print(f"\n[ERROR] Failed to send email: {e}")

if __name__ == '__main__':
    send_test()
