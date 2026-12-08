"""
Run Gym & Fitness Clubs Email Campaign (Hybrid Mode: Hostinger + Brevo)
========================================================================

Usage Examples:
    # 1. Dry run simulation (checks quotas, recipients, routing, and renders preview)
    python run_fitness_gyms_campaign.py --dry-run

    # 2. Test send to a single specific email (verify formatting & inboxing)
    python run_fitness_gyms_campaign.py --recipient your_email@gmail.com

    # 3. Send a test mini-batch of 5 emails
    python run_fitness_gyms_campaign.py --count 5

    # 4. Run the full daily batch (400 emails: 100 Hostinger SMTP + 300 Brevo)
    python run_fitness_gyms_campaign.py
"""

import sys
import os
import argparse
import subprocess

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(SCRIPT_DIR, "campaigns", "fitness_gyms", "config.json")
STATE_PATH = os.path.join(SCRIPT_DIR, "campaigns", "fitness_gyms", "email_state_fitness_gyms.json")
SEND_BATCHES_SCRIPT = os.path.join(SCRIPT_DIR, "send_batches.py")


def main():
    parser = argparse.ArgumentParser(description="Run Gym & Fitness Clubs Email Automation Campaign (Hybrid Mode)")
    parser.add_argument("--dry-run", action="store_true", help="Simulate email sending without actually sending")
    parser.add_argument("--recipient", help="Send only to this test email address")
    parser.add_argument("--count", type=int, help="Send exactly this many emails in this run")
    parser.add_argument("--batch-size", type=int, help="Override daily batch size (default: 400)")
    parser.add_argument("--delay", type=int, help="Delay in seconds between emails")
    parser.add_argument("--start-index", type=int, help="Start at specific 0-based index")
    args, unknown = parser.parse_known_args()

    cmd = [
        sys.executable,
        SEND_BATCHES_SCRIPT,
        "--config", CONFIG_PATH,
        "--state", STATE_PATH,
    ]

    if args.dry_run:
        cmd.append("--dry-run")
    if args.recipient:
        cmd.extend(["--recipient", args.recipient])
    if args.count is not None:
        cmd.extend(["--count", str(args.count)])
    if args.batch_size is not None:
        cmd.extend(["--batch-size", str(args.batch_size)])
    if args.delay is not None:
        cmd.extend(["--delay", str(args.delay)])
    if args.start_index is not None:
        cmd.extend(["--start-index", str(args.start_index)])

    if unknown:
        cmd.extend(unknown)

    print("=" * 70)
    print("  LAUNCHING GYM & FITNESS CLUBS EMAIL CAMPAIGN")
    print(f"  Config: {CONFIG_PATH}")
    print(f"  State:  {STATE_PATH}")
    print("=" * 70)

    try:
        subprocess.run(cmd, check=True)
    except KeyboardInterrupt:
        print("\n[!] Campaign paused by user.")
    except subprocess.CalledProcessError as e:
        print(f"\n[ERROR] Campaign execution error: {e}")
        sys.exit(e.returncode)


if __name__ == "__main__":
    main()
