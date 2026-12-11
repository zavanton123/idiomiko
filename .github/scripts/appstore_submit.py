"""Sends an uploaded iOS build to App Review as the next App Store version.

Waits until App Store Connect has processed the build, creates the version (or renames the one still being
prepared), attaches the build, sets "What's New" from the release notes and submits it for review. The version
is released as soon as Apple approves it.

Environment: KEY_ID, ISSUER_ID, KEY_PATH (the .p8 API key), VERSION (0.37.0), BUILD_NUMBER (CFBundleVersion),
NOTES_FILE (the GitHub release notes, optional), DRY_RUN=1 to only report what would be done.
"""
import os
import sys

from appstore_api import DRY_RUN, app, call, wait_for_build, whats_new

EDITABLE = {"PREPARE_FOR_SUBMISSION", "DEVELOPER_REJECTED", "REJECTED", "METADATA_REJECTED", "INVALID_BINARY"}
IN_REVIEW = {"WAITING_FOR_REVIEW", "IN_REVIEW", "PENDING_DEVELOPER_RELEASE", "PROCESSING_FOR_APP_STORE"}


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
    app_id = app()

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
