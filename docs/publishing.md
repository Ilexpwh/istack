# Publishing

The public repository is [Ilexpwh/istack](https://github.com/Ilexpwh/istack). Creating a GitHub repository needs a signed-in web or API session; SSH supports fetch and push but can't create a repository.

## Before every release

```sh
python3 -m unittest discover -s tests -v
python3 scripts/package.py
python3 scripts/validate.py --private-terms ~/.istack/private-terms.txt
python3 evals/routing/run.py
claude plugin validate .claude-plugin/plugin.json
claude plugin validate .claude-plugin/marketplace.json
```

`~/.istack/private-terms.txt` is a local, never-committed list of words (employer, colleague, host and account names) that must not appear in the repository.

## Version bump

1. Set `VERSION` in `scripts/package.py` and in `skills/ledger/scripts/ledger.py`.
2. Run `python3 scripts/package.py` to regenerate manifests.
3. Add a CHANGELOG entry, commit and push. When CI has passed on that commit, tag it `vX.Y.Z`, push the tag, and create a GitHub release from it.

## First publication

Check that `gh` is using the right account, then create the empty repository and push over SSH:

```sh
gh api user --jq .login
gh repo create Ilexpwh/istack --public --description 'Delegate outcomes to coding agents. Trust the ledger. Done means seen working.'
ssh -T -l git github.com         # the greeting should name the publishing account
git remote add origin git@github.com:Ilexpwh/istack.git
git push -u origin main
```

Don't force-push over published history. Publishing to a host's public plugin directory is a separate process and isn't part of this setup.
