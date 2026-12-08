import sys
import os
import json
import time
import argparse
import smtplib
import ssl
from email.message import EmailMessage
from typing import List

import pandas as pd
import requests
import re

# Configure stdout and stderr to handle UTF-8 printing safely on Windows
if sys.platform.startswith('win'):
    try:
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    except Exception:
        pass

DEFAULT_CONFIG = "email_config.json"
DEFAULT_STATE = "email_state.json"


def resolve_path(base_dir: str, target_path: str) -> str:
    if not target_path or os.path.isabs(target_path):
        return target_path
    candidate = os.path.join(base_dir, target_path)
    if os.path.exists(candidate) or base_dir:
        return candidate
    return target_path


def load_config(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        cfg = json.load(f)
    base_dir = os.path.dirname(os.path.abspath(path))
    for key in ["body_template_path", "body_html_template_path", "excel_path", "sent_log_path", "state_path"]:
        if cfg.get(key):
            cfg[key] = resolve_path(base_dir, cfg[key])
    if cfg.get("attachments"):
        cfg["attachments"] = [resolve_path(base_dir, a) for a in cfg["attachments"]]
    return cfg


def save_state(path: str, state: dict):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2)


def load_sent_emails(path: str) -> set:
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            emails = set()
            for line in f:
                line = line.strip()
                if not line:
                    continue
                match = re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", line)
                if match:
                    emails.add(match.group(0).lower().strip('%_+-'))
                else:
                    emails.add(line.lower())
            return emails
    return set()


def log_sent_email_address(path: str, email: str):
    if not path:
        return
    try:
        timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
        with open(path, "a", encoding="utf-8") as f:
            f.write(f"{timestamp} | {email.lower().strip()}\n")
    except Exception as e:
        print(f"Error logging sent email: {e}")


def chunk_list(lst: List[str], size: int) -> List[List[str]]:
    return [lst[i : i + size] for i in range(0, len(lst), size)]


def load_template_text(path: str) -> str:
    if path and os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return f.read()
    return ""


def normalize_template(template: str) -> str:
    """Normalize template text: line endings, quotes, repeated blank lines, and trailing spaces."""
    if not template:
        return ""
    # normalize line endings
    t = template.replace('\r\n', '\n').replace('\r', '\n')
    # replace non-breaking spaces and curly quotes
    t = t.replace('\u00a0', ' ')
    t = t.replace('“', '"').replace('”', '"').replace('‘', "'").replace('’', "'")
    # strip trailing spaces on each line
    lines = [ln.rstrip() for ln in t.split('\n')]

    # remove consecutive duplicate lines and collapse multiple blank lines into one
    out_lines = []
    prev_blank = False
    prev_line = None
    for ln in lines:
        if ln == prev_line:
            continue
        is_blank = (ln.strip() == "")
        if is_blank and prev_blank:
            prev_line = ln
            continue
        out_lines.append(ln)
        prev_blank = is_blank
        prev_line = ln

    # trim leading/trailing blank lines
    while out_lines and out_lines[0].strip() == "":
        out_lines.pop(0)
    while out_lines and out_lines[-1].strip() == "":
        out_lines.pop()

    return "\n".join(out_lines)


def format_template(template: str, row: dict = None) -> str:
    if not template:
        return ""
    if not row or not isinstance(row, dict):
        return template

    company_value = row.get("name") or row.get("Company") or row.get("company") or ""
    template_text = template.replace("[Company Name]", str(company_value))
    template_text = template_text.replace("[Company]", str(company_value))
    template_text = template_text.replace("{Company}", str(company_value))

    # Build a clean substitution dict: empty/nan/missing all become ""
    safe_row = {}
    for k, v in row.items():
        if v is None or str(v).strip() == "" or str(v).lower() == "nan":
            safe_row[k] = ""
        else:
            safe_row[k] = v

    # Support gym_name, names, and name aliases
    gym_val = safe_row.get("gym_name") or safe_row.get("names") or safe_row.get("name") or safe_row.get("company") or company_value or ""
    if gym_val:
        safe_row["gym_name"] = gym_val
        safe_row["names"] = safe_row.get("names") or gym_val
        safe_row["name"] = safe_row.get("name") or gym_val

    # Support first_name if available in row, or extract from personal email prefix if sensible
    if not safe_row.get("first_name"):
        email = safe_row.get("email", "")
        if email and "@" in str(email):
            prefix = str(email).split("@")[0].split(".")[0].split("_")[0].strip()
            generic_words = {
                "info", "admin", "contact", "hello", "support", "office", "sales",
                "team", "enquiries", "enquiry", "frontdesk", "gym", "fitness",
                "reception", "help", "service", "mail", "general", "manager",
                "booking", "bookings", "membership", "memberships", "hi", "hey"
            }
            if prefix.isalpha() and 2 <= len(prefix) <= 15 and prefix.lower() not in generic_words:
                safe_row["first_name"] = prefix.capitalize()

    class SafeDict(dict):
        def __missing__(self, key):
            return ""

    try:
        template_text = template_text.format_map(SafeDict(safe_row))
    except Exception:
        pass

    # Remove any leftover placeholders (e.g. if key was totally absent)
    template_text = re.sub(r'\{[A-Za-z_][A-Za-z0-9_ ]*\}', '', template_text)

    # Fix dangling punctuation: 'Hey ,' -> 'Hey,'
    template_text = re.sub(r'(?<=[A-Za-z])\s+,', ',', template_text)
    template_text = re.sub(r'\s{2,}', ' ', template_text)

    # normalize whitespace/quotes and remove duplicate blank lines
    return normalize_template(template_text)


def get_company_label(row: dict) -> str:
    if not row or not isinstance(row, dict):
        return ""
    company_value = row.get("name") or row.get("Company") or row.get("company") or ""
    return str(company_value).strip()


def log_email_detail(to_email: str, company: str, subject: str, body: str, status: str = "processing"):
    body_preview = body[:100].replace("\n", " ")[:100]
    print(f"\n[{status.upper()}]")
    print(f"  Email:   {to_email}")
    print(f"  Company: {company}")
    print(f"  Subject: {subject}")
    print(f"  Body:    {body_preview}...")


def get_body_text(cfg: dict) -> str:
    template_path = cfg.get("body_template_path")
    if template_path:
        body_text = load_template_text(template_path)
        if body_text:
            return normalize_template(body_text)
    return cfg.get("body", "")


def get_html_body_text(cfg: dict) -> str:
    template_path = cfg.get("body_html_template_path")
    if template_path:
        html_text = load_template_text(template_path)
        if html_text:
            return normalize_template(html_text)
    return cfg.get("body_html")


def build_message(cfg: dict, to_email: str, row: dict = None) -> EmailMessage:
    msg = EmailMessage()
    sender = cfg.get("from_email")
    sender_name = cfg.get("from_name")
    if sender_name:
        msg["From"] = f"{sender_name} <{sender}>"
    else:
        msg["From"] = sender

    msg["To"] = to_email

    reply_to = cfg.get("reply_to")
    if reply_to:
        msg["Reply-To"] = reply_to

    import email.utils
    domain = sender.split("@")[-1] if sender and "@" in sender else "appicsoftwares.in"
    msg["Message-ID"] = email.utils.make_msgid(domain=domain)
    msg["Date"] = email.utils.formatdate(localtime=True)

    subject_template = cfg.get("subject", "")
    body_template = get_body_text(cfg) or cfg.get("body", "")
    html_template = get_html_body_text(cfg) or cfg.get("body_html", "")

    subject = format_template(subject_template, row)
    body = format_template(body_template, row)

    msg["Subject"] = subject
    msg.set_content(body)

    if html_template:
        html = format_template(html_template, row)
        msg.add_alternative(html, subtype="html")

    for attach in cfg.get("attachments", []) or []:
        if not os.path.exists(attach):
            continue
        with open(attach, "rb") as af:
            data = af.read()
        import mimetypes

        ctype, encoding = mimetypes.guess_type(attach)
        if ctype is None:
            maintype, subtype = ("application", "octet-stream")
        else:
            maintype, subtype = ctype.split("/", 1)
        msg.add_attachment(data, maintype=maintype, subtype=subtype, filename=os.path.basename(attach))

    return msg


def create_smtp_client(cfg: dict):
    smtp_host = cfg.get("smtp_host")
    smtp_port = cfg.get("smtp_port", 587)
    username = cfg.get("smtp_user")
    password = os.environ.get("SMTP_PASSWORD") or cfg.get("smtp_password")
    use_ssl = cfg.get("use_ssl", False)
    use_starttls = cfg.get("use_starttls", True) and not use_ssl

    if use_ssl:
        context = ssl.create_default_context()
        server = smtplib.SMTP_SSL(smtp_host, smtp_port, context=context)
    else:
        server = smtplib.SMTP(smtp_host, smtp_port)

    server.ehlo()
    if use_starttls:
        context = ssl.create_default_context()
        server.starttls(context=context)
        server.ehlo()
    if username:
        server.login(username, password or "")
    return server


def send_batch(cfg: dict, recipients: List[dict], dry_run: bool = False, on_success_callback = None, state: dict = None, state_path: str = None):
    smtp_delay = int(cfg.get("smtp_delay_seconds", cfg.get("delay_seconds", 60)))
    brevo_delay = int(cfg.get("brevo_delay_seconds", 60))
    subject_template = cfg.get("subject", "")
    body_template = get_body_text(cfg) or cfg.get("body", "")
    html_template = get_html_body_text(cfg) or cfg.get("body_html", "")

    mode = str(cfg.get("mode", "hybrid")).lower()
    smtp_limit = int(cfg.get("smtp_limit", 100))
    brevo_limit = int(cfg.get("brevo_limit", 300))
    total_daily_limit = smtp_limit + brevo_limit

    brevo_api_key = os.environ.get("BREVO_API_KEY") or cfg.get("brevo_api_key")
    has_brevo = bool(brevo_api_key and brevo_api_key != "YOUR_BREVO_API_KEY")
    has_smtp = bool(cfg.get("smtp_host") and (cfg.get("smtp_password") or os.environ.get("SMTP_PASSWORD")))

    today = time.strftime("%Y-%m-%d")
    if state is not None:
        if state.get("daily_stats_date") != today and state.get("smtp_sent_date") != today:
            state["daily_stats_date"] = today
            state["smtp_sent_date"] = today
            state["smtp_sent_today"] = 0
            state["brevo_sent_today"] = 0
        smtp_sent_today = int(state.get("smtp_sent_today", 0))
        brevo_sent_today = int(state.get("brevo_sent_today", 0))
    else:
        smtp_sent_today = 0
        brevo_sent_today = 0

    if dry_run:
        print(f"\n=== DRY RUN (400 Daily Routing: 100 Hostinger + 300 Brevo) ===")
        print(f"Daily Caps  : Hostinger: {smtp_limit} (Used today: {smtp_sent_today}) | Brevo: {brevo_limit} (Used today: {brevo_sent_today})")
        print(f"Total Quota : {total_daily_limit} emails/day (Total remaining today: {max(0, smtp_limit - smtp_sent_today) + max(0, brevo_limit - brevo_sent_today)})")
        print(f"Batch Size  : {len(recipients)} recipients in this run\n")

        sim_smtp = smtp_sent_today
        sim_brevo = brevo_sent_today
        for idx, r in enumerate(recipients):
            to_email = r.get("email")
            if not to_email:
                continue
            company_label = get_company_label(r)
            subject = format_template(subject_template, r)
            body = format_template(body_template, r)

            if mode == "brevo_only" or (mode != "smtp_only" and sim_smtp >= smtp_limit):
                if sim_brevo < brevo_limit:
                    sim_brevo += 1
                    provider_tag = f"dry-run (Brevo API #{sim_brevo}/{brevo_limit})"
                else:
                    provider_tag = f"dry-run (DAILY QUOTA REACHED - SKIP)"
            else:
                sim_smtp += 1
                provider_tag = f"dry-run (Hostinger SMTP #{sim_smtp}/{smtp_limit})"

            log_email_detail(to_email, company_label, subject, body, provider_tag)
        print(f"\n✓ Dry run complete. {len(recipients)} emails simulated.")
        return

    # Brevo setup — prefer SMTP relay (inbox-friendly) over API (promo tab)
    brevo_smtp_host = "smtp-relay.brevo.com"
    brevo_smtp_port = 587
    brevo_smtp_user = cfg.get("brevo_smtp_user") or cfg.get("from_email", "")
    brevo_smtp_password = cfg.get("brevo_smtp_password") or ""
    use_brevo_smtp = bool(brevo_smtp_password)  # use SMTP relay if password is set

    brevo_session = requests.Session() if has_brevo else None
    brevo_endpoint = "https://api.brevo.com/v3/smtp/email"
    brevo_headers = {
        "api-key": brevo_api_key or "",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    brevo_sender = {"email": cfg.get("from_email")}
    if cfg.get("from_name"):
        brevo_sender["name"] = cfg.get("from_name")

    smtp_failed_permanently = False

    for idx, r in enumerate(recipients):
        to_email = r.get("email")
        if not to_email:
            continue

        company_label = get_company_label(r)
        subject = format_template(subject_template, r)
        text_content = format_template(body_template, r)
        html_content = format_template(html_template, r) if html_template else None

        # Check provider availability
        use_brevo_for_this = False
        if mode == "brevo_only":
            use_brevo_for_this = True
        elif not has_smtp:
            use_brevo_for_this = True
        elif smtp_sent_today >= smtp_limit or smtp_failed_permanently:
            use_brevo_for_this = True

        # Check if Brevo is also exhausted
        if use_brevo_for_this:
            if not has_brevo:
                print(f"⚠️ Hostinger SMTP limit reached and Brevo API is not configured.")
                break
            if brevo_sent_today >= brevo_limit:
                print(f"\n🛑 [DAILY LIMIT REACHED] Sent maximum {smtp_sent_today} via Hostinger and {brevo_sent_today} via Brevo ({smtp_sent_today + brevo_sent_today}/{total_daily_limit} today).")
                print(f"   Batch paused. Remaining emails will resume tomorrow.")
                break

        sent_successfully = False

        if not use_brevo_for_this:
            # Send via Hostinger SMTP
            log_email_detail(to_email, company_label, subject, text_content, f"sending (Hostinger SMTP #{smtp_sent_today + 1}/{smtp_limit})")
            msg = build_message(cfg, to_email, row=r)
            server = None
            try:
                server = create_smtp_client(cfg)
                server.send_message(msg)
                print(f"  Status:  SENT via Hostinger [OK]")
                log_sent_email_address(cfg.get("sent_log_path", "sent_emails.txt"), to_email)
                smtp_sent_today += 1
                if state is not None:
                    state["smtp_sent_today"] = smtp_sent_today
                    state["smtp_sent_date"] = today
                    state["daily_stats_date"] = today
                    if state_path:
                        save_state(state_path, state)
                if on_success_callback:
                    on_success_callback(to_email)
                sent_successfully = True
            except Exception as e:
                err_str = str(e)
                print(f"  Status:  Hostinger FAILED - {err_str}")
                # Check if it's a recipient-specific error (invalid email address syntax or non-existent mailbox)
                is_recipient_error = any(code in err_str for code in ["501", "550", "553", "5.1.3", "Bad recipient", "Invalid recipient", "syntax", "Recipient rejected"])
                if is_recipient_error:
                    print(f"  ⚠️ Skipping bad recipient email address: {to_email}")
                    log_sent_email_address(cfg.get("sent_log_path", "sent_emails.txt"), to_email)
                    if on_success_callback:
                        on_success_callback(to_email)
                else:
                    if has_brevo and brevo_sent_today < brevo_limit:
                        print(f"  ⚠️ [AUTO-FAILOVER] Server issue. Switching to Brevo API for {to_email} and remaining emails...")
                        smtp_failed_permanently = True
                        use_brevo_for_this = True
                    else:
                        print(f"  ❌ No fallback provider available.")
            finally:
                if server:
                    try:
                        server.quit()
                    except Exception:
                        pass

        if use_brevo_for_this and not sent_successfully:
            if use_brevo_smtp:
                # --- Send via Brevo SMTP Relay (inbox-friendly, no promo headers) ---
                reason = f"Hostinger daily limit ({smtp_limit}) reached" if smtp_sent_today >= smtp_limit else "Hostinger failover"
                log_email_detail(to_email, company_label, subject, text_content, f"sending (Brevo SMTP relay #{brevo_sent_today + 1}/{brevo_limit} - {reason})")
                try:
                    msg = build_message(cfg, to_email, row=r)
                    context = ssl.create_default_context()
                    with smtplib.SMTP(brevo_smtp_host, brevo_smtp_port) as brevo_server:
                        brevo_server.ehlo()
                        brevo_server.starttls(context=context)
                        brevo_server.ehlo()
                        brevo_server.login(brevo_smtp_user, brevo_smtp_password)
                        brevo_server.send_message(msg)
                    print(f"  Status:  SENT via Brevo SMTP relay [OK]")
                    log_sent_email_address(cfg.get("sent_log_path", "sent_emails.txt"), to_email)
                    brevo_sent_today += 1
                    if state is not None:
                        state["brevo_sent_today"] = brevo_sent_today
                        state["daily_stats_date"] = today
                        if state_path:
                            save_state(state_path, state)
                    if on_success_callback:
                        on_success_callback(to_email)
                    sent_successfully = True
                except Exception as e:
                    print(f"  Status:  Brevo SMTP relay FAILED - {e}")
            else:
                # --- Send via Brevo API (fallback — may land in promotions) ---
                reason = f"Hostinger daily limit ({smtp_limit}) reached" if smtp_sent_today >= smtp_limit else "Hostinger failover"
                log_email_detail(to_email, company_label, subject, text_content, f"sending (Brevo API #{brevo_sent_today + 1}/{brevo_limit} - {reason})")

                payload = {
                    "sender": brevo_sender,
                    "to": [{"email": to_email}],
                    "subject": subject,
                }
                reply_to = cfg.get("reply_to")
                if reply_to:
                    payload["replyTo"] = {"email": reply_to}
                if html_content:
                    payload["htmlContent"] = html_content
                if text_content:
                    payload["textContent"] = text_content

                if cfg.get("attachments"):
                    attachment_list = []
                    import base64
                    for attach in cfg.get("attachments", []):
                        if os.path.exists(attach):
                            with open(attach, "rb") as af:
                                b64_content = base64.b64encode(af.read()).decode("utf-8")
                            attachment_list.append({
                                "name": os.path.basename(attach),
                                "content": b64_content
                            })
                    if attachment_list:
                        payload["attachment"] = attachment_list

                try:
                    resp = brevo_session.post(brevo_endpoint, headers=brevo_headers, json=payload, timeout=30)
                    if resp.status_code in (200, 201):
                        msg_id = ""
                        try:
                            msg_id = resp.json().get("messageId", "")
                        except Exception:
                            pass
                        print(f"  Status:  SENT via Brevo API [OK] {msg_id}")
                        log_sent_email_address(cfg.get("sent_log_path", "sent_emails.txt"), to_email)
                        brevo_sent_today += 1
                        if state is not None:
                            state["brevo_sent_today"] = brevo_sent_today
                            state["daily_stats_date"] = today
                            if state_path:
                                save_state(state_path, state)
                        if on_success_callback:
                            on_success_callback(to_email)
                        sent_successfully = True
                    else:
                        print(f"  Status:  Brevo API FAILED - {resp.status_code} {resp.text}")
                except Exception as e:
                    print(f"  Status:  Brevo API FAILED - {e}")

        # Delay between emails
        if idx < len(recipients) - 1:
            applied_delay = brevo_delay if use_brevo_for_this else smtp_delay
            time.sleep(applied_delay)



def load_recipients_from_excel(path: str, email_col: str, extra_cols: list = None) -> List[dict]:
    if path.endswith(".json"):
        df = pd.read_json(path)
    else:
        df = pd.read_excel(path, engine="openpyxl")
    if extra_cols is None:
        extra_cols = []

    def extract_emails(value: object) -> List[str]:
        if pd.isna(value):
            return []
        import urllib.parse
        s = urllib.parse.unquote(str(value))
        # simple email regex to capture multiple addresses in one cell
        raw_emails = re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", s)
        clean_list = []
        for e in raw_emails:
            e_clean = e.strip().strip('%_+-')
            if "@" in e_clean:
                user_p, domain_p = e_clean.split("@", 1)
                domain_p = re.sub(r"\.{2,}", ".", domain_p)  # fix ..com to .com
                e_clean = f"{user_p}@{domain_p}"
            if re.match(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$", e_clean) and not e_clean.endswith("."):
                junk_domains = {"example.com", "mysite.com", "domain.com", "yourdomain.com", "sentry.io", "wixpress.com", "schema.org", "email.com"}
                domain = e_clean.split("@", 1)[1].lower() if "@" in e_clean else ""
                if domain not in junk_domains and not any(domain.endswith("." + jd) for jd in junk_domains):
                    clean_list.append(e_clean)
        return clean_list

    result: List[dict] = []
    for _, row in df.iterrows():
        emails = extract_emails(row.get(email_col))
        if not emails:
            continue

        # convert row to dict and normalize keys (keep original and lowercase aliases)
        row_dict = row.to_dict()
        normalized = {}
        for k, v in row_dict.items():
            # convert NaN to empty string
            if pd.isna(v):
                v2 = ""
            else:
                v2 = v
            normalized[k] = v2
            normalized[str(k).lower()] = v2

        for em in emails:
            entry = dict(normalized)
            entry["email"] = em
            result.append(entry)

    # deduplicate by email preserving first-seen order
    seen = set()
    out: List[dict] = []
    for r in result:
        e = r["email"].lower()
        if e in seen:
            continue
        seen.add(e)
        out.append(r)
    return out


def main():
    parser = argparse.ArgumentParser(description="Send daily email batches from Excel list")
    parser.add_argument("--config", default=DEFAULT_CONFIG, help="Path to JSON config file")
    parser.add_argument("--state", default=DEFAULT_STATE, help="Path to state file")
    parser.add_argument("--dry-run", action="store_true", help="Do not actually send emails")
    parser.add_argument("--recipient", help="Send only to this email address, overriding the Excel recipient selection")
    parser.add_argument("--batch-size", type=int, help="Number of recipients to send when no explicit count is provided")
    parser.add_argument("--count", type=int, help="Send exactly this many recipients starting after the last sent index")
    parser.add_argument("--start-index", type=int, help="Start at this absolute recipient index (0-based)")
    parser.add_argument("--delay", type=int, help="Delay in seconds between emails")
    args = parser.parse_args()

    cfg = load_config(args.config)
    if args.delay is not None:
        cfg["delay_seconds"] = args.delay
    cfg["body"] = get_body_text(cfg)
    cfg["body_html"] = get_html_body_text(cfg)
    excel = cfg.get("excel_path")
    email_col = cfg.get("email_column", "email")
    extra_cols = cfg.get("extra_columns", [])
    batch_size = args.batch_size or cfg.get("batch_size", 280)

    recipients = []
    if excel and os.path.exists(excel):
        recipients = load_recipients_from_excel(excel, email_col, extra_cols)
    elif not args.recipient:
        print(f"Excel file not found at: {excel}")
        return

    state_path = cfg.get("state_path") or args.state

    if os.path.exists(state_path):
        with open(state_path, "r", encoding="utf-8") as f:
            state = json.load(f)
    else:
        state = {}

    if args.recipient:
        recipient_email = args.recipient.strip()
        matching = [r for r in recipients if str(r.get("email", "")).strip().lower() == recipient_email.lower()]
        if matching:
            recipients = matching
        else:
            # Don't copy first row data - use blank row so name placeholders fall back cleanly
            template_row = {"email": recipient_email}
            recipients = [template_row]

        print(f"Override recipient: {recipient_email}")
        send_batch(cfg, recipients, dry_run=args.dry_run, state=state, state_path=state_path)
        if not args.dry_run:
            state["last_sent_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
            save_state(state_path, state)
            print("Override recipient processed and state updated.")
        else:
            print("Dry run complete. State was not updated.")
        return

    # Load sent emails list and filter recipients
    sent_log_path = cfg.get("sent_log_path", "sent_emails.txt")
    sent_set = load_sent_emails(sent_log_path)
    
    total_loaded = len(recipients)
    recipients = [r for r in recipients if r["email"].lower() not in sent_set]
    print(f"Total recipients loaded: {total_loaded} ({len(recipients)} remaining unsent)")

    # Slicing from index 0 since we dynamically filter out already sent emails
    start_index = 0
    if args.start_index is not None:
        start_index = args.start_index

    if args.count is not None:
        count = args.count
    else:
        count = batch_size

    end_index = min(start_index + count, len(recipients))
    current_recipients = recipients[start_index:end_index]
    
    # next_index will reflect the total sent count across runs
    next_index = len(sent_set) + len(current_recipients)

    sent_count = 0
    def on_email_success(email):
        nonlocal sent_count
        sent_count += 1
        if not args.dry_run:
            current_next_index = len(sent_set) + sent_count
            state["last_sent_index"] = current_next_index
            if args.count is None:
                state["last_batch"] = current_next_index // batch_size if batch_size else -1
            state["last_sent_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
            save_state(state_path, state)

    if not current_recipients:
        print("No remaining recipients to send to.")
        return

    print(f"Sending batch: sending {len(current_recipients)} emails in this run...")
    send_batch(cfg, current_recipients, dry_run=args.dry_run, on_success_callback=on_email_success, state=state, state_path=state_path)

    if not args.dry_run:
        print(f"Successfully processed {len(current_recipients)} recipients. State updated to last_sent_index: {next_index}")
    else:
        print(f"Dry run complete. State was not updated.")


if __name__ == "__main__":
    main()
