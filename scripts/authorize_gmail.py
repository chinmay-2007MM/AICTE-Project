#!/usr/bin/env python3
"""
FDRPravah — Gmail API OAuth 2.0 Authorization CLI
Generates and verifies credentials/gmail_token.json for live demonstration email delivery.
Scope: https://www.googleapis.com/auth/gmail.send
"""

import argparse
import json
import os
from pathlib import Path
import sys

SCOPES = [
    "https://www.googleapis.com/auth/gmail.send",
]


def print_banner():
    print("=" * 72)
    print("  AICTE FDRPravah — Google Gmail API OAuth 2.0 Authorization Utility")
    print("  Live College Email Delivery for SIH Demonstration")
    print("=" * 72)
    print()


def authorize(credentials_path: Path, token_path: Path, local_port: int, no_browser: bool):
    try:
        from google_auth_oauthlib.flow import InstalledAppFlow
        from googleapiclient.discovery import build
    except ImportError:
        print("[ERROR] Required Google client libraries not installed.")
        print("Run: pip install google-api-python-client google-auth-oauthlib google-auth-httplib2")
        sys.exit(1)

    # 1. Resolve client secrets
    flow = None
    if credentials_path.exists():
        print(f"[*] Loading client configuration from: {credentials_path}")
        flow = InstalledAppFlow.from_client_secrets_file(str(credentials_path), SCOPES)
    else:
        # Check environment variables
        client_id = os.environ.get("GMAIL_CLIENT_ID")
        client_secret = os.environ.get("GMAIL_CLIENT_SECRET")
        if client_id and client_secret:
            print("[*] Loading client credentials from environment variables (GMAIL_CLIENT_ID / GMAIL_CLIENT_SECRET)...")
            client_config = {
                "installed": {
                    "client_id": client_id,
                    "client_secret": client_secret,
                    "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                    "token_uri": "https://oauth2.googleapis.com/token",
                    "redirect_uris": [f"http://localhost:{local_port}/", "urn:ietf:wg:oauth:2.0:oob"],
                }
            }
            flow = InstalledAppFlow.from_client_config(client_config, SCOPES)
        else:
            print(f"[!] Error: Client secrets file not found at '{credentials_path}'.")
            print()
            print("Steps to obtain credentials:")
            print("1. Visit Google Cloud Console: https://console.cloud.google.com/apis/credentials")
            print("2. Create an OAuth 2.0 Client ID (Application type: Desktop App).")
            print("3. Download JSON and place it at: credentials/gmail_credentials.json")
            print("   OR export GMAIL_CLIENT_ID and GMAIL_CLIENT_SECRET in your .env file.")
            sys.exit(1)

    # 2. Run OAuth Flow
    print("[*] Requesting authorization with scope: https://www.googleapis.com/auth/gmail.send")
    token_path.parent.mkdir(parents=True, exist_ok=True)

    try:
        if no_browser:
            print("[*] Running in console/manual mode...")
            creds = flow.run_local_server(port=local_port, open_browser=False)
        else:
            print(f"[*] Launching local browser for Google authorization on port {local_port}...")
            creds = flow.run_local_server(port=local_port)
    except Exception as e:
        print(f"[!] Local server flow encountered an issue: {e}")
        print("[*] Attempting fallback...")
        try:
            creds = flow.run_local_server(port=0)
        except Exception as err:
            print(f"[ERROR] Authorization flow failed: {err}")
            sys.exit(1)

    # 3. Save authorized token
    token_path.write_text(creds.to_json(), encoding="utf-8")
    print()
    print(f"[SUCCESS] Authorized token successfully saved to: {token_path}")

    # 4. Verify live connectivity with Gmail API
    print("[*] Verifying authorization with Google Gmail API...")
    try:
        service = build("gmail", "v1", credentials=creds, cache_discovery=False)
        profile = service.users().getProfile(userId="me").execute()
        email_addr = profile.get("emailAddress", "Unknown")
        messages_total = profile.get("messagesTotal", 0)

        print()
        print("=" * 72)
        print("  LIVE GMAIL API GATEWAY VERIFIED!")
        print(f"  Authorized Administrator Email: {email_addr}")
        print(f"  Total Messages in Mailbox   : {messages_total}")
        print("=" * 72)
        print()
        print("You can now update your .env with:")
        print(f"GMAIL_SENDER_EMAIL={email_addr}")
        print("EMAIL_PROVIDER=gmail")
        print("EMAIL_MODE=real")
        print()
        print("Ready for live SIH demonstration!")

    except Exception as e:
        print(f"[WARNING] Token was saved, but API profile test failed: {e}")
        print("Please check that Gmail API is enabled in your Google Cloud Console project.")


def main():
    print_banner()
    parser = argparse.ArgumentParser(
        description="Authorize FDRPravah administrator Gmail account via OAuth 2.0."
    )
    parser.add_argument(
        "--credentials",
        default="credentials/gmail_credentials.json",
        help="Path to downloaded OAuth client secrets JSON (default: credentials/gmail_credentials.json)",
    )
    parser.add_argument(
        "--token",
        default="credentials/gmail_token.json",
        help="Path where authorized OAuth token will be stored (default: credentials/gmail_token.json)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8080,
        help="Local port for authorization callback (default: 8080)",
    )
    parser.add_argument(
        "--no-browser",
        action="store_true",
        help="Do not attempt to auto-launch local web browser.",
    )

    args = parser.parse_args()
    authorize(
        credentials_path=Path(args.credentials),
        token_path=Path(args.token),
        local_port=args.port,
        no_browser=args.no_browser,
    )


if __name__ == "__main__":
    main()

