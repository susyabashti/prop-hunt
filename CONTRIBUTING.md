# Contributing

## Branches and worktrees

- `main` always holds something that works. Do larger work on a branch.
- Several people or agents may work on one Mac at once. Give each its own worktree, under
  `.worktrees/` (ignored by git), so nobody changes files under anyone else:

  ```bash
  git worktree add .worktrees/<topic> -b <topic> main
  ```

- Stay inside the folders your topic owns. If you need a change in a shared file, keep it small
  and in its own commit.

## Files

- Names are lowercase with hyphens: `wine-barrel.glb`, not `WineBarrel_FINAL2.glb`.
- Large files do not go through Git LFS yet. Keep every file under 50 MB, and do not commit
  renders or exports that a script in the repo can recreate.
- This repository is public. Never commit keys, tokens, personal data, or art, fonts and sounds
  we do not have the right to publish.
