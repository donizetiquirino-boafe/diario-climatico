"""Envio de WhatsApp pela Z-API Omni.

backend/.env:
  ZAPI_URL="https://api.omni.z-api.io/v1/channels/<ID do canal>/messages"
  ZAPI_TOKEN="sk_live_..."        # Secret Key (API e credenciais → Chaves de API), permissão "Enviar mensagens"
  ZAPI_DESTINOS="5534..."         # opcional: usado só se a lista da tela estiver vazia
Destinatários e ativação ficam na tabela config (whatsapp_destinos, whatsapp_ativo), editáveis na tela.
"""
import json
import os
import re
import urllib.error
import urllib.request


def configurado():
    return bool(os.getenv("ZAPI_URL") and os.getenv("ZAPI_TOKEN"))


def limpar_numero(n):
    """Só dígitos; aceita '(34) 99999-8888' e acrescenta 55 quando faltar."""
    d = re.sub(r"\D", "", str(n or ""))
    if len(d) in (10, 11):
        d = "55" + d
    return d


def destinos(cfg):
    lista = cfg.get("whatsapp_destinos") or []
    if not lista:
        lista = [limpar_numero(x) for x in (os.getenv("ZAPI_DESTINOS") or "").replace(";", ",").split(",")]
    return [x for x in lista if x]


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
        try:
            det = json.loads(e.read())
            msg = det.get("message") or det.get("error") or str(det)
        except Exception:
            msg = e.reason
        raise RuntimeError(f"HTTP {e.code}: {msg}") from None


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
