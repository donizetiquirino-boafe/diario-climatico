#!/usr/bin/env bash
# Executado na VPS pelo deploy.ps1, depois de extrair o pacote.
set -e
cd /var/www/diario-climatico
if systemctl list-unit-files | grep -q '^diario-climatico.service'; then
  for f in backend/migracoes/*.sql; do mysql diario_climatico < "$f"; done   # migrações (idempotentes)
  ./backend/venv/bin/pip install -q -r backend/requirements.txt
  # envio mensal da planilha por e-mail: roda de hora em hora; o script só envia no 1º dia útil a partir das 10:00
  CRON_REL='5 * * * * cd /var/www/diario-climatico/backend && ./venv/bin/python relatorio_mensal.py --automatico >> /var/log/clima_relatorio.log 2>&1'
  # aviso de novo apontamento de chuva: a cada minuto (espera 2 min sem alteração e manda um aviso só)
  CRON_AVI='* * * * * cd /var/www/diario-climatico/backend && ./venv/bin/python avisos.py >> /var/log/clima_avisos.log 2>&1'
  ( crontab -l 2>/dev/null | grep -v -e 'relatorio_mensal.py' -e 'avisos.py'; echo "$CRON_REL"; echo "$CRON_AVI" ) | crontab -
  systemctl restart diario-climatico && sleep 2
  curl -fsS http://127.0.0.1:$(cat .porta)/api/saude && echo "  <- API OK"
else
  echo "Primeira vez: rode na VPS ->  bash /var/www/diario-climatico/deploy/setup_vps.sh"
fi
