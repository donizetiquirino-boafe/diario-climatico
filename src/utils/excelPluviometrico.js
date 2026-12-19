// Exporta os dados pluviométricos para Excel: uma aba por ano,
// com o mesmo visual da tela (cores, logo, total do ano e média histórica).
import dayjs from "dayjs";

const MESES = ["Jan","Fev","Mar","Abr","Mai","Jun","Jul","Ago","Set","Out","Nov","Dez"];
const COLS  = "ABCDEFGHIJKLM";             // A = Dia, B..M = Jan..Dez
const diasNoMes = (ano, m) => new Date(ano, m + 1, 0).getDate();
const arred = v => Math.round(v * 100) / 100;

// Cores (as mesmas da tela)
const COR = {
  azul:      "FF1A3A6E",
  laranja:   "FFC55A11",
  barra:     "FFF4B183",
  diaPar:    "FFF4B183",
  diaImpar:  "FFFFD966",
  valPar:    "FFFCE4D6",
  valImpar:  "FFFFF2CC",
  inexiste:  "FFE7E6E6",
  tt:        "FFE2741A",
  media:     "FFA9D18E",
  textoEsc:  "FF3D1C00",
  verdeEsc:  "FF1A3A00",
  borda:     "FFC97A3A",
  branco:    "FFFFFFFF",
};
const fill  = argb => ({ type: "pattern", pattern: "solid", fgColor: { argb } });
const borda = { style: "thin", color: { argb: COR.borda } };
const BORDAS = { top: borda, left: borda, bottom: borda, right: borda };
const CENTRO = { horizontal: "center", vertical: "middle" };

// Monta a grade [dia][mês] com o total de mm do ano informado
export const montarGrade = (chuvas, ano) => {
  const grid = Array.from({ length: 31 }, () => Array(12).fill(0));
  chuvas
    .filter(c => c.data.startsWith(String(ano)))
    .forEach(c => {
      const [, mm, dd] = c.data.split("-");
      const m = parseInt(mm) - 1, d = parseInt(dd) - 1;
      if (d >= 0 && d < 31 && m >= 0 && m < 12) grid[d][m] += Number(c.mm) || 0;
    });
  return grid;
};

// Carrega o logo (public/logo.png); se não achar, a planilha sai sem logo
const carregarLogo = async () => {
  try {
    const r = await fetch("/logo.png");
    if (!r.ok) return null;
    return await r.arrayBuffer();
  } catch {
    return null;
  }
};

export const exportarPluviometricoExcel = async (chuvas, mediaHist, periodoMedia = "1975–2025") => {
  const mod = await import("exceljs");          // carrega só quando clicar no botão
  const ExcelJS = mod.default ?? mod;
  const wb = new ExcelJS.Workbook();
  wb.creator = "Diário Climático — Fazenda Boa Fé";
  wb.created = new Date();

  const logoBuf = await carregarLogo();
  const logoId  = logoBuf ? wb.addImage({ buffer: logoBuf, extension: "png" }) : null;

  const anos = [...new Set(chuvas.map(c => parseInt(c.data.substring(0, 4))))]
    .filter(a => !isNaN(a))
    .sort((a, b) => a - b);

  const L_CAB = 4, L_DIA1 = 5, L_DIA31 = 35, L_TT = 36, L_MEDIA = 37, L_TOTAL = 39;
  const agora = dayjs().format("DD/MM/YYYY HH:mm");

  anos.forEach(ano => {
    const grid   = montarGrade(chuvas, ano);
    const totMes = MESES.map((_, m) => arred(grid.reduce((s, r) => s + r[m], 0)));
    const totAno = arred(totMes.reduce((a, b) => a + b, 0));

    const ws = wb.addWorksheet(String(ano), {
      views: [{ state: "frozen", xSplit: 1, ySplit: L_CAB, showGridLines: false }],
      pageSetup: {
        paperSize: 9, orientation: "landscape",
        fitToPage: true, fitToWidth: 1, fitToHeight: 1,
        horizontalCentered: true,
        margins: { left: 0.3, right: 0.3, top: 0.4, bottom: 0.4, header: 0.2, footer: 0.2 },
      },
      properties: { tabColor: { argb: ano === dayjs().year() ? "FFFF0000" : COR.laranja } },
    });
    ws.columns = [{ width: 15 }, ...MESES.map(() => ({ width: 9.5 }))];

    // ── Linha 1–2: cabeçalho azul ─────────────────────────────
    ws.mergeCells("A1:J1");
    ws.mergeCells("A2:J2");
    ws.mergeCells("K1:M2");
    const t = ws.getCell("A1");
    t.value = "<<< DADOS PLUVIOMÉTRICOS — FAZENDA BOA FÉ — CONQUISTA-MG >>>";
    t.font = { bold: true, size: 14, color: { argb: COR.branco } };
    t.alignment = { vertical: "middle", horizontal: "left", indent: 1 };
    const s = ws.getCell("A2");
    s.value = "Sistema Meteorológico · Donizete Quirino · valores em mm";
    s.font = { size: 10, italic: true, color: { argb: COR.branco } };
    s.alignment = { vertical: "middle", horizontal: "left", indent: 1 };
    ["A1", "A2"].forEach(c => { ws.getCell(c).fill = fill(COR.azul); });
    ws.getCell("K1").fill = fill(COR.branco);
    ws.getRow(1).height = 26;
    ws.getRow(2).height = 20;
    if (logoId != null) {
      ws.addImage(logoId, { tl: { col: 10.15, row: 0.1 }, ext: { width: 175, height: 56 } });
    }

    // ── Linha 3: barra ANO / POSIÇÃO ─────────────────────────
    ws.mergeCells("A3:D3");
    ws.mergeCells("E3:M3");
    const a3 = ws.getCell("A3"), e3 = ws.getCell("E3");
    a3.value = `ANO: ${ano}`;
    e3.value = `POSIÇÃO ==> ${agora}`;
    [a3, e3].forEach(c => {
      c.fill = fill(COR.barra);
      c.font = { bold: true, size: 12, color: { argb: COR.textoEsc } };
      c.alignment = { vertical: "middle", horizontal: "left", indent: 1 };
    });
    ws.getRow(3).height = 22;

    // ── Linha 4: Dia | Jan..Dez ──────────────────────────────
    const cab = ws.getRow(L_CAB);
    cab.values = ["Dia", ...MESES];
    cab.height = 20;
    cab.eachCell(c => {
      c.fill = fill(COR.laranja);
      c.font = { bold: true, color: { argb: COR.branco } };
      c.alignment = CENTRO;
      c.border = BORDAS;
    });

    // ── Dias 01..31 ──────────────────────────────────────────
    for (let d = 0; d < 31; d++) {
      const row = ws.getRow(L_DIA1 + d);
      const par = d % 2 === 0;
      const cd = row.getCell(1);
      cd.value = String(d + 1).padStart(2, "0");
      cd.fill = fill(par ? COR.diaPar : COR.diaImpar);
      cd.font = { bold: true, color: { argb: COR.textoEsc } };
      cd.alignment = CENTRO;
      cd.border = BORDAS;

      for (let m = 0; m < 12; m++) {
        const c = row.getCell(m + 2);
        const existe = d < diasNoMes(ano, m);
        const v = grid[d][m];
        c.value = existe && v > 0 ? arred(v) : null;
        c.fill = fill(!existe ? COR.inexiste : (par ? COR.valPar : COR.valImpar));
        c.font = { bold: true, color: { argb: COR.azul } };
        c.alignment = CENTRO;
        c.border = BORDAS;
      }
      row.height = 16;
    }

    // ── TT do ano (fórmula) ──────────────────────────────────
    const tt = ws.getRow(L_TT);
    tt.getCell(1).value = `TT ${ano}`;
    for (let m = 0; m < 12; m++) {
      const col = COLS[m + 1];
      tt.getCell(m + 2).value = { formula: `SUM(${col}${L_DIA1}:${col}${L_DIA31})`, result: totMes[m] };
    }
    tt.height = 20;
    tt.eachCell(c => {
      c.fill = fill(COR.tt);
      c.font = { bold: true, color: { argb: COR.branco } };
      c.alignment = CENTRO;
      c.border = BORDAS;
      if (c.col > 1) c.numFmt = "#,##0.00";
    });

    // ── Média histórica ──────────────────────────────────────
    const md = ws.getRow(L_MEDIA);
    md.values = [`Média ${periodoMedia}`, ...mediaHist.map(arred)];
    md.height = 20;
    md.eachCell(c => {
      c.fill = fill(COR.media);
      c.font = { bold: true, size: c.col === 1 ? 9 : 11, color: { argb: COR.verdeEsc } };
      c.alignment = { ...CENTRO, wrapText: true };
      c.border = BORDAS;
      if (c.col > 1) c.numFmt = "#,##0.00";
    });

    // ── Total do ano ─────────────────────────────────────────
    ws.mergeCells(`B${L_TOTAL}:C${L_TOTAL}`);
    const lt = ws.getCell(`A${L_TOTAL}`);
    const vt = ws.getCell(`B${L_TOTAL}`);
    lt.value = `Total ${ano}`;
    vt.value = { formula: `SUM(B${L_TT}:M${L_TT})`, result: totAno };
    vt.numFmt = '#,##0.00" mm"';
    [lt, vt].forEach(c => {
      c.fill = fill(COR.azul);
      c.font = { bold: true, size: 12, color: { argb: COR.branco } };
      c.alignment = CENTRO;
      c.border = BORDAS;
    });
    ws.getRow(L_TOTAL).height = 22;

    ws.pageSetup.printArea = `A1:M${L_TOTAL}`;
  });

  if (!anos.length) wb.addWorksheet("Sem dados").getCell("A1").value = "Sem dados de chuva";

  // Abre o arquivo já na aba do ano mais recente
  wb.views = [{ activeTab: Math.max(0, anos.length - 1), firstSheet: 0, visibility: "visible" }];

  // Download
  const buf  = await wb.xlsx.writeBuffer();
  const blob = new Blob([buf], { type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" });
  const url  = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `pluviometrico-fazenda-boa-fe-${dayjs().format("YYYY-MM-DD")}.xlsx`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
};
