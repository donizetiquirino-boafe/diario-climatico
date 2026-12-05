#!/usr/bin/env bash
# Configuração INICIAL do Diário Climático na VPS (rodar uma única vez, como root).
#   bash /var/www/diario-climatico/deploy/setup_vps.sh
# Não mexe em nenhum outro portal: cria banco, usuário, serviço e site nginx próprios.
set -euo pipefail

APP_DIR=/var/www/diario-climatico
PORTA_ARQ=$APP_DIR/.porta   # porta escolhida fica gravada aqui (o deploy lê deste arquivo)
DOMINIO=clima.fazboafe.com.br
DB_NOME=diario_climatico
DB_USER=clima
SERVICO=diario-climatico

echo "== 1/6 Escolhendo porta"
if [ -f "$PORTA_ARQ" ]; then
  PORTA=$(cat "$PORTA_ARQ")
  echo "Porta já definida anteriormente: $PORTA"
else
  PORTA=""
  for p in $(seq 5010 5099); do
    if ! ss -tln | grep -q ":$p "; then PORTA=$p; break; fi
  done
  [ -n "$PORTA" ] || { echo "ERRO: nenhuma porta livre entre 5010 e 5099"; exit 1; }
  echo "$PORTA" > "$PORTA_ARQ"
  echo "Porta livre escolhida: $PORTA"
fi

echo "== 2/6 Banco MariaDB"
if [ ! -f "$APP_DIR/backend/.env" ]; then
  DB_PASS=$(python3 -c "import secrets;print(secrets.token_urlsafe(24))")
  mysql <<SQL
CREATE DATABASE IF NOT EXISTS $DB_NOME CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER IF NOT EXISTS '$DB_USER'@'localhost' IDENTIFIED BY '$DB_PASS';
ALTER USER '$DB_USER'@'localhost' IDENTIFIED BY '$DB_PASS';
GRANT SELECT, INSERT, UPDATE, DELETE ON $DB_NOME.* TO '$DB_USER'@'localhost';
FLUSH PRIVILEGES;
SQL
fi
mysql "$DB_NOME" < "$APP_DIR/backend/schema.sql"

echo "== 3/6 Ambiente Python"
cd "$APP_DIR/backend"
[ -d venv ] || python3 -m venv venv
./venv/bin/pip install -q --upgrade pip
./venv/bin/pip install -q -r requirements.txt

echo "== 4/6 Arquivo .env"
if [ ! -f .env ]; then
  read -rsp "Defina o PIN de acesso ao sistema: " PIN; echo
  PIN_HASH=$(./venv/bin/python -c "import sys;from werkzeug.security import generate_password_hash as g;print(g(sys.argv[1]))" "$PIN")
  SECRET=$(python3 -c "import secrets;print(secrets.token_hex(32))")
  cat > .env <<ENV
DB_HOST=127.0.0.1
DB_PORT=3306
DB_USER=$DB_USER
DB_PASS=$DB_PASS
DB_NAME=$DB_NOME
SECRET_KEY=$SECRET
PIN_HASH=$PIN_HASH
COOKIE_SECURE=true
ENV
  chown root:www-data .env; chmod 640 .env
  echo ".env criado."
else
  echo ".env já existe — mantido."
fi

echo "== 5/6 Serviço systemd ($SERVICO, porta $PORTA)"
cat > /etc/systemd/system/$SERVICO.service <<UNIT
[Unit]
Description=Diario Climatico (Flask)
After=network.target mariadb.service

[Service]
User=www-data
Group=www-data
WorkingDirectory=$APP_DIR/backend
ExecStart=$APP_DIR/backend/venv/bin/gunicorn -w 2 -b 127.0.0.1:$PORTA app:app
Restart=always

[Install]
WantedBy=multi-user.target
UNIT
systemctl daemon-reload
systemctl enable --now $SERVICO
sleep 2
curl -fsS http://127.0.0.1:$PORTA/api/saude && echo "  <- API respondendo"

echo "== 6/6 Nginx + HTTPS ($DOMINIO)"
cat > /etc/nginx/sites-available/$SERVICO <<NGX
server {
    listen 80;
    server_name $DOMINIO;

    root $APP_DIR/dist;
    index index.html;

    location /api/ {
        proxy_pass http://127.0.0.1:$PORTA;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
    }

    location / {
        try_files \$uri \$uri/ /index.html;
    }
}
NGX
ln -sf /etc/nginx/sites-available/$SERVICO /etc/nginx/sites-enabled/$SERVICO
nginx -t && systemctl reload nginx
certbot --nginx -d $DOMINIO --redirect --non-interactive --agree-tos -m donizetiquirino@gmail.com || \
  echo "AVISO: certbot falhou — confira se o DNS de $DOMINIO aponta para esta VPS e rode: certbot --nginx -d $DOMINIO"

echo
echo "Pronto. Próximo passo: importar os dados do Firebase:"
echo "  cd $APP_DIR/backend && ./venv/bin/python importar_firestore.py"
