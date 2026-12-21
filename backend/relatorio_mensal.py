"""Envio mensal da planilha pluviométrica por e-mail.

Uso na VPS (pasta backend):
  ./venv/bin/python relatorio_mensal.py --automatico   # cron: envia no 1º dia útil do mês, a partir das 10:00
  ./venv/bin/python relatorio_mensal.py --mes 2026-11   # envia agora o fechamento de novembro/2026
  ./venv/bin/python relatorio_mensal.py --arquivo teste.xlsx   # só gera a planilha (não envia)

O e-mail sai pela conta SMTP configurada no backend/.env (SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASS, SMTP_FROM).
"""
import argparse
import io
import json
import os
import re
import smtplib
import ssl
import sys
from datetime import date, datetime, timedelta
from decimal import Decimal
from email.message import EmailMessage
from zoneinfo import ZoneInfo

import pymysql
from dotenv import load_dotenv
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

AQUI = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(AQUI, ".env"))

FUSO = ZoneInfo("America/Sao_Paulo")
HORA_ENVIO = 10                 # envio automático a partir das 10:00 (horário de Brasília)
JANELA_DIAS = 5                 # se falhar, tenta de novo até 5 dias depois do 1º dia útil
MAX_TENTATIVAS = 3              # tentativas automáticas por mês

MESES = ["Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez"]
MESES_NOME = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho",
              "agosto", "setembro", "outubro", "novembro", "dezembro"]
# Médias históricas 1975–2025 (mm/mês) — as mesmas da tela Pluviométrico.
# Cada ano fechado depois de 2025 entra na média automaticamente (média ponderada: 51 anos da base + anos novos).
MEDIA_HIST = [336.39, 233.04, 226.10, 106.33, 57.33, 19.98, 13.96, 19.35, 67.76, 153.91, 230.69, 338.47]
BASE_INI, BASE_FIM = 1975, 2025
BASE_N = BASE_FIM - BASE_INI + 1   # 51 anos


# ── banco ─────────────────────────────────────────────────────────
def conectar():
    return pymysql.connect(
        host=os.getenv("DB_HOST", "127.0.0.1"), port=int(os.getenv("DB_PORT", 3306)),
        user=os.environ["DB_USER"], password=os.environ["DB_PASS"],
        database=os.environ["DB_NAME"], charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor, autocommit=True,
    )


def q(conn, sql, args=None, one=False):
    with conn.cursor() as cur:
        cur.execute(sql, args)
        return cur.fetchone() if one else cur.fetchall()


def ler_config(conn):
    rows = q(conn, "SELECT chave, valor FROM config")
    cfg = {r["chave"]: r["valor"] for r in rows}
    dest = [e.strip() for e in (cfg.get("email_destinatarios") or "").replace(";", ",").split(",") if e.strip()]
    wa = [re.sub(r"\D", "", x) for x in (cfg.get("whatsapp_destinos") or "").replace(";", ",").split(",")]
    try:
        grupos = [g for g in json.loads(cfg.get("whatsapp_grupos") or "[]") if isinstance(g, dict) and g.get("id")]
    except ValueError:
        grupos = []
    return {"destinatarios": dest, "ativo": cfg.get("email_ativo", "1") == "1", "whatsapp_grupos": grupos,
            "aviso_ativo": cfg.get("aviso_ativo", "1") == "1",
            "whatsapp_ativo": cfg.get("whatsapp_ativo", "1") == "1",
            "whatsapp_destinos": [x for x in wa if x]}


def buscar_chuvas(conn):
    rows = q(conn, "SELECT data, mm FROM chuvas")
    return [{"data": r["data"], "mm": float(r["mm"]) if isinstance(r["mm"], Decimal) else float(r["mm"] or 0)}
            for r in rows]


def media_historica(chuvas, hoje=None):
    """Média mensal histórica atualizada: base 1975–2025 + anos fechados (posteriores a 2025) do sistema.
    Devolve (lista de 12 médias, texto do período, ex.: '1975–2026')."""
    hoje = hoje or datetime.now(FUSO).date()
    fechados = sorted({c["data"].year for c in chuvas if BASE_FIM < c["data"].year < hoje.year})
    media = []
    for m in range(12):
        soma = sum(c["mm"] for c in chuvas if c["data"].year in fechados and c["data"].month == m + 1)
        media.append(round((MEDIA_HIST[m] * BASE_N + soma) / (BASE_N + len(fechados)), 2))
    return media, f"{BASE_INI}–{fechados[-1] if fechados else BASE_FIM}"


# ── calendário: feriados nacionais e 1º dia útil ──────────────────
def pascoa(ano):
    a, b, c = ano % 19, ano // 100, ano % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l_ = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l_) // 451
    mes = (h + l_ - 7 * m + 114) // 31
    dia = ((h + l_ - 7 * m + 114) % 31) + 1
    return date(ano, mes, dia)


def feriados(ano):
    p = pascoa(ano)
    fixos = [(1, 1), (4, 21), (5, 1), (9, 7), (10, 12), (11, 2), (11, 15), (11, 20), (12, 25)]
    moveis = [p - timedelta(days=48), p - timedelta(days=47),   # Carnaval (segunda e terça)
              p - timedelta(days=2),                            # Sexta-feira Santa
              p + timedelta(days=60)]                           # Corpus Christi
    return {date(ano, m, d) for m, d in fixos} | set(moveis)


def primeiro_dia_util(ano, mes):
    d = date(ano, mes, 1)
    fer = feriados(ano)
    while d.weekday() >= 5 or d in fer:
        d += timedelta(days=1)
    return d


def mes_anterior(d):
    ini = d.replace(day=1) - timedelta(days=1)
    return ini.year, ini.month


# ── planilha (mesmo visual do botão "Exportar Excel") ─────────────
def _fill(rgb):
    return PatternFill("solid", fgColor=rgb)


COR = dict(azul="1A3A6E", laranja="C55A11", barra="F4B183", dia_par="F4B183", dia_impar="FFD966",
           val_par="FCE4D6", val_impar="FFF2CC", inexiste="E7E6E6", tt="E2741A", media="A9D18E",
           texto="3D1C00", verde="1A3A00", branco="FFFFFF")
_lado = Side(style="thin", color="C97A3A")
BORDA = Border(left=_lado, right=_lado, top=_lado, bottom=_lado)
CENTRO = Alignment(horizontal="center", vertical="center")
ESQ = Alignment(horizontal="left", vertical="center", indent=1)


def _dias_no_mes(ano, m):  # m = 1..12
    prox = date(ano + (m == 12), 1 if m == 12 else m + 1, 1)
    return (prox - timedelta(days=1)).day


def gerar_planilha(chuvas, destaque=None):
    """Gera o .xlsx (bytes): uma aba por ano. destaque=(ano, mes) abre na aba desse ano."""
    wb = Workbook()
    wb.remove(wb.active)
    anos = sorted({c["data"].year for c in chuvas})
    media, periodo = media_historica(chuvas)
    agora = datetime.now(FUSO).strftime("%d/%m/%Y %H:%M")
    logo = os.path.join(AQUI, "..", "dist", "logo.png")

    for ano in anos:
        grid = [[0.0] * 12 for _ in range(31)]
        for c in chuvas:
            if c["data"].year == ano:
                grid[c["data"].day - 1][c["data"].month - 1] += c["mm"]
        tot_mes = [round(sum(grid[d][m] for d in range(31)), 2) for m in range(12)]
        tot_ano = round(sum(tot_mes), 2)

        ws = wb.create_sheet(str(ano))
        ws.sheet_view.showGridLines = False
        ws.freeze_panes = "B5"
        ws.sheet_properties.tabColor = "FF0000" if destaque and ano == destaque[0] else COR["laranja"]
        ws.page_setup.orientation = "landscape"
        ws.page_setup.paperSize = ws.PAPERSIZE_A4
        ws.page_setup.fitToWidth = 1
        ws.page_setup.fitToHeight = 1
        ws.sheet_properties.pageSetUpPr.fitToPage = True
        ws.print_options.horizontalCentered = True
        ws.page_margins.left = ws.page_margins.right = 0.3
        ws.page_margins.top = ws.page_margins.bottom = 0.4
        ws.column_dimensions["A"].width = 15
        for m in range(12):
            ws.column_dimensions[chr(66 + m)].width = 9.5

        # Cabeçalho azul + logo
        ws.merge_cells("A1:J1"); ws.merge_cells("A2:J2"); ws.merge_cells("K1:M2")
        ws["A1"] = "<<< DADOS PLUVIOMÉTRICOS — FAZENDA BOA FÉ — CONQUISTA-MG >>>"
        ws["A1"].font = Font(bold=True, size=14, color=COR["branco"])
        ws["A2"] = "Sistema Meteorológico · Donizete Quirino · valores em mm"
        ws["A2"].font = Font(italic=True, size=10, color=COR["branco"])
        for ref in ("A1", "A2"):
            ws[ref].fill = _fill(COR["azul"]); ws[ref].alignment = ESQ
        ws.row_dimensions[1].height = 26
        ws.row_dimensions[2].height = 20
        if os.path.exists(logo):
            try:
                from openpyxl.drawing.image import Image
                img = Image(logo)
                img.width, img.height = 175, 56
                ws.add_image(img, "K1")
            except Exception:
                pass  # sem Pillow ou logo inválido: segue sem logo

        # Barra ANO / POSIÇÃO
        ws.merge_cells("A3:D3"); ws.merge_cells("E3:M3")
        ws["A3"] = f"ANO: {ano}"
        ws["E3"] = f"POSIÇÃO ==> {agora}"
        for ref in ("A3", "E3"):
            ws[ref].fill = _fill(COR["barra"])
            ws[ref].font = Font(bold=True, size=12, color=COR["texto"])
            ws[ref].alignment = ESQ
        ws.row_dimensions[3].height = 22

        # Cabeçalho Dia / meses
        for col, txt in enumerate(["Dia"] + MESES, start=1):
            c = ws.cell(row=4, column=col, value=txt)
            c.fill = _fill(COR["laranja"]); c.font = Font(bold=True, color=COR["branco"])
            c.alignment = CENTRO; c.border = BORDA
        ws.row_dimensions[4].height = 20

        # Dias
        for d in range(31):
            r = 5 + d
            par = d % 2 == 0
            c = ws.cell(row=r, column=1, value=f"{d + 1:02d}")
            c.fill = _fill(COR["dia_par"] if par else COR["dia_impar"])
            c.font = Font(bold=True, color=COR["texto"]); c.alignment = CENTRO; c.border = BORDA
            for m in range(12):
                existe = d < _dias_no_mes(ano, m + 1)
                v = round(grid[d][m], 2)
                c = ws.cell(row=r, column=m + 2, value=v if existe and v > 0 else None)
                c.fill = _fill(COR["inexiste"] if not existe else (COR["val_par"] if par else COR["val_impar"]))
                c.font = Font(bold=True, color=COR["azul"]); c.alignment = CENTRO; c.border = BORDA
            ws.row_dimensions[r].height = 16

        # TT do ano (fórmula) e média histórica
        ws.cell(row=36, column=1, value=f"TT {ano}")
        ws.cell(row=37, column=1, value=f"Média {periodo}")
        for m in range(12):
            col = chr(66 + m)
            ws.cell(row=36, column=m + 2, value=f"=SUM({col}5:{col}35)")
            ws.cell(row=37, column=m + 2, value=media[m])
        for col in range(1, 14):
            for r, cor, fonte in ((36, COR["tt"], COR["branco"]), (37, COR["media"], COR["verde"])):
                c = ws.cell(row=r, column=col)
                c.fill = _fill(cor); c.border = BORDA
                c.font = Font(bold=True, color=fonte, size=9 if (r == 37 and col == 1) else 11)
                c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
                if col > 1:
                    c.number_format = "#,##0.00"
        ws.row_dimensions[36].height = ws.row_dimensions[37].height = 20

        # Total do ano
        ws.merge_cells("B39:C39")
        ws["A39"] = f"Total {ano}"
        ws["B39"] = "=SUM(B36:M36)"
        ws["B39"].number_format = '#,##0.00" mm"'
        for ref in ("A39", "B39", "C39"):
            ws[ref].fill = _fill(COR["azul"]); ws[ref].border = BORDA
            ws[ref].font = Font(bold=True, size=12, color=COR["branco"]); ws[ref].alignment = CENTRO
        ws.row_dimensions[39].height = 22
        ws.print_area = "A1:M39"

    if not anos:
        wb.create_sheet("Sem dados")["A1"] = "Sem dados de chuva"
    elif destaque and destaque[0] in anos:
        wb.active = anos.index(destaque[0])
    else:
        wb.active = len(anos) - 1

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


# ── e-mail ────────────────────────────────────────────────────────
def _fmt(v):
    return f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def resumo_mes(chuvas, ano, mes):
    do_mes = [c for c in chuvas if c["data"].year == ano and c["data"].month == mes]
    por_dia = {}
    for c in do_mes:
        por_dia[c["data"]] = por_dia.get(c["data"], 0) + c["mm"]
    total = round(sum(por_dia.values()), 2)
    medias, periodo = media_historica(chuvas)
    media = medias[mes - 1]
    maior = max(por_dia.items(), key=lambda x: x[1]) if por_dia else None
    acum = round(sum(c["mm"] for c in chuvas if c["data"].year == ano and c["data"].month <= mes), 2)
    acum_media = round(sum(medias[:mes]), 2)
    return dict(total=total, media=media, dias=len(por_dia), maior=maior, acum=acum, acum_media=acum_media,
                periodo=periodo)


def montar_html(ano, mes, r):
    nome = f"{MESES_NOME[mes - 1]}/{ano}"
    dif = (r["total"] / r["media"] - 1) * 100 if r["media"] else 0
    dif_ac = (r["acum"] / r["acum_media"] - 1) * 100 if r["acum_media"] else 0
    cor = lambda p: "#1d6f42" if p >= 0 else "#c0392b"
    sinal = lambda p: f"{'+' if p >= 0 else ''}{p:.0f}%".replace(".", ",")
    maior = (f"{_fmt(r['maior'][1])} mm em {r['maior'][0].strftime('%d/%m')}" if r["maior"] else "—")
    linha = lambda rot, val, extra="": (
        f"<tr><td style='padding:8px 12px;border-bottom:1px solid #eee;color:#555'>{rot}</td>"
        f"<td style='padding:8px 12px;border-bottom:1px solid #eee;font-weight:700;color:#1a3a6e'>{val}{extra}</td></tr>")
    return f"""<div style="font-family:Calibri,Arial,sans-serif;max-width:560px">
  <div style="background:#1a3a6e;color:#fff;padding:14px 18px;border-radius:8px 8px 0 0">
    <div style="font-size:17px;font-weight:700">Dados pluviométricos — Fazenda Boa Fé</div>
    <div style="font-size:13px;opacity:.85">Fechamento de {nome}</div>
  </div>
  <table style="border-collapse:collapse;width:100%;background:#fff;border:1px solid #ddd;border-top:0;font-size:14px">
    {linha(f"Chuva em {MESES_NOME[mes - 1]}", f"{_fmt(r['total'])} mm")}
    {linha(f"Média histórica do mês ({r['periodo']})", f"{_fmt(r['media'])} mm",
           f" <span style='color:{cor(dif)};font-weight:400'>({sinal(dif)})</span>")}
    {linha("Dias com chuva", r["dias"])}
    {linha("Maior chuva do mês", maior)}
    {linha(f"Acumulado de {ano} (jan–{MESES[mes - 1].lower()})", f"{_fmt(r['acum'])} mm",
           f" <span style='color:{cor(dif_ac)};font-weight:400'>({sinal(dif_ac)} da média: {_fmt(r['acum_media'])} mm)</span>")}
  </table>
  <p style="font-size:13px;color:#555">A planilha completa (uma aba por ano) segue em anexo.</p>
  <p style="font-size:12px;color:#999">Enviado automaticamente pelo Diário Climático · clima.fazboafe.com.br</p>
</div>"""


def smtp_configurado():
    return bool(os.getenv("SMTP_HOST") and os.getenv("SMTP_USER") and os.getenv("SMTP_PASS"))


def enviar_email(destinatarios, assunto, html, texto, anexo=None, nome_anexo=None):
    host = os.environ["SMTP_HOST"]
    porta = int(os.getenv("SMTP_PORT", "587"))
    usuario, senha = os.environ["SMTP_USER"], os.environ["SMTP_PASS"]
    usar_ssl = os.getenv("SMTP_SSL", "true" if porta == 465 else "false").lower() == "true"

    msg = EmailMessage()
    msg["Subject"] = assunto
    msg["From"] = os.getenv("SMTP_FROM") or usuario
    msg["To"] = ", ".join(destinatarios)
    msg.set_content(texto)
    msg.add_alternative(html, subtype="html")
    if anexo:
        msg.add_attachment(anexo, maintype="application",
                           subtype="vnd.openxmlformats-officedocument.spreadsheetml.sheet", filename=nome_anexo)

    ctx = ssl.create_default_context()
    if usar_ssl:
        with smtplib.SMTP_SSL(host, porta, context=ctx, timeout=30) as s:
            s.login(usuario, senha)
            s.send_message(msg)
    else:
        with smtplib.SMTP(host, porta, timeout=30) as s:
            s.starttls(context=ctx)
            s.login(usuario, senha)
            s.send_message(msg)


def texto_whatsapp_mensal(ano, mes, r):
    """Resumo curto para o celular: sem datas 16/11 (viram link verde) e com totais arredondados."""
    pct = r["total"] / r["media"] * 100 if r["media"] else 0
    pct_ac = r["acum"] / r["acum_media"] * 100 if r["acum_media"] else 0
    cheio = min(10, round(pct / 10))
    barra = "🟦" * cheio + "⬜" * (10 - cheio)
    inteiro = lambda v: f"{round(v):,}".replace(",", ".")
    curto = lambda v: f"{float(v):.2f}".rstrip("0").rstrip(".").replace(".", ",")
    maior = f"{curto(r['maior'][1])} mm no dia {r['maior'][0].day}" if r["maior"] else "—"
    return (f"📊 *FECHAMENTO DE {MESES_NOME[mes - 1].upper()}*\n_Fazenda Boa Fé_\n\n"
            f"💧 *Chuva no mês:* {inteiro(r['total'])} mm\n"
            f"{barra} {pct:.0f}% da média\n\n"
            f"🌦️ *Dias com chuva:* {r['dias']}\n"
            f"⬆️ *Maior chuva:* {maior}\n"
            f"📈 *No ano:* {inteiro(r['acum'])} mm ({pct_ac:.0f}% da média)\n\n"
            f"📎 Planilha completa no e-mail.\n🔗 clima.fazboafe.com.br")


def enviar_whatsapp_mensal(cfg, ano, mes, r):
    """Resumo do fechamento no WhatsApp. Devolve None se ok/desligado, ou o texto do erro."""
    import whatsapp
    if not cfg["whatsapp_ativo"] or not whatsapp.configurado():
        return None
    try:
        whatsapp.enviar(whatsapp.destinos(cfg), texto_whatsapp_mensal(ano, mes, r))
        return None
    except Exception as e:
        return str(e)


def executar_envio(conn, ano, mes, origem="manual", por=None, destinatarios=None):
    """Gera e envia o fechamento de mes/ano. Registra no histórico. Retorna (ok, mensagem)."""
    mes_ref = f"{ano}-{mes:02d}"
    dest = destinatarios or ler_config(conn)["destinatarios"]
    try:
        if not dest:
            raise RuntimeError("Nenhum destinatário configurado")
        if not smtp_configurado():
            raise RuntimeError("SMTP não configurado no backend/.env (SMTP_HOST, SMTP_USER, SMTP_PASS)")
        chuvas = buscar_chuvas(conn)
        r = resumo_mes(chuvas, ano, mes)
        nome = f"{MESES_NOME[mes - 1]}/{ano}"
        assunto = f"Pluviométrico Fazenda Boa Fé — fechamento de {nome} ({_fmt(r['total'])} mm)"
        texto = (f"Fechamento de {nome}\nChuva no mês: {_fmt(r['total'])} mm "
                 f"(média histórica {_fmt(r['media'])} mm)\nDias com chuva: {r['dias']}\n"
                 f"Acumulado {ano}: {_fmt(r['acum'])} mm\n\nPlanilha completa em anexo.")
        anexo = gerar_planilha(chuvas, destaque=(ano, mes))
        enviar_email(dest, assunto, montar_html(ano, mes, r), texto, anexo,
                     f"pluviometrico-fazenda-boa-fe-{mes_ref}.xlsx")
        erro_wa = enviar_whatsapp_mensal(ler_config(conn), ano, mes, r)
        detalhe = f"{_fmt(r['total'])} mm" + (f" · WhatsApp falhou: {erro_wa}" if erro_wa else "")
        q(conn, "INSERT INTO envios_relatorio (mes_ref, destinatarios, status, detalhe, origem, enviado_por) "
                "VALUES (%s,%s,'ok',%s,%s,%s)", (mes_ref, ", ".join(dest), detalhe[:1000], origem, por))
        return True, f"Enviado para {', '.join(dest)}" + (f" (WhatsApp falhou: {erro_wa})" if erro_wa else "")
    except Exception as e:  # registra o erro e devolve a mensagem
        q(conn, "INSERT INTO envios_relatorio (mes_ref, destinatarios, status, detalhe, origem, enviado_por) "
                "VALUES (%s,%s,'erro',%s,%s,%s)", (mes_ref, ", ".join(dest), str(e)[:1000], origem, por))
        return False, str(e)


def proximo_envio(hoje=None):
    hoje = hoje or datetime.now(FUSO).date()
    d = primeiro_dia_util(hoje.year, hoje.month)
    if d < hoje or (d == hoje and datetime.now(FUSO).hour >= HORA_ENVIO + 1):
        ano, mes = (hoje.year + 1, 1) if hoje.month == 12 else (hoje.year, hoje.month + 1)
        d = primeiro_dia_util(ano, mes)
    return d


def automatico(conn):
    agora = datetime.now(FUSO)
    hoje = agora.date()
    pdu = primeiro_dia_util(hoje.year, hoje.month)
    if hoje < pdu or (hoje == pdu and agora.hour < HORA_ENVIO) or (hoje - pdu).days > JANELA_DIAS:
        return "fora do horário de envio"
    cfg = ler_config(conn)
    if not cfg["ativo"]:
        return "envio automático desativado"
    ano, mes = mes_anterior(hoje)
    mes_ref = f"{ano}-{mes:02d}"
    if q(conn, "SELECT 1 FROM envios_relatorio WHERE mes_ref=%s AND status='ok' AND origem='automatico'",
         (mes_ref,), one=True):
        return f"{mes_ref} já enviado"
    tent = q(conn, "SELECT COUNT(*) n FROM envios_relatorio WHERE mes_ref=%s AND status='erro' AND origem='automatico'",
             (mes_ref,), one=True)["n"]
    if tent >= MAX_TENTATIVAS:
        return f"{mes_ref}: limite de {MAX_TENTATIVAS} tentativas atingido"
    ok, msg = executar_envio(conn, ano, mes, origem="automatico", destinatarios=cfg["destinatarios"])
    return f"{mes_ref}: {'OK' if ok else 'ERRO'} — {msg}"


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Envio mensal da planilha pluviométrica")
    ap.add_argument("--automatico", action="store_true", help="modo cron")
    ap.add_argument("--mes", help="AAAA-MM: envia agora o fechamento desse mês")
    ap.add_argument("--arquivo", help="só gera a planilha neste arquivo, sem enviar")
    a = ap.parse_args()
    conn = conectar()
    carimbo = datetime.now(FUSO).strftime("%Y-%m-%d %H:%M")
    if a.arquivo:
        with open(a.arquivo, "wb") as f:
            f.write(gerar_planilha(buscar_chuvas(conn)))
        print(f"{carimbo} planilha gravada em {a.arquivo}")
    elif a.mes:
        ano, mes = map(int, a.mes.split("-"))
        ok, msg = executar_envio(conn, ano, mes, origem="manual", por="linha de comando")
        print(f"{carimbo} {a.mes}: {'OK' if ok else 'ERRO'} — {msg}")
        sys.exit(0 if ok else 1)
    elif a.automatico:
        res = automatico(conn)
        if res != "fora do horário de envio":   # não enche o log nas execuções de hora em hora
            print(f"{carimbo} {res}")
    else:
        ap.print_help()
