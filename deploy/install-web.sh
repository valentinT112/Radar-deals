#!/usr/bin/env bash
# Instalează platforma web pe Ubuntu 24.04 sau Debian 12: sudo bash deploy/install-web.sh [adresa]
# Fără adresă proprie folosește <ip>.sslip.io, gratuit, cu certificat HTTPS adevărat.
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "Rulează cu sudo."; exit 1; }
SRC="${SRC:-https://github.com/valentinT112/Radar-deals.git}"                # de aici citește codul și memoria criptată
PUSH="${PUSH:-git@github.com:valentinT112/Radar-deals.git}"                 # aici trimite registrul criptat, cu cheia serverului
export DEBIAN_FRONTEND=noninteractive
cd /                                                                        # utilizatorul „radar” nu poate intra în dosarul din care ai pornit scriptul
apt-get update -q && apt-get install -y -q sudo git curl python3-venv ca-certificates ufw unattended-upgrades caddy
HOST="${1:-$(curl -fs4 https://api.ipify.org | tr . -).sslip.io}"
ufw allow OpenSSH >/dev/null && ufw allow 80/tcp >/dev/null && ufw allow 443/tcp >/dev/null && ufw --force enable >/dev/null
id radar >/dev/null 2>&1 || useradd --system --create-home --home-dir /home/radar --shell /usr/sbin/nologin radar
install -d -o radar -g radar -m 700 /home/radar/.ssh
if [ ! -f /home/radar/.ssh/id_ed25519 ]; then
  sudo -u radar ssh-keygen -q -t ed25519 -N "" -C "radar-server" -f /home/radar/.ssh/id_ed25519
  sudo -u radar sh -c 'ssh-keyscan -t ed25519 github.com > /home/radar/.ssh/known_hosts 2>/dev/null'
fi
[ -d /opt/radar-web/.git ] || { install -d -o radar -g radar /opt/radar-web; sudo -u radar git clone -q "$SRC" /opt/radar-web; }
sudo -u radar git -C /opt/radar-web remote set-url --push origin "$PUSH"
cd /opt/radar-web
sudo -u radar python3 -m venv .venv && sudo -u radar .venv/bin/pip install -q -r requirements-web.txt
if [ ! -f /etc/radar-web.env ]; then
  install -m 600 /dev/null /etc/radar-web.env
  printf 'TELEGRAM_TOKEN=\n' > /etc/radar-web.env
fi
install -m 644 deploy/radar-web.service deploy/radar-web-update.service deploy/radar-web-update.timer /etc/systemd/system/
printf '%s {\n\tencode gzip\n\treverse_proxy 127.0.0.1:8700\n}\n' "$HOST" > /etc/caddy/Caddyfile
systemctl daemon-reload && systemctl enable -q --now radar-web-update.timer && { systemctl restart caddy || { sleep 5; systemctl reset-failed caddy; systemctl restart caddy; } || { journalctl -u caddy -n 15 --no-pager -o cat; ss -ltnp | grep -E ':(80|443|2019) ' || true; exit 1; }; }
echo "Instalat pentru https://$HOST"
if grep -q '^TELEGRAM_TOKEN=.' /etc/radar-web.env; then
  systemctl enable -q radar-web && systemctl restart radar-web
  echo "Codul pentru prima parolă: sudo journalctl -u radar-web | grep Cod"
else
  echo "Mai sunt doi pași: 1) pune TELEGRAM_TOKEN în /etc/radar-web.env; 2) adaugă cheia de mai jos pe GitHub, la Settings → Deploy keys, cu „Allow write access”. Apoi rulează din nou scriptul."
  cat /home/radar/.ssh/id_ed25519.pub
fi
