"""Publishes an App Bundle on Google Play's production track, to every user at once.

Environment: PLAY_SERVICE_ACCOUNT (the JSON key of a Google Cloud service account invited to the Play Console),
VERSION (0.37.0), NOTES_FILE (the GitHub release notes, optional), PLAY_API (another address, for trying it out).
Usage: play_upload.py Idiomiko-0.37.0.aab
"""
import base64
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request

HOST = os.environ.get("PLAY_API", "https://androidpublisher.googleapis.com")
APP = "/androidpublisher/v3/applications/com.idiomiko"
# Lines about the other systems' apps mean nothing to an Android user.
OTHER_PLATFORMS = re.compile(r"iphone|ipad|\bios\b|apple|app store|windows|linux|\bmacos\b|\bdesktop\b", re.I)
NOTES_LIMIT = 500


def send(method, url, body=None, content_type="application/json", token=None):
    headers = {"Content-Type": content_type}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(url, method=method, data=body, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=600) as response:
            return json.loads(response.read() or b"{}")
    except urllib.error.HTTPError as error:
        raise SystemExit(f"{method} {url} failed with {error.code}: {error.read().decode()}")


def access_token(account):
    def part(data):
        return base64.urlsafe_b64encode(data).rstrip(b"=")
    now = int(time.time())
    claims = {"iss": account["client_email"], "scope": "https://www.googleapis.com/auth/androidpublisher",
              "aud": account["token_uri"], "iat": now, "exp": now + 3600}
    message = part(b'{"alg":"RS256","typ":"JWT"}') + b"." + part(json.dumps(claims).encode())
    with tempfile.NamedTemporaryFile("w") as key:
        key.write(account["private_key"])
        key.flush()
        signature = subprocess.run(["openssl", "dgst", "-sha256", "-sign", key.name],
                                   input=message, capture_output=True, check=True).stdout
    form = {"grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer", "assertion": (message + b"." + part(signature)).decode()}
    return send("POST", account["token_uri"], urllib.parse.urlencode(form).encode(),
                "application/x-www-form-urlencoded")["access_token"]


def whats_new(path):
    """The release notes' "What's new" as plain lines, as many whole ones as Google Play's 500 characters hold."""
    text = open(path).read() if path and os.path.exists(path) else ""
    section = re.search(r"^##\s*What's new\s*$(.*?)(?=^##\s|\Z)", text, re.M | re.S | re.I)
    notes = ""
    for line in (section.group(1) if section else "").splitlines():
        line = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", line.strip())
        line = re.sub(r"^[-*]\s+", "• ", re.sub(r"\*\*|__|`", "", line))
        if line and not OTHER_PLATFORMS.search(line) and len(notes) + len(line) < NOTES_LIMIT:
            notes += line + "\n"
    return notes.strip() or "Bug fixes and improvements."


def main():
    bundle, version = sys.argv[1], os.environ["VERSION"]
    token = access_token(json.loads(os.environ["PLAY_SERVICE_ACCOUNT"]))
    # Nothing changes on Google Play until the edit is committed; one left behind by a failure just expires.
    edit = send("POST", f"{HOST}{APP}/edits", b"{}", token=token)["id"]
    with open(bundle, "rb") as file:
        code = send("POST", f"{HOST}/upload{APP}/edits/{edit}/bundles?uploadType=media", file.read(),
                    "application/octet-stream", token)["versionCode"]
    notes = whats_new(os.environ.get("NOTES_FILE"))
    print("What's new:\n" + notes)
    track = {"track": "production", "releases": [{
        "name": version, "versionCodes": [str(code)], "status": "completed",
        "releaseNotes": [{"language": "en-US", "text": notes}]}]}
    send("PUT", f"{HOST}{APP}/edits/{edit}/tracks/production", json.dumps(track).encode(), token=token)
    send("POST", f"{HOST}{APP}/edits/{edit}:commit", b"", token=token)
    print(f"Idiomiko {version} ({code}) is sent to Google Play's production track, for every user once Google has reviewed it.")


if __name__ == "__main__":
    main()
