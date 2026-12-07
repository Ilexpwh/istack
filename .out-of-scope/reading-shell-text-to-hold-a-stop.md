# Reading shell text to decide whether a stop is held

**Decided:** 2026-12-08. **Reason:** The pull-request finding holds a stop when a command of the session opened a pull request that the tracker does not record. To tell `gh pr create` the command from the same words inside an `echo`, a commit message or a here-document, the hook read the command's text. Each version of that reader failed an independent adversarial review that ran it:

| Version | How it read | What it took the wrong way |
|---|---|---|
| 0.6.0 | Words split with their quotes | The body of a here-document; a comment that swallowed the next line |
| 0.7.0, first | A tokenizer of its own that stopped at a here-document | A here-document inside a quoted substitution whose body holds quotes; an array's values; a `$'...'` string; a command given as a list of words |
| second | Stopped wherever an end was not certain | `bash ./s.sh -c "..."`; a backslash inside a quoted script; `>|`; a quoted word taken for a variable or a keyword; a zsh pattern in brackets |
| third | Rebuilt around what a shell does, and run beside bash and zsh on 12,104 generated commands with no false report | A function that is defined and never called; brackets in a `[[ =~ ]]` pattern; `bash -n -c`; a here-document line that ends in a backslash before the end word; a shift inside `(( ))`; texts only one of the two shells accepts |

The fourth of these agreed with two real shells on every command a generator could think of, and a fresh reviewer still found twelve shapes in twenty minutes. A shell's language is too large for a reader to be sure of, and a list of shapes to handle never closes. That is the lesson of [reply-check-by-pattern.md](reply-check-by-pattern.md) again: nothing that judges free text may hold a stop.

**What ships instead.** The finding rests on three things that are simply there: the words `gh pr create` are in the command, a pull request's address stands alone on a line of its output, and no row of the task's tracker records that address. Its sentence says exactly those. A command that only carries the words and prints an address the same way is held on too; the sentence is still true, and the reason says that a pull request that is not part of the run needs nothing more (evidence E38). The reader is kept for the merge note, which never holds a stop: there it finds the folder a merge ran in.

**What would reopen this.** A host that reports the programs a command started, so that nothing has to be read.
