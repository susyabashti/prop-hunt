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

## Checks on pull requests

GitHub builds the Mac app and runs the tests on every pull request (`.github/workflows/mac.yml`), once on an
Intel Mac and once on Apple silicon. It takes 4 to 10 minutes.

- **These Macs cannot draw the game**, because their virtual GPU cannot trace rays. They compile everything,
  shaders included, but make no light for the maps and no pictures of the Props, and leave out `mac_input`,
  `mac_play`, `mac_light` and `mac_plaza`. Run those on a real Mac, as well as anything about speed or looks.
  `-DPH_RAY_TRACING=OFF` gives the same build on your own machine.
- `mac_finishes` paints weapons and gloves on the graphics chip and compares them with the same rules worked out on the
  processor. It needs an Apple GPU too. On a real Mac, `finish_painter_test SHADERS CONTENT --match` also says how long
  the paintings of a match take and how much memory they use.
- `mac_shaders` builds every shader the way the app does when it starts. It needs an Apple GPU, so only the
  Apple silicon machine runs it. If you change shaders, see that this one passed.
- **"Cancelled" on Apple silicon is not a failure of your code.** GitHub is short of those machines and drops
  a job that found none within 15 minutes. Re-run it if you changed shaders. Otherwise a pass on Intel is enough.
- If a pull request shows no check, merge `main` into its branch.
- Use only GitHub's standard machines. Labels that end in `-large` or `-xlarge` cost money.

## Files

- Names are lowercase with hyphens: `wine-barrel.glb`, not `WineBarrel_FINAL2.glb`.
- Large files do not go through Git LFS yet. Keep every file under 50 MB, and do not commit
  renders or exports that a script in the repo can recreate.
- This repository is public. Never commit keys, tokens, personal data, or art, fonts and sounds
  we do not have the right to publish.
- Whatever we ship that others made has an entry in `content/licences/licences.json`, with the text of its licence
  beside it unless it is in the public domain. The app shows this list.
