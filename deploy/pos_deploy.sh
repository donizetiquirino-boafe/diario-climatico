#!/usr/bin/env bash
# Executado na VPS pelo deploy.ps1, depois de extrair o pacote.
set -e
cd /var/www/diario-climatico
if systemctl list-unit-files | grep -q '^diario-climatico.service'; then
  for f in backend/migracoes/*.sql; do mysql diario_climatico < "$f"; done   # migrações (idempotentes)
  ./backend/venv/bin/pip install -q -r backend/requirements.txt
  systemctl restart diario-climatico && sleep 2
  curl -fsS http://127.0.0.1:$(cat .porta)/api/saude && echo "  <- API OK"
else
  echo "Primeira vez: rode na VPS ->  bash /var/www/diario-climatico/deploy/setup_vps.sh"
fi
