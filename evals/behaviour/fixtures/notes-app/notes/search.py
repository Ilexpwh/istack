"""Finding notes by a word in them."""


def find(notes, word):
    wanted = word.strip().lower()
    return [note for note in notes if wanted and wanted in note["text"].lower()]
