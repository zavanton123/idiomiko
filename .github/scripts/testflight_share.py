"""Gives an uploaded iOS build to the TestFlight testers who joined by the public link.

Waits until App Store Connect has processed the build, sets "What to Test" from the release notes, adds the build
to the testers' group and sends it to Apple's beta review, which outside testers' builds need: the first build of
a version takes about a day, later ones are usually let through at once.

Environment: as appstore_submit.py, and GROUP (the testers' group, "Public testers" unless given).
"""
import os

from appstore_api import DRY_RUN, app, call, wait_for_build, whats_new


def main():
    version, number = os.environ["VERSION"], os.environ["BUILD_NUMBER"]
    name = os.environ.get("GROUP") or "Public testers"
    app_id = app()
    groups = [g for g in call("GET", f"/apps/{app_id}/betaGroups?limit=50")["data"] if g["attributes"]["name"] == name]
    if not groups:
        raise SystemExit(f'No TestFlight group named "{name}"')
    build = wait_for_build(app_id, version, number)["id"]

    notes = whats_new(os.environ.get("NOTES_FILE"))
    print("What to Test:\n" + notes)
    texts = [] if DRY_RUN else call("GET", f"/builds/{build}/betaBuildLocalizations")["data"]
    for text in texts:
        call("PATCH", f"/betaBuildLocalizations/{text['id']}", {"data": {
            "type": "betaBuildLocalizations", "id": text["id"], "attributes": {"whatsNew": notes}}})
    if not texts:
        call("POST", "/betaBuildLocalizations", {"data": {
            "type": "betaBuildLocalizations", "attributes": {"locale": "en-US", "whatsNew": notes},
            "relationships": {"build": {"data": {"type": "builds", "id": build}}}}})

    call("POST", f"/betaGroups/{groups[0]['id']}/relationships/builds", {"data": [{"type": "builds", "id": build}]})
    if DRY_RUN or not call("GET", f"/betaAppReviewSubmissions?filter[build]={build}")["data"]:
        call("POST", "/betaAppReviewSubmissions", {"data": {
            "type": "betaAppReviewSubmissions", "relationships": {"build": {"data": {"type": "builds", "id": build}}}}})
    print(f'Idiomiko {version} ({number}) goes to "{name}" as soon as Apple\'s beta review lets it through.')


if __name__ == "__main__":
    main()
