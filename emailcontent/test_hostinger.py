import smtplib
import ssl
import sys
from email.message import EmailMessage

# ==========================================
# 1. HOSTINGER SMTP CONFIGURATION
# ==========================================
SMTP_HOST = "smtp.hostinger.com"
SMTP_PORT = 465
FROM_EMAIL = "success@appicsoftwares.in"
FROM_NAME = "Shubham"

# Enter your Hostinger email password below (or pass as command line arg):
# e.g.: python test_hostinger.py your_password your_personal_email@gmail.com
EMAIL_PASSWORD = sys.argv[1] if len(sys.argv) > 1 else "YOUR_HOSTINGER_PASSWORD_HERE"
TO_EMAIL = sys.argv[2] if len(sys.argv) > 2 else "YOUR_PERSONAL_EMAIL_HERE"

def test_send():
    if "YOUR_HOSTINGER_PASSWORD_HERE" in EMAIL_PASSWORD:
        print("\n[!] Please open test_hostinger.py and replace YOUR_HOSTINGER_PASSWORD_HERE with your password")
        print("    OR run: python test_hostinger.py <hostinger_password> <your_email@gmail.com>\n")
        return

    if "YOUR_PERSONAL_EMAIL_HERE" in TO_EMAIL:
        print("\n[!] Please specify recipient email:")
        print("    Run: python test_hostinger.py <hostinger_password> <your_email@gmail.com>\n")
        return

    print(f"\n1. Preparing test email from {FROM_EMAIL} to {TO_EMAIL}...")
    
    msg = EmailMessage()
    msg["Subject"] = "Quick test from Hostinger (Direct Inbox Test)"
    msg["From"] = f"{FROM_NAME} <{FROM_EMAIL}>"
    msg["To"] = TO_EMAIL
    
    msg.set_content(f"""Hi,

This is a test email sent directly through Hostinger business SMTP ({FROM_EMAIL}).

If you see this in your Primary inbox, the connection and deliverability are working perfectly!

Best regards,
{FROM_NAME}
Appic Softwares""")

    print(f"2. Connecting to {SMTP_HOST}:{SMTP_PORT} via SSL...")
    context = ssl.create_default_context()
    
    try:
        with smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, context=context) as server:
            server.ehlo()
            print("3. Logging in with credentials...")
            server.login(FROM_EMAIL, EMAIL_PASSWORD)
            print("4. Sending message...")
            server.send_message(msg)
            print("\n[SUCCESS] Test email sent successfully!")
            print(f"--> Check {TO_EMAIL} now to confirm it arrived in the Primary Inbox.\n")
    except Exception as e:
        print(f"\n[FAILED] Error sending email: {e}\n")

if __name__ == "__main__":
    test_send()
