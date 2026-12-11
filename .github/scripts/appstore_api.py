"""What the App Store Connect scripts share: signed calls, finding the app and its build, and the notes' text.

Environment: KEY_ID, ISSUER_ID, KEY_PATH (the .p8 API key), DRY_RUN=1 to only report what would be changed.
"""
import base64
import json
import os
import re
import subprocess
import time
import urllib.error
import urllib.request

API = "https://api.appstoreconnect.apple.com/v1"
BUNDLE_ID = "com.idiomiko"
# Apple rejects metadata that names other platforms, so release-note lines about them stay out of "What's New",
# and so do lines about the desktop apps, which mean nothing on an iPhone.
OTHER_PLATFORMS = re.compile(r"android|google|windows|linux|ubuntu|debian|fedora|opensuse|\.apk|\.aab|\.msi|\.deb|\.rpm"
                             r"|\bmacos\b|\bdesktop\b", re.I)
DRY_RUN = os.environ.get("DRY_RUN") == "1"


def b64url(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=")


def der_to_raw(der):
    def integer(at):
        length = der[at + 1]
        return der[at + 2:at + 2 + length].lstrip(b"\0").rjust(32, b"\0"), at + 2 + length
    r, at = integer(2)
    s, _ = integer(at)
    return r + s


def token():
    now = int(time.time())
    header = {"alg": "ES256", "kid": os.environ["KEY_ID"], "typ": "JWT"}
    claims = {"iss": os.environ["ISSUER_ID"], "iat": now, "exp": now + 900, "aud": "appstoreconnect-v1"}
    message = b64url(json.dumps(header).encode()) + b"." + b64url(json.dumps(claims).encode())
    der = subprocess.run(["openssl", "dgst", "-sha256", "-sign", os.environ["KEY_PATH"]],
                         input=message, capture_output=True, check=True).stdout
    return (message + b"." + b64url(der_to_raw(der))).decode()


def call(method, path, body=None, conflict_ok=False):
    if DRY_RUN and method != "GET":
        print(f"  [dry run] {method} {path} {json.dumps(body) if body else ''}")
        return {"data": {"id": "dry-run"}}
    request = urllib.request.Request(API + path, method=method,
                                     data=json.dumps(body).encode() if body is not None else None,
                                     headers={"Authorization": f"Bearer {token()}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request) as response:
            text = response.read()
            return json.loads(text) if text else {}
    except urllib.error.HTTPError as error:
        detail = error.read().decode()
        if conflict_ok and error.code == 409:
            print(f"  {method} {path}: already done ({detail[:200]})")
            return {}
        raise SystemExit(f"{method} {path} failed with {error.code}: {detail}")


def app():
    apps = call("GET", f"/apps?filter[bundleId]={BUNDLE_ID}")["data"]
    if not apps:
        raise SystemExit(f"No app with bundle id {BUNDLE_ID} in App Store Connect")
    return apps[0]["id"]


def whats_new(notes_path):
    text = open(notes_path).read() if notes_path and os.path.exists(notes_path) else ""
    section = re.search(r"^##\s*What's new\s*$(.*?)(?=^##\s|\Z)", text, re.M | re.S | re.I)
    # Short notes, as a beta's often are, may have no headings at all: then all of them count.
    body = section.group(1) if section else text if not re.search(r"^#", text, re.M) else ""
    lines = []
    for line in body.splitlines():
        line = line.strip()
        if not line or OTHER_PLATFORMS.search(line):
            continue
        line = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", line)
        line = re.sub(r"\*\*|__|`", "", line)
        lines.append(re.sub(r"^[-*]\s+", "• ", line))
    notes = "\n".join(lines) or "Bug fixes and improvements."
    return notes[:4000]


def wait_for_build(app_id, version, number):
    path = f"/builds?filter[app]={app_id}&filter[version]={number}&filter[preReleaseVersion.version]={version}"
    deadline = time.time() + 90 * 60
    while True:
        builds = call("GET", path)["data"]
        if builds:
            build = builds[0]
            state = build["attributes"]["processingState"]
            print(f"Build {version} ({number}): {state}")
            if state == "VALID":
                return build
            if state in ("FAILED", "INVALID"):
                raise SystemExit(f"App Store Connect could not process build {version} ({number}): {state}")
        else:
            print(f"Build {version} ({number}) is not in App Store Connect yet")
        if DRY_RUN:
            return {"id": "dry-run-build", "attributes": {"usesNonExemptEncryption": False}}
        if time.time() > deadline:
            raise SystemExit("Gave up after 90 minutes waiting for App Store Connect to process the build")
        time.sleep(60)
