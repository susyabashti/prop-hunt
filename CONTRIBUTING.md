# Contributing

This is for the people who make the game. The project is [not open source](LICENSE) and does not take
contributions from outside.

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

The Mac app is built and tested on every pull request (`.github/workflows/mac.yml`).

**While the repository is private**, the owner's own Mac does this, one run at a time. Its graphics chip traces rays,
so the light is the real one. GitHub's Macs would cost money for each minute. [`tools/mac-runner.sh`](tools/mac-runner.sh)
sets the Mac up, and it has to be awake and logged in. Never let it take work while the repository is public: anybody
could then run code on it with a pull request. A run keeps its pictures only if it was started by hand, for one day.

**While the repository is public**, GitHub's machines do it, once on an Intel Mac and once on Apple silicon, in about 10
minutes. The rest of this list is about them:

- **The Apple silicon machine draws the game**, runs every test and keeps [pictures](#pictures-from-github). Its
  virtual graphics chip cannot trace rays, so ordinary shaders do that work, with fewer rays. The light is a
  little grainier than on a real Mac. `-DPH_RAY_TRACING=OFF` gives the same build on your own machine.
- **Speed, and whether something looks right in the end, still need a real Mac.**
- `mac_finishes` paints weapons and gloves on the graphics chip and compares them with the same rules worked out on the
  processor. On a real Mac, `finish_painter_test SHADERS CONTENT --match` also says how long the paintings of a match
  take and how much memory they use.
- The Intel machine only compiles the Mac app and runs the shared tests. It leaves out `mac_input`, `mac_play`,
  `mac_light`, `mac_plaza`, `mac_settings`, `mac_shaders`, `mac_finishes`, `mac_hunters` and `mac_skins`.
- **"Cancelled" on Apple silicon is not a failure of your code.** GitHub is short of those machines and drops
  a job that found none within 15 minutes. Re-run it if you changed how the Mac app draws or behaves. Otherwise a
  pass on Intel is enough.
- Changes to the lobby service or the shared code also run `.github/workflows/lobby.yml` on Linux: the service, the real
  match server and four players with the game's own code.
- If a pull request shows no check, merge `main` into its branch.
- Use only GitHub's standard machines. Labels that end in `-large` or `-xlarge` cost money.

### Pictures from GitHub

Runs draw the maps, the screens, the effects and a round from both sides, and keep them as `pictures` under Artifacts
on the page of the run: for two weeks while the repository is public, otherwise as described above. To see your own
work instead, start a run on your branch and say what to draw. Each line is a name and options for `--screenshot`, which `platforms/macos/README.md` lists.
Options that start with `--side hunter` or `--side prop` are for `--match-pictures` and give a folder with a whole
round. Options that start with `--moves` are for `--match-film` and give the pictures of a short film, which
`ffmpeg -framerate 30 -pattern_type glob -i '*.jpg' -pix_fmt yuv420p film.mp4` puts together:

```bash
gh api -X POST repos/susyabashti/prop-hunt/actions/workflows/mac.yml/dispatches -f ref=BRANCH \
  -f 'inputs[pictures]=stall --map village --phase hiding --from-point 5,1.7,11,-2,1.4,-6
ak --hands content/weapons/ak-47.glb --clip reload --clip-time 1
nonna --side hunter --map harbor --hunter-is nonna --finish ruby
slide --moves slide --from side --hunter-is marshal
caught --moves caught'
```

With `--seconds 5` a line films that long instead, 30 pictures for each second, and `--passer` lets a Prop run through.
A run may take 45 minutes in all. When it is done, fetch them:

```bash
gh api repos/susyabashti/prop-hunt/actions/runs/RUN/artifacts --jq '.artifacts[].id'
gh api repos/susyabashti/prop-hunt/actions/artifacts/ID/zip > pictures.zip
```

`tools/pictures.sh` draws the same pictures on your own Mac.

## Files

- Names are lowercase with hyphens: `wine-barrel.glb`, not `WineBarrel_FINAL2.glb`.
- Large files do not go through Git LFS yet. Keep every file under 50 MB, and do not commit
  renders or exports that a script in the repo can recreate.
- Never commit keys, tokens, personal data, or art, fonts and sounds we do not have the right to publish.
- Whatever we ship that others made has an entry in `content/licences/licences.json`, with the text of its licence
  beside it unless it is in the public domain. The app shows this list.
