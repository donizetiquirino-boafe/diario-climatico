"""Diário Climático — API Flask + MariaDB (substitui o Firebase)."""
import os
from datetime import date, datetime, timedelta
from decimal import Decimal
from functools import wraps

import pymysql
from dotenv import load_dotenv
from flask import Flask, jsonify, request, session, g
from werkzeug.security import check_password_hash

load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))

app = Flask(__name__)
app.config.update(
    SECRET_KEY=os.environ["SECRET_KEY"],
    SESSION_COOKIE_NAME="clima_sess",
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.getenv("COOKIE_SECURE", "true").lower() == "true",
    PERMANENT_SESSION_LIFETIME=timedelta(days=30),
)

TURNOS = {"manha", "tarde", "noite"}
MAX_FALHAS, JANELA_MIN = 5, 15   # 5 PINs errados em 15 min bloqueia o IP


# ── banco ─────────────────────────────────────────────────────────
def db():
    if "db" not in g:
        g.db = pymysql.connect(
            host=os.getenv("DB_HOST", "127.0.0.1"), port=int(os.getenv("DB_PORT", 3306)),
            user=os.environ["DB_USER"], password=os.environ["DB_PASS"],
            database=os.environ["DB_NAME"], charset="utf8mb4",
            cursorclass=pymysql.cursors.DictCursor, autocommit=True,
        )
    return g.db


@app.teardown_appcontext
def _fecha(_exc):
    conn = g.pop("db", None)
    if conn:
        conn.close()


def q(sql, args=None, one=False):
    with db().cursor() as cur:
        cur.execute(sql, args)
        return cur.fetchone() if one else cur.fetchall()


def ser(row):
    """Converte tipos do MariaDB para JSON igual ao formato antigo do Firestore."""
    out = {}
    for k, v in row.items():
        if isinstance(v, Decimal):
            v = float(v)
        elif isinstance(v, (date, datetime)):
            v = v.isoformat() if isinstance(v, datetime) else v.strftime("%Y-%m-%d")
        out[k] = v
    return out


def num(v):
    return None if v in (None, "") else float(v)


# ── autenticação (PIN validado no servidor) ───────────────────────
def ip():
    return request.headers.get("X-Real-IP") or request.remote_addr


def login_required(f):
    @wraps(f)
    def w(*a, **kw):
        if not session.get("ok"):
            return jsonify(erro="não autenticado"), 401
        return f(*a, **kw)
    return w


@app.post("/api/login")
def login():
    falhas = q("SELECT COUNT(*) n FROM login_falhas WHERE ip=%s AND quando > NOW() - INTERVAL %s MINUTE",
               (ip(), JANELA_MIN), one=True)["n"]
    if falhas >= MAX_FALHAS:
        return jsonify(erro=f"Muitas tentativas. Aguarde {JANELA_MIN} minutos."), 429
    pin = (request.get_json(silent=True) or {}).get("pin", "")
    if pin and check_password_hash(os.environ["PIN_HASH"], pin):
        session.clear()
        session.permanent = True
        session["ok"] = True
        q("DELETE FROM login_falhas WHERE ip=%s", (ip(),))
        return jsonify(ok=True)
    q("INSERT INTO login_falhas (ip) VALUES (%s)", (ip(),))
    return jsonify(erro="PIN incorreto"), 401


@app.post("/api/logout")
def logout():
    session.clear()
    return jsonify(ok=True)


@app.get("/api/sessao")
def sessao():
    return jsonify(ok=bool(session.get("ok")))


# ── leituras (temperatura / umidade) ──────────────────────────────
COLS_L = "data, turno, temp, temp_umida, umidade, temp_max, temp_min, observacao, atualizado_em AS atualizadoEm"


@app.get("/api/leituras")
@login_required
def listar_leituras():
    d = request.args.get("data")
    if d:
        rows = q(f"SELECT {COLS_L} FROM leituras WHERE data=%s", (d,))
    else:
        rows = q(f"SELECT {COLS_L} FROM leituras ORDER BY data DESC")
    return jsonify([ser(r) for r in rows])


@app.put("/api/leituras/<data>/<turno>")
@login_required
def salvar_leitura(data, turno):
    if turno not in TURNOS:
        return jsonify(erro="turno inválido"), 400
    b = request.get_json() or {}
    q("""INSERT INTO leituras (data, turno, temp, temp_umida, umidade, temp_max, temp_min, observacao)
         VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
         ON DUPLICATE KEY UPDATE temp=VALUES(temp), temp_umida=VALUES(temp_umida), umidade=VALUES(umidade),
           temp_max=VALUES(temp_max), temp_min=VALUES(temp_min), observacao=VALUES(observacao)""",
      (data, turno, num(b.get("temp")), num(b.get("temp_umida")), num(b.get("umidade")),
       num(b.get("temp_max")), num(b.get("temp_min")), b.get("observacao") or ""))
    return jsonify(ok=True)


@app.delete("/api/leituras/<data>/<turno>")
@login_required
def deletar_leitura(data, turno):
    q("DELETE FROM leituras WHERE data=%s AND turno=%s", (data, turno))
    return jsonify(ok=True)


# ── chuvas ────────────────────────────────────────────────────────
COLS_C = "id, data, hora, mm, obs, criado_em AS criadoEm"


@app.get("/api/chuvas")
@login_required
def listar_chuvas():
    d = request.args.get("data")
    if d:
        rows = q(f"SELECT {COLS_C} FROM chuvas WHERE data=%s ORDER BY hora DESC", (d,))
    else:
        rows = q(f"SELECT {COLS_C} FROM chuvas ORDER BY data DESC, hora DESC")
    return jsonify([ser(r) for r in rows])


@app.post("/api/chuvas")
@login_required
def criar_chuva():
    b = request.get_json() or {}
    if not b.get("data") or num(b.get("mm")) is None:
        return jsonify(erro="data e mm são obrigatórios"), 400
    q("INSERT INTO chuvas (data, hora, mm, obs) VALUES (%s,%s,%s,%s)",
      (b["data"], b.get("hora") or "07:00", num(b["mm"]), b.get("obs") or ""))
    return jsonify(ok=True), 201


@app.put("/api/chuvas/<int:cid>")
@login_required
def atualizar_chuva(cid):
    b = request.get_json() or {}
    q("UPDATE chuvas SET hora=%s, mm=%s, obs=%s WHERE id=%s",
      (b.get("hora"), num(b.get("mm")), b.get("obs") or "", cid))
    return jsonify(ok=True)


@app.delete("/api/chuvas/<int:cid>")
@login_required
def deletar_chuva(cid):
    q("DELETE FROM chuvas WHERE id=%s", (cid,))
    return jsonify(ok=True)


# ── leitura pública (dashboard.html, igual ao comportamento atual) ─
@app.get("/api/publico/leituras")
def pub_leituras():
    return jsonify([ser(r) for r in q(f"SELECT {COLS_L} FROM leituras ORDER BY data DESC")])


@app.get("/api/publico/chuvas")
def pub_chuvas():
    return jsonify([ser(r) for r in q("SELECT data, hora, mm, obs FROM chuvas ORDER BY data DESC, hora DESC")])


@app.get("/api/saude")
def saude():
    q("SELECT 1", one=True)
    return jsonify(ok=True)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.getenv("PORT", 5009)), debug=True)
