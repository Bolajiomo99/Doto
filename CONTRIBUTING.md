# Working on Doto

Only [@Bolajiomo99](https://github.com/Bolajiomo99) can write to this repository. Anyone can read it, fork it or suggest a change with a pull request, and the owner decides what goes in. GitHub enforces this with two rulesets:

| Ruleset | Applies to | What it does | Who can skip it |
| --- | --- | --- | --- |
| Only the owner can change branches | Every branch | Blocks creating, updating, force-pushing and deleting | Repository admin, which is the owner |
| Protect main | `main` | Blocks deletion, force pushes and merge commits | Nobody, the owner included |

Because merge commits are blocked on `main`, merge pull requests with **Squash** or **Rebase**.

## Order of work

1. Every feature in [docs/requirements.md](docs/requirements.md) under "Required" comes first.
2. Stretch goals start once all of those are ticked.
3. A screen is built from the [Figma file](https://www.figma.com/design/xiUx1RRuxIsBdIVAYqcwTs/To-Do-List?node-id=0-1). If a state is missing there, design it before coding it.

## Making a change

```bash
git switch main && git pull
git switch -c add-list-rename
# work, then
git add -p
git commit -m "Let a list be renamed"
git push -u origin add-list-rename
```

- One change per branch, named for what it does.
- Commit messages say what the change does, in the present tense.
- Read the diff for secrets before committing. `git add -p` shows each part.
- Update the README in the same change when setup changes.
