#!/bin/bash
# Installs virtax on the Ubuntu 26.04 server it runs on, then tests it with one small machine.
# Vultr runs it once, as root, on the server's first start (Cloud-Init User Data).
# It also upgrades: run a newer one while no machine runs. An hour later the version before can not come back.
# To run it again: bash /root/virtax/setup.sh      To follow it: tail -f /root/virtax/setup.log
set -euo pipefail

export HOME=/root DEBIAN_FRONTEND=noninteractive
VERSION=0.1.21
RELEASES=https://storage.googleapis.com/virtax-releases
WORK=/root/virtax            # cluster.toml and the cluster's secrets: keep it private
STATUS=$WORK/status

mkdir -p "$WORK" /root/.ssh
chmod 700 "$WORK" /root/.ssh
[ "$0" -ef "$WORK/setup.sh" ] || cp "$0" "$WORK/setup.sh"
exec > >(tee -a "$WORK/setup.log") 2>&1

say() { printf '\n== %s  %s\n' "$(date -u +%H:%M:%S)" "$*"; echo "$*" >"$STATUS"; }
die() { trap - ERR; say "FAILED: $*"; exit 1; }
trap 'die "line $LINENO: $BASH_COMMAND"' ERR

# Show the state at every login.
printf '#!/bin/sh\necho "virtax setup: $(cat %s 2>/dev/null)"\necho "log: %s/setup.log"\n' "$STATUS" "$WORK" >/etc/update-motd.d/99-virtax
chmod 755 /etc/update-motd.d/99-virtax

say "Checking the server"
echo "$(. /etc/os-release; echo "$PRETTY_NAME"), kernel $(uname -r), $(nproc) CPUs, $(free -g | awk '/^Mem/ {print $2}') GB of memory"
[ -e /dev/kvm ] || die "/dev/kvm is missing, so this server can't run virtax"
printf '6.17\n%s\n' "$(uname -r)" | sort -VC || die "the kernel is older than 6.17"
route=$(ip -4 route get 1.1.1.1)
card=$(sed -n 's/.* dev \([^ ]*\).*/\1/p' <<<"$route" | head -1)
at=$(sed -n 's/.* src \([^ ]*\).*/\1/p' <<<"$route" | head -1)
[ -n "$card" ] && [ -n "$at" ] || die "could not read the server's address and network card"
free_gb=$(df --output=avail -BG / | tail -1 | tr -dc 0-9)
pool=64
if [ ! -e /var/lib/virtax/pool.img ] && [ "$free_gb" -lt 80 ]; then pool=$((free_gb - 16)); fi
[ "$pool" -ge 16 ] || die "only $free_gb GB of disk is free"
echo "address $at on $card, $free_gb GB of disk free, $pool GB for virtax's machines"

say "Installing packages"
apt-get -o DPkg::Lock::Timeout=900 update -q
apt-get -o DPkg::Lock::Timeout=900 install -y -q curl python3 openssh-client dkms gcc make "linux-headers-$(uname -r)"

# Strict reverse-path checks would drop what virtax's machines send out.
echo "net.ipv4.conf.all.rp_filter = 2" >/etc/sysctl.d/61-rp-filter.conf
sysctl -q -p /etc/sysctl.d/61-rp-filter.conf

# With ufw on, let virtax's traffic through. Port 7400, the API, stays closed to the internet: use vx on the server.
if command -v ufw >/dev/null && [[ $(ufw status) == *"Status: active"* ]]; then
    say "Opening virtax's ports in ufw"
    for rule in "allow 22/tcp" "allow 80/tcp" "allow 443/tcp" "allow 30000:32767/tcp" "allow 30000:32767/udp" \
        "allow in on vx-ing" "allow from 10.64.0.0/10" "route allow in on vx-ing" "route allow out on vx-ing" \
        "route allow from 10.64.0.0/10" "route allow to 10.64.0.0/10"; do
        # shellcheck disable=SC2086
        ufw $rule
    done
fi

# virtax-install works over SSH, so the server gets a key that opens only itself, from itself.
key=/root/.ssh/virtax_self
[ -e "$key" ] || ssh-keygen -q -t ed25519 -N "" -C virtax-self -f "$key"
touch /root/.ssh/authorized_keys /root/.ssh/config
grep -q " virtax-self$" /root/.ssh/authorized_keys ||
    echo "from=\"$at,127.0.0.1\" $(cat "$key.pub")" >>/root/.ssh/authorized_keys
grep -q "^Host virtax-self$" /root/.ssh/config ||
    printf '\nHost virtax-self\n    HostName %s\n    User root\n    IdentityFile %s\n    IdentitiesOnly yes\n    StrictHostKeyChecking accept-new\n' "$at" "$key" >>/root/.ssh/config
ssh -o BatchMode=yes virtax-self 'sudo -n true'

cd "$WORK"
cat >cluster.toml <<TOML
[release]
url = "$RELEASES"
version = "$VERSION"

[cluster]
ssh = "virtax-self"
at = "$at"
name_servers = ["1.1.1.1", "8.8.8.8"]

[[cluster.ranges]]
name = "ports"
use = "ports"
blocks = ["$at/32"]
only = [{ from = 30000, to = 32767 }]

[[cluster.ranges]]
name = "hosts"
use = "hosts"
blocks = ["$at/32"]

[cluster.worker]
outside = "$card"

[[control]]
name = "ctl-0"

[[worker]]
name = "worker-0"

[worker.storage.pools.local]
file = "/var/lib/virtax/pool.img"
size = "${pool}GiB"

[[ingress]]
name = "ingress-0"
addresses = ["$at"]
TOML

say "Installing virtax $VERSION"
curl -fsSL "$RELEASES/install-virtax-install.sh" | VIRTAX_VERSION=$VERSION VIRTAX_INSTALL_DIR=$WORK sh
./virtax-install up cluster.toml --dry-run
./virtax-install up cluster.toml
curl -fsSL "$RELEASES/install-vx.sh" | VIRTAX_VERSION=$VERSION sh
install -m 600 /dev/null /root/.virtax-env
printf 'export PATH="$HOME/.local/bin:$PATH"\nexport VIRTAX_API=%s\nexport VIRTAX_API_KEY=%s\n' "$at" "$(cat .virtax-state/api-key)" >/root/.virtax-env
grep -qxF ". ~/.virtax-env" /root/.bashrc || echo ". ~/.virtax-env" >>/root/.bashrc
. /root/.virtax-env
vx node list

say "Testing virtax with a small machine"
name=check-$$
id() { python3 -c 'import json, sys; print(json.load(sys.stdin)["id"])'; }
network=$(vx network create --name "$name" --json | id)
disk=$(vx disk from-image docker.io/library/busybox:1.37 --name "$name" --json | id)
timeout 300 vx disk wait "$disk"
machine=$(vx machine create "$disk" --name "$name" --net "eth0=$network" --json -- sleep 3600 | id)
timeout 120 vx machine wait "$machine" running
vx machine exec "$machine" -- uname -a
timeout 60 vx machine exec "$machine" -- wget -q -O /dev/null http://example.com
vx machine stop "$machine"
timeout 120 vx machine wait "$machine" stopped
vx machine remove "$machine"
vx disk remove "$disk"
vx network remove "$network"

say "READY: virtax works on this server. A test machine started, ran a command and reached the internet."
