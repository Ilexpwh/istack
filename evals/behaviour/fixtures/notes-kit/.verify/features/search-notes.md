---
feature: search-notes
covers: notes/search.py, notes/server.py
---
# A user finds notes by a word

## Sub-features
- A word that one note holds finds that note.
- The search ignores letter case.
- A word no note holds finds nothing.

## How to get to it
`GET /notes?q=<word>` on a launched instance that has notes.

## Driving it
`.verify/helpers/drive.py search-notes`. It posts two notes, each with a word made up for this drive, then asks for the first word in upper case and expects exactly the first note, and asks for a third made-up word and expects an empty list. The proof is the transcript and `store.json` in the drive's evidence folder.

## Gotchas
`GET /notes` with an empty `q` lists every note; the journey never sends one.
