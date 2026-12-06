# Course pictures

Each course and lesson shows a photo of a scene: a bakery, a train platform, a family at dinner.
Scenes are shared by every language, so the same photo serves the Portuguese and the Swahili
lesson about a bakery, and a language's pictures cost a few megabytes in all.

- `scenes.tsv`: the scenes, with what their photo should show and the words it was searched with.
- `tags/<code>-scenes.tsv`: the scene of each of a language's courses and lessons, by id.
- `photos/<scene>.webp`: the photo, 480x320; `credits.tsv`: its title, author, licence and source.
- `candidates/<scene>.json` (not kept in git): what Openverse found for the scene, to choose another photo from.

Set up once: `python3 -m venv tools/pictures/.venv && tools/pictures/.venv/bin/pip install pillow certifi`.
Where Python has no certificates of its own (python.org's macOS build), run the steps with
`SSL_CERT_FILE=$(tools/pictures/.venv/bin/python -c "import certifi; print(certifi.where())")`.

1. `tools/pictures/.venv/bin/python tools/fetch_pictures.py fetch --language pt`
2. `... fetch_pictures.py sheet --language pt` and look the photos over in `tools/pictures/sheets`;
   for a poor one, `candidates <scene>` shows the others and `choose <scene> <n>` takes one.
3. `python3 tools/build_pictures.py --language pt`, then upload `course-packs/pictures-pt.sqlite.gzip`
   to the `courses-v1` release and set its size in `PicturePacks` (core/domain).

Only CC0, public-domain and CC BY / BY-SA photos are used; the app's About page credits each one.
