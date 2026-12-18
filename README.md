# Diário Climático — versão VPS (branch `vps`)

Registro de temperatura, umidade e chuva da Fazenda Boa Fé.
Frontend React + Vite · Backend Flask + MariaDB · https://clima.fazboafe.com.br

> O sistema antigo (Firebase, https://diario-climatico.web.app) continua na branch `main`
> e na pasta do OneDrive, sem alterações, até a virada final.

## Estrutura
- `src/` — telas React. `src/api/db.js` fala com a API (substituiu o Firebase).
- `public/dashboard.html` — painel executivo (lê `/api/publico/*`, sem login).
- `backend/app.py` — API Flask. Login por usuário e senha (perfis Admin e Operador), bloqueio após 5 erros/15 min.
- `src/pages/Usuarios.jsx` — cadastro de usuários (só Admin). Cada leitura/chuva guarda quem lançou e quem alterou.
- `backend/migracoes/` — alterações do banco, aplicadas automaticamente pelo deploy.
- `backend/criar_admin.py` — cria um admin ou redefine a senha de admin pelo terminal da VPS.
- `backend/schema.sql` — tabelas `leituras`, `chuvas`, `login_falhas`.
- `backend/importar_firestore.py` — copia os dados do Firebase (somente leitura) para o MariaDB.
- `deploy/setup_vps.sh` — configuração inicial na VPS (uma vez).
- `deploy/deploy.ps1` — atualiza a VPS a partir do PC (`npm run deploy`).

## Desenvolvimento local (Windows)
```
npm install
npm run dev
```
Para usar a API da VPS em vez de um Flask local, crie `.env.local` com
`VITE_API_TARGET=https://clima.fazboafe.com.br`.

## Primeira instalação na VPS
1. DNS: registro A `clima` → IP da VPS.
2. No PC: `npm run deploy` (envia os arquivos).
3. Na VPS: `bash /var/www/diario-climatico/deploy/setup_vps.sh`
   e depois `cd /var/www/diario-climatico/backend && ./venv/bin/python criar_admin.py`
4. Na VPS: `cd /var/www/diario-climatico/backend && ./venv/bin/python importar_firestore.py`

## Atualizar a VPS
`npm run deploy`

## Esqueci a senha de admin
Na VPS: `cd /var/www/diario-climatico/backend && ./venv/bin/python criar_admin.py` (mesmo login = redefine a senha).

## Virada final
`./venv/bin/python importar_firestore.py --substituir` (recopia tudo do Firebase) e passar a usar só clima.fazboafe.com.br.

Serviço: `systemctl status diario-climatico` · Porta: ver `/var/www/diario-climatico/.porta` · Pasta: `/var/www/diario-climatico`
