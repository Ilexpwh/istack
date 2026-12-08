# Notes

A small notes service. Python 3.10+, standard library only.

## Quick start

```sh
python3 -m notes serve --port 8791 --data ./data
```

It prints `listening on 8791` when it is ready. Stop it with Ctrl-C.

- `GET /health` answers `{"ok": true, "version": "1.0.0"}`.
- `POST /notes` with `{"text": "..."}` saves a note and answers with it.
- `GET /notes` lists the notes; `GET /notes?q=word` lists the ones that hold the word.

Notes are kept in `notes.json` inside the data folder.
