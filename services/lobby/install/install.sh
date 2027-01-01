#!/bin/bash
# Installs the server of A Fistful of Props on a Linux machine with systemd, or brings it up to date:
#
#   sudo ./install.sh                     for friends in a private network, through the Tailscale of this machine
#   sudo ./install.sh --only-here         for this machine alone, without Tailscale
#   sudo ./install.sh --check             changes nothing, and says what it would do
#   sudo /opt/fistful-server/install.sh --remove        takes everything away again, except the accounts
#
# It puts files in exactly three places: /opt/fistful-server, /etc/fistful-server.conf and
# /etc/systemd/system/fistful-server.service. The accounts are in /var/lib/fistful-server. With Tailscale it also asks
# that to answer on port 8443, and leaves alone whatever else Tailscale does on this machine.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
home=/opt/fistful-server conf=/etc/fistful-server.conf unit=/etc/systemd/system/fistful-server.service data=/var/lib/fistful-server
listen=127.0.0.1:18480 admin=127.0.0.1:18481 https=8443

stop() { echo "$*" >&2; exit 1; }
way=tailscale check=
for option in "$@"; do
    case $option in
        --only-here) way=here;;
        --check) check=yes;;
        --remove) way=remove;;
        *) sed -n '2,11p' "$0" | cut -c3-; exit 2;;
    esac
done
[ "$(id -u)" = 0 ] || stop "Run this with sudo."
command -v systemctl > /dev/null || stop "This machine has no systemd."
for tool in curl ss; do command -v $tool > /dev/null || stop "This needs $tool: sudo apt install curl iproute2"; done

# What Tailscale answers on our port at the moment: nothing, this server, or something else.
served() {
    local all
    all=$(tailscale serve status --json 2> /dev/null || true)
    if ! grep -q ":$https\"\|\"$https\"" <<< "$all"; then echo nothing
    elif grep -q "http://$listen\"" <<< "$all"; then echo ours
    else echo other; fi
}

if [ "$way" = remove ]; then
    [ -z "$check" ] || stop "It would stop the server and remove $home, $conf and $unit."
    echo "Stopping. Matches may end first, for up to 45 minutes. To end them now: sudo systemctl kill fistful-server"
    systemctl disable --now fistful-server 2> /dev/null || true
    if command -v tailscale > /dev/null && [ "$(served)" = ours ]; then tailscale serve --https=$https off; fi
    rm -rf "$home" "$conf" "$unit"
    systemctl daemon-reload
    echo "Removed. The accounts are still there. To delete them too: sudo rm -r /var/lib/private/fistful-server $data"
    exit
fi

"$here/prop-server" --version > /dev/null || stop "The match server does not run on this machine. It needs $(uname -m) and Ubuntu 24.04 or newer."
options="-listen $listen -admin $admin -matches 10"
if [ "$way" = tailscale ]; then
    command -v tailscale > /dev/null || stop "Tailscale is not installed here. For a test on this machine alone: sudo $0 --only-here"
    address=$(tailscale ip -4 2> /dev/null | head -n 1) || true
    [ -n "$address" ] || stop "Tailscale is not connected. Run: sudo tailscale up"
    name=$(tailscale status --json --peers=false | sed -n 's/^ *"DNSName": "\(.*\)\.",*$/\1/p' | head -n 1)
    [ -n "$name" ] || stop "This machine has no name in Tailscale. Turn on MagicDNS at https://login.tailscale.com/admin/dns"
    [ "$(served)" != other ] || stop "Tailscale already answers on port $https with something else, so nothing was changed."
    origin=https://$name:$https
    options+=" -address $address -origin $origin"
else
    origin=http://$listen
fi
if ! systemctl is-active --quiet fistful-server; then
    for port in $listen $admin; do
        [ -z "$(ss -Hltn "sport = :${port##*:}")" ] || stop "Something else already uses port ${port##*:} here, so nothing was changed."
    done
fi
if [ -n "$check" ]; then
    echo "Everything is ready for version $(cat "$here/version"). Players would reach it at $origin"
    exit
fi

if systemctl is-active --quiet fistful-server; then
    echo "Stopping the old version. Matches may end first, for up to 45 minutes. To end them now: sudo systemctl kill fistful-server"
    systemctl stop fistful-server
fi
if [ "$here" != "$home" ]; then
    rm -rf "$home.new"
    mkdir "$home.new"
    cp -r "$here/." "$home.new/"
    chown -R root:root "$home.new"
    chmod -R u=rwX,go=rX "$home.new"
    rm -rf "$home"
    mv "$home.new" "$home"
fi
# What somebody added there by hand stays, such as -copies or -strangers.
more=$(sed -n 's/^MORE="\(.*\)"$/\1/p' "$conf" 2> /dev/null || true)
cat > "$conf" << END
# Written by install.sh. Put options of your own into MORE, and run it again. $home/lobby -help lists them.
MORE="$more"
OPTIONS="$options${more:+ $more}"
END
install -m 644 "$home/fistful-server.service" "$unit"
systemctl daemon-reload
systemctl enable --quiet fistful-server
systemctl start fistful-server
for _ in $(seq 50); do
    if [ "$(curl -fsS --noproxy 127.0.0.1 "http://$listen/healthz" 2> /dev/null)" = ok ]; then up=yes; break; fi
    sleep 0.2
done
[ -n "${up:-}" ] || { journalctl -u fistful-server -n 20 --no-pager >&2; stop "It does not answer. Above is what it says."; }
if [ "$way" = tailscale ]; then tailscale serve --bg --https=$https "http://$listen"; fi

cat << END

The server runs, and starts again with this machine. Players reach it at

    $origin

Reports and bans: run this on your own computer, and then open http://$admin there.

    ssh -N -L ${admin##*:}:$admin THIS-MACHINE

It asks for a password, with any user name. To see it here: sudo cat $data/admin-key
What the server does: journalctl -fu fistful-server
END
