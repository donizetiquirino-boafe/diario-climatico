"""Copia leituras e chuvas do Firebase (somente LEITURA) para o MariaDB.

Uso (na VPS, dentro de /var/www/diario-climatico/backend com o venv ativo):
    python importar_firestore.py              # insere/atualiza (não duplica)
    python importar_firestore.py --substituir # apaga as tabelas e copia tudo de novo (usar na virada final)

O Firebase NÃO é alterado: o script só faz GET na API pública do Firestore.
"""
import os
import sys

import pymysql
import requests
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))

API_KEY = "AIzaSyDQ6KC0RAvA0xaxGqCYVRX3f2QRw3FE7ZU"
PROJECT = "diario-climatico"
OWNER = "IKgOWOLPuCRMvKNur6OH4fiE9ng1"
BASE = f"https://firestore.googleapis.com/v1/projects/{PROJECT}/databases/(default)/documents"


def valor(f):
    if f is None or "nullValue" in f:
        return None
    for k in ("stringValue", "doubleValue", "integerValue", "booleanValue", "timestampValue"):
        if k in f:
            v = f[k]
            return float(v) if k == "integerValue" else v
    return None


def baixar(colecao):
    docs, token = [], None
    while True:
        params = {"key": API_KEY, "pageSize": 300}
        if token:
            params["pageToken"] = token
        r = requests.get(f"{BASE}/{colecao}", params=params, timeout=60)
        r.raise_for_status()
        j = r.json()
        docs += j.get("documents", [])
        token = j.get("nextPageToken")
        if not token:
            break
    out = []
    for d in docs:
        campos = {k: valor(v) for k, v in d.get("fields", {}).items()}
        if campos.get("uid") != OWNER:
            continue
        campos["_id"] = d["name"].rsplit("/", 1)[-1]
        out.append(campos)
    return out


def main():
    substituir = "--substituir" in sys.argv
    leituras, chuvas = baixar("leituras"), baixar("chuvas")
    print(f"Firebase: {len(leituras)} leituras, {len(chuvas)} chuvas")

    conn = pymysql.connect(host=os.getenv("DB_HOST", "127.0.0.1"), port=int(os.getenv("DB_PORT", 3306)),
                           user=os.environ["DB_USER"], password=os.environ["DB_PASS"],
                           database=os.environ["DB_NAME"], charset="utf8mb4")
    try:
        with conn.cursor() as cur:
            if substituir:
                cur.execute("DELETE FROM leituras")
                cur.execute("DELETE FROM chuvas")
                print("Tabelas limpas (--substituir).")
            for r in leituras:
                if not r.get("data") or r.get("turno") not in ("manha", "tarde", "noite"):
                    print("  ignorada (sem data/turno):", r["_id"])
                    continue
                cur.execute(
                    """INSERT INTO leituras (data, turno, temp, temp_umida, umidade, temp_max, temp_min, observacao)
                       VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
                       ON DUPLICATE KEY UPDATE temp=VALUES(temp), temp_umida=VALUES(temp_umida),
                         umidade=VALUES(umidade), temp_max=VALUES(temp_max), temp_min=VALUES(temp_min),
                         observacao=VALUES(observacao)""",
                    (r["data"], r["turno"], r.get("temp"), r.get("temp_umida"), r.get("umidade"),
                     r.get("temp_max"), r.get("temp_min"), r.get("observacao") or ""))
            for r in chuvas:
                if not r.get("data") or r.get("mm") is None:
                    print("  ignorada (sem data/mm):", r["_id"])
                    continue
                criado = (r.get("criadoEm") or "")[:19].replace("T", " ") or None
                cur.execute(
                    """INSERT INTO chuvas (data, hora, mm, obs, firestore_id, criado_em)
                       VALUES (%s,%s,%s,%s,%s,COALESCE(%s, NOW()))
                       ON DUPLICATE KEY UPDATE data=VALUES(data), hora=VALUES(hora), mm=VALUES(mm), obs=VALUES(obs)""",
                    (r["data"], r.get("hora") or "07:00", r["mm"], r.get("obs") or "", r["_id"], criado))
            cur.execute("SELECT COUNT(*) FROM leituras"); nl = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*), ROUND(SUM(mm),1) FROM chuvas"); nc, tot = cur.fetchone()
        conn.commit()
        print(f"MariaDB: {nl} leituras, {nc} chuvas ({tot} mm no total)")
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    main()
