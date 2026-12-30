#!/bin/bash
# Lets this Mac do the checks of pull requests, in place of GitHub's Macs.
#
#   tools/mac-runner.sh           sets it up. It then starts by itself whenever you log in
#   tools/mac-runner.sh remove    stops it and takes it away again
#
# Needs an Apple silicon Mac with Xcode, Homebrew, and gh logged in as the owner of the repository.
# Works only while the repository is private: anybody could run code on this Mac with a pull request to a public one.
# So run "remove" before you ever make the repository public.
set -euo pipefail
repo=susyabashti/prop-hunt
home="$HOME/Library/Application Support/prop-hunt-checks"
stop() { echo "$*" >&2; exit 1; }
case "${1:-}" in -h|--help) sed -n '2,10p' "$0" | cut -c3-; exit 0;; ''|remove) ;; *) stop "Unknown: $1. See --help.";; esac

[ "$(uname -sm)" = "Darwin arm64" ] || stop "This needs a Mac with Apple silicon."
command -v gh > /dev/null || stop "gh is missing. Run: brew install gh && gh auth login"
token() { gh api -X POST "repos/$repo/actions/runners/$1-token" --jq .token; }

if [ "${1:-}" = remove ]; then
    [ -d "$home" ] || stop "It is not set up on this Mac."
    cd "$home"
    ./svc.sh stop || true
    ./svc.sh uninstall || true
    ./config.sh remove --token "$(token remove)"
    echo "Removed. You can throw away the folder $home"
    exit 0
fi

[ "$(gh api "repos/$repo" --jq .private)" = true ] || stop "The repository is not private. Make it private first."
[ ! -e "$home/.runner" ] || stop "It is already set up in $home"
xcodebuild -version > /dev/null || stop "Xcode is missing, or was never opened. Install it from the App Store and open it once."
xcrun metal --version > /dev/null 2>&1 || xcodebuild -downloadComponent MetalToolchain
for tool in cmake ninja; do command -v $tool > /dev/null || brew install $tool; done

mkdir -p "$home"
cd "$home"
# The newest version, checked against the fingerprint that GitHub gives for it.
read -r url digest < <(gh api repos/actions/runner/releases/latest \
    --jq '.assets[] | select(.name | test("^actions-runner-osx-arm64-[0-9.]+\\.tar\\.gz$")) | "\(.browser_download_url) \(.digest)"')
[ -n "${url:-}" ] && [[ "${digest:-}" == sha256:* ]] || stop "GitHub did not say where the runner is."
curl -fsSL -o runner.tar.gz "$url"
echo "${digest#sha256:}  runner.tar.gz" | shasum -a 256 -c - > /dev/null || stop "The download is damaged."
tar xzf runner.tar.gz
rm runner.tar.gz

./config.sh --unattended --url "https://github.com/$repo" --token "$(token registration)" --name "$(hostname -s)" \
    --labels prop-hunt --work work
echo "$PATH" > .path  # Where the checks find cmake and ninja.
./svc.sh install
./svc.sh start
echo "Ready. This Mac now does the checks while it is awake and you are logged in."
