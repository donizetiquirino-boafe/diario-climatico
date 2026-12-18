"""Cria (ou redefine a senha de) um usuário ADMIN pelo terminal da VPS.

    cd /var/www/diario-climatico/backend && ./venv/bin/python criar_admin.py

Use para criar o primeiro admin ou se esquecer a senha de admin.
"""
import getpass
import os

import pymysql
from dotenv import load_dotenv
from werkzeug.security import generate_password_hash

load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))

usuario = input("Usuário (login): ").strip().lower()
nome = input("Nome: ").strip() or usuario
senha = getpass.getpass("Senha: ")
if len(senha) < 6:
    raise SystemExit("A senha precisa ter pelo menos 6 caracteres.")
if senha != getpass.getpass("Repita a senha: "):
    raise SystemExit("As senhas não conferem.")

conn = pymysql.connect(host=os.getenv("DB_HOST", "127.0.0.1"), port=int(os.getenv("DB_PORT", 3306)),
                       user=os.environ["DB_USER"], password=os.environ["DB_PASS"],
                       database=os.environ["DB_NAME"], charset="utf8mb4", autocommit=True)
with conn.cursor() as cur:
    cur.execute("""INSERT INTO usuarios (usuario, nome, senha_hash, perfil, ativo)
                   VALUES (%s,%s,%s,'admin',1)
                   ON DUPLICATE KEY UPDATE nome=VALUES(nome), senha_hash=VALUES(senha_hash),
                     perfil='admin', ativo=1""",
                (usuario, nome, generate_password_hash(senha)))
conn.close()
print(f"Admin '{usuario}' pronto.")
