# Atualiza a VPS a partir desta cópia local.  Uso (PowerShell, na pasta do projeto):
#   .\deploy\deploy.ps1
# Envia: dist/ (build do React) + backend (sem .env e sem venv) + scripts de deploy.
param([string]$Vps = "root@2.24.89.94")
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)

Write-Host "== Build do frontend" -ForegroundColor Cyan
npm run build
if ($LASTEXITCODE -ne 0) { throw "Build falhou" }

Write-Host "== Empacotando" -ForegroundColor Cyan
if (Test-Path clima_deploy.tgz) { Remove-Item clima_deploy.tgz }
tar -czf clima_deploy.tgz dist backend/app.py backend/importar_firestore.py backend/requirements.txt backend/schema.sql backend/.env.example deploy/setup_vps.sh

Write-Host "== Enviando para $Vps" -ForegroundColor Cyan
scp clima_deploy.tgz "${Vps}:/tmp/clima_deploy.tgz"
$remoto = @'
set -e
mkdir -p /var/www/diario-climatico && cd /var/www/diario-climatico
rm -rf dist
tar -xzf /tmp/clima_deploy.tgz && rm /tmp/clima_deploy.tgz
if systemctl list-unit-files | grep -q '^diario-climatico.service'; then
  ./backend/venv/bin/pip install -q -r backend/requirements.txt
  systemctl restart diario-climatico && sleep 2
  curl -fsS http://127.0.0.1:5009/api/saude && echo "  <- API OK"
else
  echo "Primeira vez: rode na VPS ->  bash /var/www/diario-climatico/deploy/setup_vps.sh"
fi
'@
($remoto -replace "`r", "") | ssh $Vps "bash -s"
if ($LASTEXITCODE -ne 0) { throw "Falha no comando remoto" }
Remove-Item clima_deploy.tgz
Write-Host "== Deploy concluído" -ForegroundColor Green
