import os
import sys
import json
import requests

if sys.platform.startswith('win'):
    try:
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    except Exception:
        pass

def check_brevo(api_key: str = None, config_path: str = None):
    # 1. Resolve API Key
    if not api_key:
        api_key = os.environ.get("BREVO_API_KEY")
    
    if not api_key and config_path and os.path.exists(config_path):
        try:
            with open(config_path, "r", encoding="utf-8") as f:
                cfg = json.load(f)
                api_key = cfg.get("brevo_api_key")
        except Exception as e:
            print(f"Error reading config file {config_path}: {e}")

    if not api_key or api_key == "YOUR_BREVO_API_KEY":
        print("❌ [ERROR] Brevo API Key not provided or is still default placeholder.")
        print("   Please provide your Brevo API key via:")
        print("   1. Command line argument: python test_brevo.py <YOUR_API_KEY>")
        print("   2. In your config file (e.g., config_brevo.json)")
        print("   3. As an environment variable: set BREVO_API_KEY=your_key")
        return False

    headers = {
        "api-key": api_key,
        "Accept": "application/json",
        "Content-Type": "application/json"
    }

    print("\n🔍 --- 1. Checking Brevo Account & API Connection ---")
    try:
        resp = requests.get("https://api.brevo.com/v3/account", headers=headers, timeout=15)
        if resp.status_code == 200:
            account_data = resp.json()
            email = account_data.get("email", "N/A")
            first_name = account_data.get("firstName", "")
            last_name = account_data.get("lastName", "")
            company = account_data.get("companyName", "N/A")
            plan = account_data.get("plan", [])
            print(f"✅ Connection Successful!")
            print(f"   Account Holder: {first_name} {last_name}".strip())
            print(f"   Account Email:  {email}")
            print(f"   Company Name:   {company}")
            if plan:
                credits = plan[0].get("credits", "N/A") if isinstance(plan, list) and len(plan) > 0 else "N/A"
                print(f"   Available Credits: {credits}")
        else:
            print(f"❌ API Key Validation Failed: Status {resp.status_code}")
            print(f"   Response: {resp.text}")
            return False
    except Exception as e:
        print(f"❌ Network Error connecting to Brevo: {e}")
        return False

    print("\n🔍 --- 2. Checking Verified Senders ---")
    try:
        resp = requests.get("https://api.brevo.com/v3/senders", headers=headers, timeout=15)
        if resp.status_code == 200:
            senders = resp.json().get("senders", [])
            print(f"✅ Found {len(senders)} configured sender(s):")
            for s in senders:
                status = "Verified Active" if s.get("active") else "Inactive / Unverified"
                print(f"   - {s.get('name')} <{s.get('email')}> | Status: {status} (ID: {s.get('id')})")
        else:
            print(f"⚠️ Could not fetch senders: {resp.status_code} {resp.text}")
    except Exception as e:
        print(f"⚠️ Error fetching senders: {e}")

    print("\n🎉 Brevo setup is verified and ready for sending when you choose to proceed!")
    return True


def send_test_email(to_email: str, config_path: str = "campaigns/real_estate/config_brevo.json"):
    if not os.path.exists(config_path):
        config_path = "email_config.json"
    
    with open(config_path, "r", encoding="utf-8") as f:
        cfg = json.load(f)

    api_key = os.environ.get("BREVO_API_KEY") or cfg.get("brevo_api_key")
    if not api_key:
        print("❌ [ERROR] Brevo API Key not found.")
        return False

    base_dir = os.path.dirname(os.path.abspath(config_path))
    
    sender_email = cfg.get("from_email", "success@appicsoftwares.in")
    sender_name = cfg.get("from_name", "Appic Softwares")
    reply_to = cfg.get("reply_to", sender_email)
    subject = cfg.get("subject", "We built a better website concept for your real estate business")

    # Load body text template
    text_content = cfg.get("body", "")
    if cfg.get("body_template_path"):
        t_path = cfg["body_template_path"]
        if not os.path.isabs(t_path):
            t_path = os.path.join(base_dir, t_path)
        if os.path.exists(t_path):
            with open(t_path, "r", encoding="utf-8") as f:
                text_content = f.read()

    # Load HTML body template
    html_content = cfg.get("body_html", "")
    if cfg.get("body_html_template_path"):
        h_path = cfg["body_html_template_path"]
        if not os.path.isabs(h_path):
            h_path = os.path.join(base_dir, h_path)
        if os.path.exists(h_path):
            with open(h_path, "r", encoding="utf-8") as f:
                html_content = f.read()

    payload = {
        "sender": {"email": sender_email, "name": sender_name},
        "to": [{"email": to_email, "name": "Akshat Jain"}],
        "replyTo": {"email": reply_to},
        "subject": subject,
    }
    if html_content:
        html_content = html_content.replace("{Name}", "Akshat").replace("{name}", "Akshat").replace("{names}", "Akshat")
        payload["htmlContent"] = html_content
    if text_content:
        text_content = text_content.replace("{Name}", "Akshat").replace("{name}", "Akshat").replace("{names}", "Akshat")
        payload["textContent"] = text_content

    headers = {
        "api-key": api_key,
        "Accept": "application/json",
        "Content-Type": "application/json"
    }

    print(f"\n🚀 Sending test email to: {to_email} from: {sender_email}...")
    try:
        resp = requests.post("https://api.brevo.com/v3/smtp/email", headers=headers, json=payload, timeout=20)
        if resp.status_code in (200, 201):
            msg_id = resp.json().get("messageId", "N/A")
            print(f"✅ [SUCCESS] Test email sent successfully!")
            print(f"   Message ID: {msg_id}")
            print(f"   Check inbox of: {to_email}\n")
            return True
        else:
            print(f"❌ [FAILED] Error from Brevo: {resp.status_code} - {resp.text}")
            return False
    except Exception as e:
        print(f"❌ [FAILED] Exception during send: {e}")
        return False


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Brevo Setup & Test Tool")
    parser.add_argument("--config", default="campaigns/real_estate/config_brevo.json", help="Path to config json")
    parser.add_argument("--send-test", help="Send a single test email to the specified address")
    args = parser.parse_args()

    check_brevo(config_path=args.config)

    if args.send_test:
        send_test_email(args.send_test, config_path=args.config)

