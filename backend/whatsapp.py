"""Envio de WhatsApp pela Z-API Omni.

backend/.env:
  ZAPI_URL="https://api.omni.z-api.io/v1/channels/<ID do canal>/messages"
  ZAPI_TOKEN="sk_live_..."        # Secret Key (API e credenciais → Chaves de API), permissão "Enviar mensagens"
  ZAPI_DESTINOS="5534..."         # opcional: usado só se a lista da tela estiver vazia
Destinatários e ativação ficam na tabela config (whatsapp_destinos, whatsapp_grupos, whatsapp_ativo), editáveis na tela.
Grupos: o id do grupo (ex.: "120363...-group", vindo de GET /groups) vai em recipient.identifier, no lugar do número.
"""
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request


def configurado():
    return bool(os.getenv("ZAPI_URL") and os.getenv("ZAPI_TOKEN"))


def limpar_numero(n):
    """Só dígitos; aceita '(34) 99999-8888' e acrescenta 55 quando faltar."""
    d = re.sub(r"\D", "", str(n or ""))
    if len(d) in (10, 11):
        d = "55" + d
    return d


def numeros(cfg):
    lista = cfg.get("whatsapp_destinos") or []
    if not lista and not cfg.get("whatsapp_grupos"):
        lista = [limpar_numero(x) for x in (os.getenv("ZAPI_DESTINOS") or "").replace(";", ",").split(",")]
    return [x for x in lista if x]


def destinos(cfg):
    """Números + ids dos grupos escolhidos (o id do grupo vai no mesmo campo do número)."""
    return numeros(cfg) + [g["id"] for g in (cfg.get("whatsapp_grupos") or []) if g.get("id")]


def rotulos(cfg):
    """Para o histórico: números e nomes dos grupos."""
    return numeros(cfg) + [f"grupo {g.get('nome') or g['id']}" for g in (cfg.get("whatsapp_grupos") or [])]


# ── grupos (só canal WhatsApp Web; o número do sistema precisa estar no grupo) ──
def _base():
    url = os.environ["ZAPI_URL"].rstrip("/")
    return url[: -len("/messages")] if url.endswith("/messages") else url


def listar_grupos():
    """Lista os grupos do número do sistema: [{id, nome}]."""
    if not configurado():
        raise RuntimeError("WhatsApp não configurado no backend/.env (ZAPI_URL, ZAPI_TOKEN)")
    grupos, cursor = [], None
    for _ in range(20):  # até 20 páginas de 100
        url = f"{_base()}/groups?pageSize=100" + (f"&cursor={urllib.parse.quote(cursor)}" if cursor else "")
        req = urllib.request.Request(url, headers={"Authorization": f"Bearer {os.environ['ZAPI_TOKEN']}"})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                dados = json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"HTTP {e.code}: {_erro_api(e)}") from None
        for g in dados.get("content") or []:
            grupos.append({"id": g.get("id"), "nome": g.get("name") or g.get("subject") or g.get("id")})
        cursor = dados.get("nextCursor")
        if not cursor:
            break
    return sorted([g for g in grupos if g["id"]], key=lambda g: (g["nome"] or "").lower())


def _erro_api(e):
    try:
        det = json.loads(e.read())
        return det.get("message") or det.get("error") or str(det)
    except Exception:
        return e.reason


# Caractere invisível (WORD JOINER, U+2060): colocado entre dígitos e / : , . impede que o WhatsApp
# transforme datas, horas e números em links verdes sublinhados. Não muda o que se lê e não quebra linha.
_WJ = "\u2060"
_RE_SEP = re.compile(r"(?<=\d)(?=[/:.,])|(?<=[/:.,])(?=\d)")


def sem_links(texto):
    return _RE_SEP.sub(_WJ, texto)


def enviar_texto(numero, texto):
    """Envia um texto para um número. Devolve o messageId; levanta erro com a mensagem da API."""
    texto = sem_links(texto)
    corpo = json.dumps({"recipient": {"identifier": numero},
                        "content": {"type": "TEXT", "body": {"message": texto}}}).encode()
    req = urllib.request.Request(
        os.environ["ZAPI_URL"], data=corpo, method="POST",
        headers={"Authorization": f"Bearer {os.environ['ZAPI_TOKEN']}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return (json.loads(r.read() or b"{}") or {}).get("messageId", "")
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP {e.code}: {_erro_api(e)}") from None


def enviar(lista, texto):
    """Envia para todos; levanta erro se algum falhar (informando quais)."""
    if not configurado():
        raise RuntimeError("WhatsApp não configurado no backend/.env (ZAPI_URL, ZAPI_TOKEN)")
    if not lista:
        raise RuntimeError("Nenhum número de WhatsApp configurado")
    erros = []
    for n in lista:
        try:
            enviar_texto(n, texto)
        except Exception as e:
            erros.append(f"{n}: {e}")
    if erros:
        raise RuntimeError("; ".join(erros))
