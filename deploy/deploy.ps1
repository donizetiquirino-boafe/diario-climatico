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
tar -czf clima_deploy.tgz dist backend/app.py backend/relatorio_mensal.py backend/avisos.py backend/whatsapp.py backend/importar_firestore.py backend/requirements.txt backend/schema.sql backend/migracoes backend/criar_admin.py backend/.env.example deploy/setup_vps.sh deploy/pos_deploy.sh

Write-Host "== Enviando para $Vps" -ForegroundColor Cyan
scp clima_deploy.tgz "${Vps}:/tmp/clima_deploy.tgz"
$cmd = "mkdir -p /var/www/diario-climatico && cd /var/www/diario-climatico && rm -rf dist && tar --no-same-owner --warning=no-unknown-keyword -xzf /tmp/clima_deploy.tgz && rm /tmp/clima_deploy.tgz && bash deploy/pos_deploy.sh"
ssh $Vps $cmd
if ($LASTEXITCODE -ne 0) { throw "Falha no comando remoto" }
Remove-Item clima_deploy.tgz
Write-Host "== Deploy concluído" -ForegroundColor Green
