#!/usr/bin/env bash
# Pregătește un server Ubuntu 24.04 sau Debian 12 pentru Radar Deals. Nu pornește botul: pornirea o faci tu, după pașii din deploy/README.md.
set -euo pipefail
REPO="${REPO:-git@github.com:valentinT112/Radar-deals.git}"
[ "$(id -u)" = 0 ] || { echo "Rulează cu sudo."; exit 1; }
apt-get update -q && apt-get install -y -q sudo git python3-venv ca-certificates ufw unattended-upgrades
ufw allow OpenSSH >/dev/null && ufw --force enable >/dev/null          # botul nu ascultă pe niciun port; rămâne deschis doar SSH
id radar >/dev/null 2>&1 || useradd --system --create-home --home-dir /home/radar --shell /usr/sbin/nologin radar
install -d -o radar -g radar -m 700 /home/radar/.ssh
if [ ! -f /home/radar/.ssh/id_ed25519 ]; then
  sudo -u radar ssh-keygen -q -t ed25519 -N "" -C "radar-server" -f /home/radar/.ssh/id_ed25519
  sudo -u radar sh -c 'ssh-keyscan -t ed25519 github.com > /home/radar/.ssh/known_hosts 2>/dev/null'
fi
if [ ! -f /etc/radar.env ]; then
  install -m 600 /dev/null /etc/radar.env
  printf 'TELEGRAM_TOKEN=\nTELEGRAM_CHAT_ID=\nTWOP_EMAIL=\nTWOP_PASSWORD=\nPROFITSHARE_USER=\nPROFITSHARE_KEY=\n' > /etc/radar.env
fi
if sudo -u radar git ls-remote "$REPO" >/dev/null 2>&1; then
  [ -d /opt/radar/.git ] || { install -d -o radar -g radar /opt/radar; sudo -u radar git clone -q "$REPO" /opt/radar; }
  sudo -u radar python3 -m venv /opt/radar/.venv && sudo -u radar /opt/radar/.venv/bin/pip install -q -r /opt/radar/requirements.txt
  install -m 644 /opt/radar/deploy/radar.service /etc/systemd/system/radar.service && systemctl daemon-reload
  echo "Gata. Completează /etc/radar.env, apoi urmează pasul 4 din deploy/README.md."
else
  echo "GitHub nu cunoaște încă serverul. Adaugă cheia de mai jos la Settings → Deploy keys, cu „Allow write access”, apoi rulează din nou scriptul:"
  cat /home/radar/.ssh/id_ed25519.pub
fi
