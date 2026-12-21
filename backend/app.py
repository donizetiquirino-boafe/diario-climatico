"""Diário Climático — API Flask + MariaDB (substitui o Firebase). Login por usuário e senha."""
import json
import os
import re
from datetime import date, datetime, timedelta
from decimal import Decimal
from functools import wraps

import pymysql
from dotenv import load_dotenv
from flask import Flask, jsonify, request, session, g
from werkzeug.security import check_password_hash, generate_password_hash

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
MAX_FALHAS, JANELA_MIN = 5, 15   # 5 senhas erradas em 15 min bloqueia o IP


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


# ── autenticação (usuário + senha) ────────────────────────────────
PERFIS = {"admin", "operador"}
RE_USUARIO = re.compile(r"^[a-z0-9._-]{3,40}$")


def ip():
    return request.headers.get("X-Real-IP") or request.remote_addr


def usuario_atual():
    """Usuário da sessão, conferido no banco a cada requisição (desativado = sai na hora)."""
    if "usuario" not in g:
        uid = session.get("uid")
        g.usuario = None
        if uid:
            g.usuario = q("SELECT id, usuario, nome, perfil FROM usuarios WHERE id=%s AND ativo=1", (uid,), one=True)
            if not g.usuario:
                session.clear()
    return g.usuario


def login_required(f):
    @wraps(f)
    def w(*a, **kw):
        if not usuario_atual():
            return jsonify(erro="não autenticado"), 401
        return f(*a, **kw)
    return w


def admin_required(f):
    @wraps(f)
    @login_required
    def w(*a, **kw):
        if usuario_atual()["perfil"] != "admin":
            return jsonify(erro="acesso restrito ao administrador"), 403
        return f(*a, **kw)
    return w


def quem():
    return usuario_atual()["nome"]


@app.post("/api/login")
def login():
    falhas = q("SELECT COUNT(*) n FROM login_falhas WHERE ip=%s AND quando > NOW() - INTERVAL %s MINUTE",
               (ip(), JANELA_MIN), one=True)["n"]
    if falhas >= MAX_FALHAS:
        return jsonify(erro=f"Muitas tentativas. Aguarde {JANELA_MIN} minutos."), 429
    b = request.get_json(silent=True) or {}
    login_ = (b.get("usuario") or "").strip().lower()
    senha = b.get("senha") or ""
    u = q("SELECT id, usuario, nome, perfil, senha_hash, ativo FROM usuarios WHERE usuario=%s", (login_,), one=True)
    if u and u["ativo"] and check_password_hash(u["senha_hash"], senha):
        session.clear()
        session.permanent = True
        session["uid"] = u["id"]
        q("DELETE FROM login_falhas WHERE ip=%s", (ip(),))
        q("UPDATE usuarios SET ultimo_acesso=NOW() WHERE id=%s", (u["id"],))
        return jsonify(ok=True, usuario={k: u[k] for k in ("id", "usuario", "nome", "perfil")})
    q("INSERT INTO login_falhas (ip) VALUES (%s)", (ip(),))
    if u and not u["ativo"] and check_password_hash(u["senha_hash"], senha):
        return jsonify(erro="Usuário desativado. Fale com o administrador."), 401
    return jsonify(erro="Usuário ou senha incorretos"), 401


@app.post("/api/logout")
def logout():
    session.clear()
    return jsonify(ok=True)


@app.get("/api/sessao")
def sessao():
    u = usuario_atual()
    return jsonify(ok=bool(u), usuario=u)


@app.put("/api/minha-senha")
@login_required
def minha_senha():
    b = request.get_json() or {}
    u = q("SELECT senha_hash FROM usuarios WHERE id=%s", (usuario_atual()["id"],), one=True)
    if not check_password_hash(u["senha_hash"], b.get("atual") or ""):
        return jsonify(erro="Senha atual incorreta"), 400
    nova = b.get("nova") or ""
    if len(nova) < 6:
        return jsonify(erro="A nova senha precisa ter pelo menos 6 caracteres"), 400
    q("UPDATE usuarios SET senha_hash=%s WHERE id=%s", (generate_password_hash(nova), usuario_atual()["id"]))
    return jsonify(ok=True)


# ── cadastro de usuários (só admin) ───────────────────────────────
COLS_U = "id, usuario, nome, perfil, ativo, criado_em AS criadoEm, ultimo_acesso AS ultimoAcesso"


def admins_ativos(excluir_id=None):
    return q("SELECT COUNT(*) n FROM usuarios WHERE perfil='admin' AND ativo=1 AND id<>%s",
             (excluir_id or 0,), one=True)["n"]


@app.get("/api/usuarios")
@admin_required
def listar_usuarios():
    rows = q(f"SELECT {COLS_U} FROM usuarios ORDER BY ativo DESC, nome")
    return jsonify([ser(r) | {"ativo": bool(r["ativo"])} for r in rows])


@app.post("/api/usuarios")
@admin_required
def criar_usuario():
    b = request.get_json() or {}
    login_ = (b.get("usuario") or "").strip().lower()
    nome = (b.get("nome") or "").strip()
    senha = b.get("senha") or ""
    perfil = b.get("perfil") or "operador"
    if not RE_USUARIO.match(login_):
        return jsonify(erro="Usuário: 3 a 40 caracteres, só letras minúsculas, números, ponto, hífen ou _"), 400
    if not nome:
        return jsonify(erro="Informe o nome"), 400
    if len(senha) < 6:
        return jsonify(erro="A senha precisa ter pelo menos 6 caracteres"), 400
    if perfil not in PERFIS:
        return jsonify(erro="Perfil inválido"), 400
    if q("SELECT 1 FROM usuarios WHERE usuario=%s", (login_,), one=True):
        return jsonify(erro=f"O usuário '{login_}' já existe"), 400
    q("INSERT INTO usuarios (usuario, nome, senha_hash, perfil) VALUES (%s,%s,%s,%s)",
      (login_, nome, generate_password_hash(senha), perfil))
    return jsonify(ok=True), 201


@app.put("/api/usuarios/<int:uid>")
@admin_required
def editar_usuario(uid):
    alvo = q("SELECT id, perfil, ativo FROM usuarios WHERE id=%s", (uid,), one=True)
    if not alvo:
        return jsonify(erro="Usuário não encontrado"), 404
    b = request.get_json() or {}
    nome = (b.get("nome") or "").strip()
    perfil = b.get("perfil") or alvo["perfil"]
    ativo = bool(b.get("ativo", alvo["ativo"]))
    if not nome:
        return jsonify(erro="Informe o nome"), 400
    if perfil not in PERFIS:
        return jsonify(erro="Perfil inválido"), 400
    eu = uid == usuario_atual()["id"]
    if eu and (perfil != "admin" or not ativo):
        return jsonify(erro="Você não pode tirar seu próprio acesso de administrador nem se desativar"), 400
    if alvo["perfil"] == "admin" and (perfil != "admin" or not ativo) and admins_ativos(uid) == 0:
        return jsonify(erro="É preciso manter pelo menos um administrador ativo"), 400
    senha = b.get("senha") or ""
    if senha and len(senha) < 6:
        return jsonify(erro="A senha precisa ter pelo menos 6 caracteres"), 400
    q("UPDATE usuarios SET nome=%s, perfil=%s, ativo=%s WHERE id=%s", (nome, perfil, int(ativo), uid))
    if senha:
        q("UPDATE usuarios SET senha_hash=%s WHERE id=%s", (generate_password_hash(senha), uid))
    return jsonify(ok=True)


@app.delete("/api/usuarios/<int:uid>")
@admin_required
def excluir_usuario(uid):
    if uid == usuario_atual()["id"]:
        return jsonify(erro="Você não pode excluir o próprio usuário"), 400
    alvo = q("SELECT perfil, ativo FROM usuarios WHERE id=%s", (uid,), one=True)
    if not alvo:
        return jsonify(erro="Usuário não encontrado"), 404
    if alvo["perfil"] == "admin" and alvo["ativo"] and admins_ativos(uid) == 0:
        return jsonify(erro="É preciso manter pelo menos um administrador ativo"), 400
    q("DELETE FROM usuarios WHERE id=%s", (uid,))
    return jsonify(ok=True)


# ── leituras (temperatura / umidade) ──────────────────────────────
COLS_L = ("data, turno, temp, temp_umida, umidade, temp_max, temp_min, observacao, atualizado_em AS atualizadoEm, "
          "criado_por AS criadoPor, alterado_por AS alteradoPor")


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
    q("""INSERT INTO leituras (data, turno, temp, temp_umida, umidade, temp_max, temp_min, observacao, criado_por)
         VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
         ON DUPLICATE KEY UPDATE temp=VALUES(temp), temp_umida=VALUES(temp_umida), umidade=VALUES(umidade),
           temp_max=VALUES(temp_max), temp_min=VALUES(temp_min), observacao=VALUES(observacao),
           alterado_por=%s""",
      (data, turno, num(b.get("temp")), num(b.get("temp_umida")), num(b.get("umidade")),
       num(b.get("temp_max")), num(b.get("temp_min")), b.get("observacao") or "", quem(), quem()))
    return jsonify(ok=True)


@app.delete("/api/leituras/<data>/<turno>")
@login_required
def deletar_leitura(data, turno):
    q("DELETE FROM leituras WHERE data=%s AND turno=%s", (data, turno))
    return jsonify(ok=True)


# ── chuvas ────────────────────────────────────────────────────────
COLS_C = "id, data, hora, mm, obs, criado_em AS criadoEm, criado_por AS criadoPor, alterado_por AS alteradoPor"


@app.get("/api/chuvas")
@login_required
def listar_chuvas():
    d = request.args.get("data")
    if d:
        rows = q(f"SELECT {COLS_C} FROM chuvas WHERE data=%s ORDER BY hora DESC", (d,))
    else:
        rows = q(f"SELECT {COLS_C} FROM chuvas ORDER BY data DESC, hora DESC")
    return jsonify([ser(r) for r in rows])


def evento_chuva(acao, data, hora, mm=None, mm_antes=None):
    """Registra a alteração para o aviso automático (avisos.py). Falha aqui nunca impede o lançamento."""
    try:
        q("INSERT INTO eventos_chuva (acao, data, hora, mm, mm_antes, por) VALUES (%s,%s,%s,%s,%s,%s)",
          (acao, data, hora, mm, mm_antes, quem()))
    except Exception as e:
        app.logger.warning("evento_chuva: %s", e)


@app.post("/api/chuvas")
@login_required
def criar_chuva():
    b = request.get_json() or {}
    if not b.get("data") or num(b.get("mm")) is None:
        return jsonify(erro="data e mm são obrigatórios"), 400
    hora = b.get("hora") or "07:00"
    q("INSERT INTO chuvas (data, hora, mm, obs, criado_por) VALUES (%s,%s,%s,%s,%s)",
      (b["data"], hora, num(b["mm"]), b.get("obs") or "", quem()))
    evento_chuva("novo", b["data"], hora, num(b["mm"]))
    return jsonify(ok=True), 201


@app.put("/api/chuvas/<int:cid>")
@login_required
def atualizar_chuva(cid):
    b = request.get_json() or {}
    antes = q("SELECT data, hora, mm FROM chuvas WHERE id=%s", (cid,), one=True)
    q("UPDATE chuvas SET hora=%s, mm=%s, obs=%s, alterado_por=%s WHERE id=%s",
      (b.get("hora"), num(b.get("mm")), b.get("obs") or "", quem(), cid))
    if antes and (num(b.get("mm")) != float(antes["mm"]) or (b.get("hora") or "") != (antes["hora"] or "")):
        evento_chuva("alterado", antes["data"], b.get("hora"), num(b.get("mm")), float(antes["mm"]))
    return jsonify(ok=True)


@app.delete("/api/chuvas/<int:cid>")
@login_required
def deletar_chuva(cid):
    antes = q("SELECT data, hora, mm FROM chuvas WHERE id=%s", (cid,), one=True)
    q("DELETE FROM chuvas WHERE id=%s", (cid,))
    if antes:
        evento_chuva("excluido", antes["data"], antes["hora"], None, float(antes["mm"]))
    return jsonify(ok=True)


# ── envio mensal por e-mail (só admin) ────────────────────────────
import relatorio_mensal as rel  # noqa: E402
import whatsapp  # noqa: E402

RE_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


@app.get("/api/relatorio-email")
@admin_required
def relatorio_email():
    cfg = rel.ler_config(db())
    hist = q("SELECT id, mes_ref AS mesRef, enviado_em AS enviadoEm, destinatarios, status, detalhe, origem, "
             "enviado_por AS enviadoPor FROM envios_relatorio ORDER BY id DESC LIMIT 30")
    hoje = datetime.now(rel.FUSO).date()
    ano, mes = rel.mes_anterior(hoje)
    return jsonify(
        destinatarios=cfg["destinatarios"], ativo=cfg["ativo"], avisoAtivo=cfg["aviso_ativo"],
        whatsappAtivo=cfg["whatsapp_ativo"], whatsappDestinos=whatsapp.numeros(cfg),
        whatsappGrupos=cfg["whatsapp_grupos"],
        zapiConfigurado=whatsapp.configurado(),
        smtpConfigurado=rel.smtp_configurado(),
        proximoEnvio=rel.proximo_envio().strftime("%Y-%m-%d"), horaEnvio=rel.HORA_ENVIO,
        mesAnterior=f"{ano}-{mes:02d}",
        historico=[ser(r) for r in hist],
    )


@app.put("/api/relatorio-email")
@admin_required
def salvar_relatorio_email():
    b = request.get_json() or {}
    dest = [e.strip().lower() for e in (b.get("destinatarios") or []) if str(e).strip()]
    invalidos = [e for e in dest if not RE_EMAIL.match(e)]
    if invalidos:
        return jsonify(erro=f"E-mail inválido: {', '.join(invalidos)}"), 400
    if not dest:
        return jsonify(erro="Informe pelo menos um destinatário"), 400
    wa = [whatsapp.limpar_numero(n) for n in (b.get("whatsappDestinos") or [])]
    wa_inv = [n for n in wa if not re.match(r"^55\d{10,11}$", n)]
    if wa_inv:
        return jsonify(erro=f"Número de WhatsApp inválido: {', '.join(wa_inv)} (use DDD + número)"), 400
    grupos = []
    for g in (b.get("whatsappGrupos") or []):
        gid = str((g or {}).get("id") or "")
        if not re.match(r"^[A-Za-z0-9._*@-]{1,128}$", gid):
            return jsonify(erro=f"Grupo inválido: {gid}"), 400
        if gid not in [x["id"] for x in grupos]:
            grupos.append({"id": gid, "nome": str(g.get("nome") or gid)[:100]})
    for chave, valor in (("email_destinatarios", ", ".join(dict.fromkeys(dest))),
                         ("email_ativo", "1" if b.get("ativo", True) else "0"),
                         ("aviso_ativo", "1" if b.get("avisoAtivo", True) else "0"),
                         ("whatsapp_ativo", "1" if b.get("whatsappAtivo", True) else "0"),
                         ("whatsapp_destinos", ", ".join(dict.fromkeys(wa))),
                         ("whatsapp_grupos", json.dumps(grupos, ensure_ascii=False))):
        q("INSERT INTO config (chave, valor, atualizado_por) VALUES (%s,%s,%s) "
          "ON DUPLICATE KEY UPDATE valor=VALUES(valor), atualizado_por=VALUES(atualizado_por)",
          (chave, valor, quem()))
    return jsonify(ok=True)


@app.post("/api/relatorio-email/enviar")
@admin_required
def enviar_relatorio_email():
    b = request.get_json() or {}
    mes_ref = b.get("mes") or ""
    if not re.match(r"^\d{4}-(0[1-9]|1[0-2])$", mes_ref):
        return jsonify(erro="Mês inválido (use AAAA-MM)"), 400
    ano, mes = map(int, mes_ref.split("-"))
    ok, msg = rel.executar_envio(db(), ano, mes, origem="manual", por=quem())
    return (jsonify(ok=True, mensagem=msg), 200) if ok else (jsonify(erro=msg), 500)


@app.get("/api/relatorio-email/whatsapp-grupos")
@admin_required
def whatsapp_grupos():
    try:
        return jsonify(grupos=whatsapp.listar_grupos())
    except Exception as e:
        return jsonify(erro=str(e)), 500


@app.post("/api/relatorio-email/whatsapp-teste")
@admin_required
def whatsapp_teste():
    lista = whatsapp.destinos(rel.ler_config(db()))
    try:
        whatsapp.enviar(lista, "🌧️ *Diário Climático — Fazenda Boa Fé*\nTeste de envio pelo WhatsApp. "
                               "A partir de agora os avisos de chuva chegam por aqui.")
        return jsonify(ok=True, mensagem=f"Teste enviado para {', '.join(lista)}")
    except Exception as e:
        return jsonify(erro=str(e)), 500


# ── leitura pública (dashboard.html, igual ao comportamento atual) ─
@app.get("/api/publico/leituras")
def pub_leituras():
    # sem nomes de usuários: esta rota é pública
    rows = q("SELECT data, turno, temp, temp_umida, umidade, temp_max, temp_min, observacao "
             "FROM leituras ORDER BY data DESC")
    return jsonify([ser(r) for r in rows])


@app.get("/api/publico/chuvas")
def pub_chuvas():
    return jsonify([ser(r) for r in q("SELECT data, hora, mm, obs FROM chuvas ORDER BY data DESC, hora DESC")])


@app.get("/api/saude")
def saude():
    q("SELECT 1", one=True)
    return jsonify(ok=True)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.getenv("PORT", 5009)), debug=True)
