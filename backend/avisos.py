"""Aviso a cada novo apontamento de chuva (lançado, corrigido ou excluído).

As rotas da API gravam cada alteração na tabela eventos_chuva. Este script (cron a cada 5 minutos)
junta o que estiver pendente e, quando não há alteração nova há ESPERA_MIN minutos, manda UM aviso
com o que mudou e as medições do mês.

Uso na VPS (pasta backend):
  ./venv/bin/python avisos.py            # modo cron
  ./venv/bin/python avisos.py --agora    # envia o que estiver pendente sem esperar

Canais: e-mail e WhatsApp (Z-API Omni, ver whatsapp.py). Se um canal falhar e o outro der certo,
o aviso conta como enviado (o erro fica no histórico); se todos falharem, tenta de novo depois.
"""
import argparse
from datetime import datetime
from decimal import Decimal

import relatorio_mensal as rel
import whatsapp

ESPERA_MIN = 5          # espera 5 min sem alteração nova (junta lançamento + correção num aviso só)
PAUSA_ERRO_MIN = 30     # depois de uma falha, tenta de novo só após 30 min
URL = "https://clima.fazboafe.com.br"


# ── canais de envio (devolvem False quando o canal está desligado) ──
def canal_email(cfg, assunto, html, texto, texto_wa):
    if not cfg["destinatarios"]:
        raise RuntimeError("Nenhum destinatário configurado")
    if not rel.smtp_configurado():
        raise RuntimeError("SMTP não configurado no backend/.env")
    rel.enviar_email(cfg["destinatarios"], assunto, html, texto)
    return True


def canal_whatsapp(cfg, assunto, html, texto, texto_wa):
    if not cfg["whatsapp_ativo"] or not whatsapp.configurado():
        return False
    whatsapp.enviar(whatsapp.destinos(cfg), texto_wa)
    return True


CANAIS = [("e-mail", canal_email), ("WhatsApp", canal_whatsapp)]


# ── consolidação: junta alterações do mesmo registro (dia + hora) ──
def consolidar(eventos):
    """Lançou e excluiu → some; lançou e corrigiu → 'novo' com o valor final; corrigiu para o mesmo valor → some."""
    grupos = {}
    for e in sorted(eventos, key=lambda x: (x["quando"], x["id"])):
        grupos.setdefault((e["data"], e["hora"]), []).append(e)
    saida = []
    for evs in grupos.values():
        prim, ult = evs[0], evs[-1]
        base = dict(ult)
        antes = prim["mm_antes"] if prim["acao"] != "novo" else None   # valor que existia antes do lote
        if ult["acao"] == "excluido":
            if antes is None:
                continue                                              # nasceu e morreu no mesmo lote
            base.update(acao="excluido", mm=None, mm_antes=antes)
        elif antes is None:
            base.update(acao="novo", mm_antes=None)
        else:
            if round(float(antes), 2) == round(float(ult["mm"] or 0), 2):
                continue                                              # voltou ao valor original
            base.update(acao="alterado", mm_antes=antes)
        saida.append(base)
    return sorted(saida, key=lambda x: (x["data"], x["hora"] or ""))


def curto(v):
    """90 em vez de 90,00; 2,5 em vez de 2,50; 11,25 continua 11,25."""
    t = f"{float(v):.2f}".rstrip("0").rstrip(".")
    return t.replace(".", ",")


def barra(pct, n=10):
    """Barra com emojis quadrados (aparecem iguais em qualquer celular)."""
    cheio = min(n, round(pct / 100 * n))
    return "🟦" * cheio + "⬜" * (n - cheio)


# ── montagem da mensagem ──────────────────────────────────────────
def _f(v):
    return rel._fmt(float(v)) if v is not None else "—"


def _d(d):
    return d.strftime("%d/%m")


def descrever(e):
    hora = f" {e['hora']}" if e.get("hora") else ""
    quem = f" · {e['por']}" if e.get("por") else ""
    if e["acao"] == "novo":
        return "➕", f"{_d(e['data'])}{hora} — {_f(e['mm'])} mm lançado{quem}"
    if e["acao"] == "alterado":
        return "✏️", f"{_d(e['data'])}{hora} — corrigido de {_f(e['mm_antes'])} para {_f(e['mm'])} mm{quem}"
    return "🗑️", f"{_d(e['data'])}{hora} — {_f(e['mm_antes'])} mm excluído{quem}"


def montar(conn, eventos):
    ref = max(eventos, key=lambda e: (e["quando"], e["id"]))["data"]     # mês do apontamento mais recente
    ano, mes = ref.year, ref.month
    nome_mes = rel.MESES_NOME[mes - 1]
    regs = rel.q(conn, "SELECT data, hora, mm, obs FROM chuvas WHERE YEAR(data)=%s AND MONTH(data)=%s "
                       "ORDER BY data, hora", (ano, mes))
    todas = rel.buscar_chuvas(conn)
    medias, periodo = rel.media_historica(todas)
    total = round(sum(float(r["mm"]) for r in regs), 2)
    media = medias[mes - 1]
    pct = total / media * 100 if media else 0
    acum = round(sum(c["mm"] for c in todas if c["data"].year == ano), 2)
    dias = len({r["data"] for r in regs})
    marcados = {(e["data"], e["hora"]): e["acao"] for e in eventos if e["acao"] != "excluido"}

    # Assunto
    novos = [e for e in eventos if e["acao"] == "novo"]
    if len(eventos) == 1 and novos:
        assunto = f"Chuva {_d(novos[0]['data'])}: {_f(novos[0]['mm'])} mm — total de {nome_mes} {_f(total)} mm"
    else:
        assunto = f"Chuva atualizada ({len(eventos)} alterações) — total de {nome_mes} {_f(total)} mm"

    # Corpo
    mudancas = "".join(
        f"<li style='margin:2px 0'>{ic} {txt}</li>" for ic, txt in (descrever(e) for e in eventos))
    linhas = ""
    for r in regs:
        acao = marcados.get((r["data"], r["hora"]))
        fundo = "#fff2cc" if acao else "#fff"
        tag = (f" <span style='background:#1d6f42;color:#fff;border-radius:8px;padding:1px 6px;font-size:10px'>"
               f"{'novo' if acao == 'novo' else 'corrigido'}</span>") if acao else ""
        linhas += (f"<tr style='background:{fundo}'>"
                   f"<td style='padding:5px 10px;border-bottom:1px solid #eee'>{r['data'].strftime('%d/%m')}</td>"
                   f"<td style='padding:5px 10px;border-bottom:1px solid #eee;color:#777'>{r['hora'] or ''}</td>"
                   f"<td style='padding:5px 10px;border-bottom:1px solid #eee;text-align:right;font-weight:700;"
                   f"color:#1a3a6e'>{_f(r['mm'])}{tag}</td>"
                   f"<td style='padding:5px 10px;border-bottom:1px solid #eee;color:#777;font-size:12px'>"
                   f"{r['obs'] or ''}</td></tr>")
    if not linhas:
        linhas = "<tr><td colspan='4' style='padding:8px 10px;color:#999'>Nenhuma chuva registrada no mês.</td></tr>"

    th = "padding:6px 10px;background:#c55a11;color:#fff;font-size:12px;text-align:left"
    html = f"""<div style="font-family:Calibri,Arial,sans-serif;max-width:560px">
  <div style="background:#1a3a6e;color:#fff;padding:14px 18px;border-radius:8px 8px 0 0">
    <div style="font-size:17px;font-weight:700">🌧️ Atualização de chuva — Fazenda Boa Fé</div>
    <div style="font-size:13px;opacity:.85">{nome_mes.capitalize()}/{ano}</div>
  </div>
  <div style="border:1px solid #ddd;border-top:0;padding:12px 16px;background:#fafafa">
    <div style="font-size:13px;color:#555;margin-bottom:4px">Houve atualização nos apontamentos:</div>
    <ul style="margin:0;padding-left:18px;font-size:14px;color:#1a3a6e">{mudancas}</ul>
  </div>
  <table style="border-collapse:collapse;width:100%;border:1px solid #ddd;border-top:0;font-size:14px">
    <tr><th style="{th}">Dia</th><th style="{th}">Hora</th><th style="{th};text-align:right">mm</th>
        <th style="{th}">Obs.</th></tr>
    {linhas}
    <tr style="background:#e2741a;color:#fff;font-weight:700">
      <td style="padding:7px 10px" colspan="2">Total de {nome_mes}</td>
      <td style="padding:7px 10px;text-align:right">{_f(total)}</td><td style="padding:7px 10px;font-size:12px">{dias} dia(s) com chuva</td></tr>
    <tr style="background:#a9d18e;color:#1a3a00;font-weight:700">
      <td style="padding:7px 10px" colspan="2">Média {periodo}</td>
      <td style="padding:7px 10px;text-align:right">{_f(media)}</td>
      <td style="padding:7px 10px;font-size:12px">{pct:.0f}% da média já atingido</td></tr>
  </table>
  <p style="font-size:13px;color:#555">Acumulado de {ano}: <b style="color:#1a3a6e">{_f(acum)} mm</b></p>
  <p style="font-size:12px;color:#999">Aviso automático do Diário Climático · <a href="{URL}" style="color:#999">{URL[8:]}</a></p>
</div>"""

    texto = (f"Atualização de chuva — {nome_mes}/{ano}\n"
             + "\n".join(f"{ic} {txt}" for ic, txt in (descrever(e) for e in eventos))
             + f"\n\nTotal de {nome_mes}: {_f(total)} mm ({pct:.0f}% da média {periodo} de {_f(media)} mm)"
             + f"\nAcumulado de {ano}: {_f(acum)} mm\n{URL}")

    # WhatsApp: sem tabela monoespaçada (no celular fica espaçada e sublinhada) e sem negrito em datas
    # (o celular reconhece data/hora como link e o negrito quebra). Negrito só nos rótulos.
    dias_wa = {}
    for r in regs:
        dias_wa[r["data"]] = dias_wa.get(r["data"], 0) + float(r["mm"])
    marca = {e["data"]: ("🆕" if e["acao"] == "novo" else "✏️") for e in eventos if e["acao"] != "excluido"}
    itens = [f"{d.day:02d}: {curto(v)}{' ' + marca[d] if d in marca else ''}" for d, v in sorted(dias_wa.items())]
    lista = "\n".join("  ·  ".join(itens[k:k + 3]) for k in range(0, len(itens), 3)) or "_Nenhuma chuva no mês._"

    def mudanca_wa(e):
        hora = f" às {e['hora']}" if e.get("hora") else ""
        quem = f"\n_por {e['por']}_" if e.get("por") else ""
        if e["acao"] == "novo":
            return f"➕ *Lançado:* {_d(e['data'])}{hora} — {_f(e['mm'])} mm{quem}"
        if e["acao"] == "alterado":
            return f"✏️ *Corrigido:* {_d(e['data'])}{hora} — de {_f(e['mm_antes'])} para {_f(e['mm'])} mm{quem}"
        return f"🗑️ *Excluído:* {_d(e['data'])}{hora} — {_f(e['mm_antes'])} mm{quem}"

    titulo = "CHUVA REGISTRADA" if all(e["acao"] == "novo" for e in eventos) else "CHUVA ATUALIZADA"
    texto_wa = (f"🌧️ *{titulo}*\n_Fazenda Boa Fé · Conquista-MG_\n\n"
                + "\n\n".join(mudanca_wa(e) for e in eventos)
                + f"\n\n*{nome_mes.upper()}* (mm por dia)\n{lista}\n\n"
                + f"💧 *Total do mês:* {_f(total)} mm\n"
                + f"📊 *Média histórica:* {_f(media)} mm\n"
                + f"{barra(pct)} *{pct:.0f}%*\n"
                + f"📈 *Acumulado do ano:* {_f(acum)} mm\n\n"
                + f"🔗 {URL[8:]}")
    return f"{ano}-{mes:02d}", assunto, html, texto, texto_wa


# ── processamento ─────────────────────────────────────────────────
def processar(conn, agora=False):
    eventos = rel.q(conn, "SELECT * FROM eventos_chuva WHERE avisado=0 ORDER BY quando, id")
    if not eventos:
        return None
    ids = [e["id"] for e in eventos]
    marcar = lambda: rel.q(conn, f"UPDATE eventos_chuva SET avisado=1 WHERE id IN ({','.join(['%s'] * len(ids))})", ids)

    cfg = rel.ler_config(conn)
    if not cfg["aviso_ativo"]:
        marcar()   # desativado: descarta, para não mandar coisa antiga quando reativar
        return f"aviso desativado — {len(ids)} evento(s) descartado(s)"
    if not agora:
        parado = rel.q(conn, "SELECT TIMESTAMPDIFF(MINUTE, MAX(quando), NOW()) m FROM eventos_chuva WHERE avisado=0",
                       one=True)["m"]
        if parado is not None and parado < ESPERA_MIN:
            return None   # ainda chegando alterações; espera juntar
        if rel.q(conn, "SELECT 1 FROM envios_relatorio WHERE origem='aviso' AND status='erro' "
                       "AND enviado_em > NOW() - INTERVAL %s MINUTE", (PAUSA_ERRO_MIN,), one=True):
            return None

    for e in eventos:  # Decimal -> float para formatar
        for k in ("mm", "mm_antes"):
            if isinstance(e.get(k), Decimal):
                e[k] = float(e[k])
    eventos = consolidar(eventos)
    if not eventos:
        marcar()   # as alterações se anularam (ex.: lançou e excluiu): nada a avisar
        return "alterações se anularam — nenhum aviso"
    mes_ref, assunto, html, texto, texto_wa = montar(conn, eventos)
    resumo = "; ".join(t for _, t in (descrever(e) for e in eventos))
    enviados, erros = [], []
    for nome, canal in CANAIS:
        try:
            if canal(cfg, assunto, html, texto, texto_wa):
                enviados.append(nome)
        except Exception as ex:
            erros.append(f"{nome}: {ex}")
    status = "ok" if enviados else "erro"
    detalhe = (f"[{' + '.join(enviados)}] {resumo}" if enviados else "") + \
              (f" · falhou: {'; '.join(erros)}" if erros else "")
    para = ", ".join(cfg["destinatarios"] + [f"WhatsApp {n}" for n in whatsapp.destinos(cfg)
                                             if "WhatsApp" in enviados or any(e.startswith("WhatsApp") for e in erros)])
    rel.q(conn, "INSERT INTO envios_relatorio (mes_ref, destinatarios, status, detalhe, origem) "
                "VALUES (%s,%s,%s,%s,'aviso')", (mes_ref, para, status, detalhe.strip(" ·")[:1000]))
    if enviados:
        marcar()
    return f"{mes_ref}: {status.upper()} — enviados: {', '.join(enviados) or 'nenhum'}" + \
           (f" | falhas: {'; '.join(erros)}" if erros else "")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Aviso de novos apontamentos de chuva")
    ap.add_argument("--agora", action="store_true", help="envia o pendente sem esperar")
    a = ap.parse_args()
    res = processar(rel.conectar(), agora=a.agora)
    if res:
        print(f"{datetime.now(rel.FUSO).strftime('%Y-%m-%d %H:%M')} {res}")
