"""Send the given text files to the Telegram channel, one message each."""
import json
import os
import sys
import time
import urllib.error
import urllib.request

token = os.environ.get("TG_TOKEN", "").strip()
channel = os.environ.get("TG_CHANNEL", "").strip()
if not token or not channel:
    sys.exit("TG_TOKEN or TG_CHANNEL is missing")

failed = 0
for path in sys.argv[1:]:
    with open(path, encoding="utf-8") as f:
        text = f.read().strip()
    if not text or len(text) > 3900:
        print("Skipped (empty or too long):", path)
        failed += 1
        continue
    body = json.dumps({"chat_id": channel, "text": text, "parse_mode": "HTML"}).encode()
    request = urllib.request.Request(f"https://api.telegram.org/bot{token}/sendMessage", body,
                                     {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            ok = json.load(response).get("ok")
        print("Sent:" if ok else "Not sent:", path)
        failed += not ok
    except urllib.error.HTTPError as error:
        # The URL holds the token, so print only Telegram's own message.
        print("Not sent:", path, error.code, error.read().decode("utf-8", "replace")[:200])
        failed += 1
    except OSError as error:
        print("Not confirmed (do not resend blindly):", path, type(error).__name__)
        failed += 1
    time.sleep(3)
sys.exit(1 if failed else 0)
