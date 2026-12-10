"""Sends an uploaded iOS build to App Review as the next App Store version.

Waits until App Store Connect has processed the build, creates the version (or renames the one still being
prepared), attaches the build, sets "What's New" from the release notes and submits it for review. The version
is released as soon as Apple approves it.

Environment: KEY_ID, ISSUER_ID, KEY_PATH (the .p8 API key), VERSION (0.37.0), BUILD_NUMBER (CFBundleVersion),
NOTES_FILE (the GitHub release notes, optional), DRY_RUN=1 to only report what would be done.
"""
import base64
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request

API = "https://api.appstoreconnect.apple.com/v1"
BUNDLE_ID = "com.idiomiko"
# Apple rejects metadata that names other platforms, so release-note lines about them stay out of "What's New",
# and so do lines about the desktop apps, which mean nothing on an iPhone.
OTHER_PLATFORMS = re.compile(r"android|google|windows|linux|ubuntu|debian|fedora|opensuse|\.apk|\.aab|\.msi|\.deb|\.rpm"
                             r"|\bmacos\b|\bdesktop\b", re.I)
EDITABLE = {"PREPARE_FOR_SUBMISSION", "DEVELOPER_REJECTED", "REJECTED", "METADATA_REJECTED", "INVALID_BINARY"}
IN_REVIEW = {"WAITING_FOR_REVIEW", "IN_REVIEW", "PENDING_DEVELOPER_RELEASE", "PROCESSING_FOR_APP_STORE"}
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


def whats_new(notes_path):
    text = open(notes_path).read() if notes_path and os.path.exists(notes_path) else ""
    section = re.search(r"^##\s*What's new\s*$(.*?)(?=^##\s|\Z)", text, re.M | re.S | re.I)
    lines = []
    for line in (section.group(1) if section else "").splitlines():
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


def version_for(app_id, version):
    versions = call("GET", f"/apps/{app_id}/appStoreVersions?filter[platform]=IOS&limit=20")["data"]
    for item in versions:
        if item["attributes"]["versionString"] == version:
            return item
    for item in versions:
        state = item["attributes"]["appStoreState"]
        if state in EDITABLE:
            print(f"Renaming version {item['attributes']['versionString']} ({state}) to {version}")
            call("PATCH", f"/appStoreVersions/{item['id']}", {"data": {
                "type": "appStoreVersions", "id": item["id"], "attributes": {"versionString": version}}})
            item["attributes"]["versionString"] = version
            return item
        if state in IN_REVIEW:
            raise SystemExit(f"Version {item['attributes']['versionString']} is {state}; "
                             "release or withdraw it in App Store Connect before submitting another")
    print(f"Creating version {version}")
    created = call("POST", "/appStoreVersions", {"data": {
        "type": "appStoreVersions",
        "attributes": {"platform": "IOS", "versionString": version, "releaseType": "AFTER_APPROVAL"},
        "relationships": {"app": {"data": {"type": "apps", "id": app_id}}}}})["data"]
    created.setdefault("attributes", {"appStoreState": "PREPARE_FOR_SUBMISSION"})
    return created


def submit(app_id, version_id):
    # A submission left open by an earlier attempt is reused; adding the version to it again is a 409.
    path = f"/reviewSubmissions?filter[app]={app_id}&filter[platform]=IOS&filter[state]=READY_FOR_REVIEW"
    existing = call("GET", path)["data"]
    if existing:
        submission = existing[0]["id"]
    else:
        submission = call("POST", "/reviewSubmissions", {"data": {
            "type": "reviewSubmissions", "attributes": {"platform": "IOS"},
            "relationships": {"app": {"data": {"type": "apps", "id": app_id}}}}})["data"]["id"]
    call("POST", "/reviewSubmissionItems", {"data": {"type": "reviewSubmissionItems", "relationships": {
        "reviewSubmission": {"data": {"type": "reviewSubmissions", "id": submission}},
        "appStoreVersion": {"data": {"type": "appStoreVersions", "id": version_id}}}}}, conflict_ok=True)
    call("PATCH", f"/reviewSubmissions/{submission}", {"data": {
        "type": "reviewSubmissions", "id": submission, "attributes": {"submitted": True}}})


def main():
    version, number = os.environ["VERSION"], os.environ["BUILD_NUMBER"]
    apps = call("GET", f"/apps?filter[bundleId]={BUNDLE_ID}")["data"]
    if not apps:
        raise SystemExit(f"No app with bundle id {BUNDLE_ID} in App Store Connect")
    app_id = apps[0]["id"]

    build = wait_for_build(app_id, version, number)
    if build["attributes"].get("usesNonExemptEncryption") is None:
        call("PATCH", f"/builds/{build['id']}", {"data": {
            "type": "builds", "id": build["id"], "attributes": {"usesNonExemptEncryption": False}}})

    item = version_for(app_id, version)
    state = item["attributes"].get("appStoreState")
    if state not in EDITABLE:
        print(f"Version {version} is {state}; nothing to submit")
        return
    version_id = item["id"]

    call("PATCH", f"/appStoreVersions/{version_id}/relationships/build",
         {"data": {"type": "builds", "id": build["id"]}})
    notes = whats_new(os.environ.get("NOTES_FILE"))
    print("What's New:\n" + notes)
    if not DRY_RUN:
        localizations = call("GET", f"/appStoreVersions/{version_id}/appStoreVersionLocalizations")["data"]
    else:
        localizations = [{"id": "dry-run-localization"}]
    for localization in localizations:
        call("PATCH", f"/appStoreVersionLocalizations/{localization['id']}", {"data": {
            "type": "appStoreVersionLocalizations", "id": localization["id"], "attributes": {"whatsNew": notes}}})

    submit(app_id, version_id)
    print(f"Idiomiko {version} ({number}) is submitted for review; it is released as soon as Apple approves it.")


if __name__ == "__main__":
    sys.exit(main())
