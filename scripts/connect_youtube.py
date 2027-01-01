#!/usr/bin/env python3
"""Connects this repository to the Naa Prayanam YouTube channel. Run it on your own computer:

    python3 connect_youtube.py ~/Downloads/client_secret_XXXX.json

It opens Google's sign-in, checks that you picked the right channel, and copies the sign-in to the clipboard, ready to
paste into the GitHub secret YOUTUBE_SIGNIN. It is never printed, saved to a file or sent anywhere else.
"""
import http.server
import json
import secrets
import subprocess
import sys
import urllib.parse
import urllib.request
import webbrowser

CHANNEL = "UCin4V4QhxcGc0kCoD5TkSgw"  # నా ప్రయాణం | Naa Prayanam
SCOPES = "https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.readonly"


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    with open(sys.argv[1], encoding="utf-8") as f:
        c = json.load(f).get("installed")
    if not c:
        sys.exit("This file is not a 'Desktop app' client. Create one of that type in Google Cloud and download it again.")
    got, state = {}, secrets.token_urlsafe(24)

    class Page(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            q = dict(urllib.parse.parse_qsl(urllib.parse.urlparse(self.path).query))
            if q.get("state") == state:
                got.update(q)
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"You can close this tab and go back to the Terminal.")

        def log_message(self, *a):
            pass

    srv = http.server.HTTPServer(("127.0.0.1", 0), Page)
    back = f"http://127.0.0.1:{srv.server_port}"
    url = "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode({"client_id": c["client_id"], "redirect_uri": back, "response_type": "code", "scope": SCOPES, "access_type": "offline", "prompt": "consent select_account", "state": state})
    print("Opening Google. Choose the channel 'Naa Prayanam' (not Meeku Telusa, Ammamma Kathalu or WeirdoAI).")
    webbrowser.open(url)
    while not ("code" in got or "error" in got):
        srv.handle_request()
    if "error" in got:
        sys.exit(f"Google said: {got['error']}. Nothing was connected.")
    body = urllib.parse.urlencode({"code": got["code"], "client_id": c["client_id"], "client_secret": c["client_secret"], "redirect_uri": back, "grant_type": "authorization_code"}).encode()
    with urllib.request.urlopen("https://oauth2.googleapis.com/token", body, timeout=60) as r:
        t = json.load(r)
    q = urllib.request.Request("https://www.googleapis.com/youtube/v3/channels?part=snippet&mine=true", headers={"Authorization": "Bearer " + t["access_token"]})
    with urllib.request.urlopen(q, timeout=60) as r:
        ch = (json.load(r).get("items") or [{}])[0]
    if ch.get("id") != CHANNEL:
        sys.exit(f"That was a different channel: {ch.get('snippet', {}).get('title', 'none')}. Nothing was copied. Run this again and choose Naa Prayanam.")
    if not t.get("refresh_token"):
        sys.exit("Google did not return a lasting sign-in. Run this again.")
    s = json.dumps({"client_id": c["client_id"], "client_secret": c["client_secret"], "refresh_token": t["refresh_token"]})
    subprocess.run(["pbcopy"], input=s.encode(), check=True)
    print("Connected to Naa Prayanam. The sign-in is on your clipboard: paste it into the GitHub secret YOUTUBE_SIGNIN now.")


if __name__ == "__main__":
    main()
