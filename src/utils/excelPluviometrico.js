// Exporta os dados pluviométricos para Excel: uma aba por ano,
// no mesmo layout da tela (dia × mês, total do ano e média histórica).
import dayjs from "dayjs";

const MESES = ["Jan","Fev","Mar","Abr","Mai","Jun","Jul","Ago","Set","Out","Nov","Dez"];
const COLS  = "ABCDEFGHIJKLM";             // A = Dia, B..M = Jan..Dez
const diasNoMes = (ano, m) => new Date(ano, m + 1, 0).getDate();
const arred = v => Math.round(v * 100) / 100;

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

export const exportarPluviometricoExcel = async (chuvas, mediaHist) => {
  const XLSX = await import("xlsx");     // carrega só quando clicar no botão
  const wb = XLSX.utils.book_new();

  const anos = [...new Set(chuvas.map(c => parseInt(c.data.substring(0, 4))))]
    .filter(a => !isNaN(a))
    .sort((a, b) => a - b);

  const L_CAB = 4;               // linha do cabeçalho Dia/Jan..Dez
  const L_DIA1 = L_CAB + 1;      // linha do dia 01
  const L_DIA31 = L_CAB + 31;    // linha do dia 31
  const L_TT = L_DIA31 + 1;      // linha do total do ano
  const L_MEDIA = L_TT + 1;      // linha da média histórica
  const L_TOTAL = L_MEDIA + 2;   // linha "Total do ano"

  anos.forEach(ano => {
    const grid = montarGrade(chuvas, ano);
    const totMes = MESES.map((_, m) => arred(grid.reduce((s, r) => s + r[m], 0)));
    const totAno = arred(totMes.reduce((a, b) => a + b, 0));

    const aoa = [
      [`DADOS PLUVIOMÉTRICOS — FAZENDA BOA FÉ — CONQUISTA-MG — ANO ${ano}`],
      [`Valores em mm · Exportado em ${dayjs().format("DD/MM/YYYY HH:mm")}`],
      [],
      ["Dia", ...MESES],
    ];
    for (let d = 0; d < 31; d++) {
      aoa.push([
        String(d + 1).padStart(2, "0"),
        ...MESES.map((_, m) =>
          d >= diasNoMes(ano, m) ? "–" : (grid[d][m] > 0 ? arred(grid[d][m]) : null)
        ),
      ]);
    }
    aoa.push([`TT ${ano}`, ...totMes]);
    aoa.push(["Média 1975–2025", ...mediaHist]);
    aoa.push([]);
    aoa.push([`Total do ano ${ano}`, totAno]);

    const ws = XLSX.utils.aoa_to_sheet(aoa);

    // Totais como fórmula (se alguém corrigir um valor na planilha, o total acompanha)
    for (let m = 0; m < 12; m++) {
      const col = COLS[m + 1];
      ws[`${col}${L_TT}`] = { t: "n", v: totMes[m], f: `SUM(${col}${L_DIA1}:${col}${L_DIA31})`, z: "#,##0.00" };
      ws[`${col}${L_MEDIA}`].z = "#,##0.00";
    }
    ws[`B${L_TOTAL}`] = { t: "n", v: totAno, f: `SUM(B${L_TT}:M${L_TT})`, z: "#,##0.00" };

    ws["!cols"] = [{ wch: 16 }, ...MESES.map(() => ({ wch: 9 }))];
    ws["!merges"] = [
      { s: { r: 0, c: 0 }, e: { r: 0, c: 12 } },
      { s: { r: 1, c: 0 }, e: { r: 1, c: 12 } },
    ];
    XLSX.utils.book_append_sheet(wb, ws, String(ano));
  });

  if (!anos.length) {
    XLSX.utils.book_append_sheet(wb, XLSX.utils.aoa_to_sheet([["Sem dados de chuva"]]), "Sem dados");
  }

  XLSX.writeFile(wb, `pluviometrico-fazenda-boa-fe-${dayjs().format("YYYY-MM-DD")}.xlsx`);
};
