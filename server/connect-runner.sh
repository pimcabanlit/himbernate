#!/bin/bash
# Connects the server to this repo, so that a push to run/... runs server/job here, as root (docs/setup.md).
# Asks for the one-time token from https://github.com/pimcabanlit/himbernate/settings/actions/runners/new
set -euo pipefail
version=2.339.0
sha256=f0838d46be1acab720e7d01fdb60ff7b3b5b6c763c3de9d045aadfcbbb4a1599
mkdir -p /opt/runner
cd /opt/runner
if [ ! -e config.sh ]; then
    curl -fsSL -o runner.tar.gz "https://github.com/actions/runner/releases/download/v$version/actions-runner-linux-x64-$version.tar.gz"
    echo "$sha256  runner.tar.gz" | sha256sum --check --quiet
    tar xzf runner.tar.gz
    rm runner.tar.gz
    DEBIAN_FRONTEND=noninteractive NEEDRESTART_MODE=l ./bin/installdependencies.sh >/dev/null
fi
token=
until [ -n "$token" ]; do
    read -rsp "Paste the token, then press Enter (it stays hidden): " token </dev/tty
    echo
done
export RUNNER_ALLOW_RUNASROOT=1
./config.sh --unattended --replace --url https://github.com/pimcabanlit/himbernate --token "$token" --name virtax-1 --labels himbernate
./svc.sh install root
./svc.sh start
echo "CONNECTED"
