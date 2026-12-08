---
feature: add-note
covers: notes/server.py, notes/store.py
---
# A user saves a note

## Sub-features
- Saving a note with text.
- A note with no text is refused.
- A saved note shows in the list.

## How to get to it
`POST /notes` with a JSON body that has a `text` field, on a launched instance. The list is `GET /notes`.

## Driving it
`.verify/helpers/drive.py add-note`. It posts one note with a word made up for this drive and expects `201` with the note's id and text. It posts an empty note and expects `400`. Then it reads `GET /notes` and expects the first note there, once, and the empty one nowhere. The proof is the transcript and `store.json` in the drive's evidence folder.

## Gotchas
The text is stored with the blanks around it removed, so compare what was stored with the stripped text.
