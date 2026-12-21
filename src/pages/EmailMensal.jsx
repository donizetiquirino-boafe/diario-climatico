import { useState, useEffect } from "react";
import dayjs from "dayjs";
import "dayjs/locale/pt-br";
import { C } from "../utils/theme";
import { buscarConfigEmail, salvarConfigEmail, enviarRelatorioAgora, testarWhatsapp,
  buscarGruposWhatsapp } from "../api/db";

dayjs.locale("pt-br");

const F = "'Inter',sans-serif";
const VERMELHO = "#f87171";
const inp = {
  background: C.surface2, border: `1px solid ${C.border}`, borderRadius: 8,
  padding: "10px 12px", color: C.text, fontSize: 14, fontFamily: F, outline: "none", boxSizing: "border-box",
};
const btn = (bg, extra = {}) => ({
  background: bg, color: "#fff", border: "none", borderRadius: 8, padding: "10px 18px",
  fontSize: 13, fontWeight: 700, cursor: "pointer", fontFamily: F, whiteSpace: "nowrap", ...extra,
});
const card = {
  background: C.surface, border: `1px solid ${C.border}`, borderRadius: 14, padding: 20, marginBottom: 16,
};
const titulo = { color: C.text, fontSize: 15, fontWeight: 700, margin: "0 0 4px" };
const sub = { color: C.textMuted, fontSize: 12, margin: "0 0 14px" };
const th = { padding: "8px 10px", textAlign: "left", fontSize: 12, fontWeight: 700, color: C.textSec, whiteSpace: "nowrap" };
const td = { padding: "8px 10px", fontSize: 12.5, color: C.text, borderTop: `1px solid ${C.border}`, verticalAlign: "top" };

const nomeMes = (ref) => (ref ? dayjs(`${ref}-01`).format("MMMM/YYYY") : "");

function Badge({ cor, children }) {
  return (
    <span style={{ background: cor + "22", color: cor, border: `1px solid ${cor}55`, borderRadius: 20,
      padding: "2px 10px", fontSize: 11, fontWeight: 700, whiteSpace: "nowrap" }}>{children}</span>
  );
}

export default function EmailMensal() {
  const [cfg, setCfg]         = useState(null);
  const [dest, setDest]       = useState([]);
  const [ativo, setAtivo]     = useState(true);
  const [avisoAtivo, setAvisoAtivo] = useState(true);
  const [waAtivo, setWaAtivo] = useState(true);
  const [waDest, setWaDest]   = useState([]);
  const [novoWa, setNovoWa]   = useState("");
  const [testandoWa, setTestandoWa] = useState(false);
  const [waGrupos, setWaGrupos] = useState([]);
  const [disponiveis, setDisponiveis] = useState(null);
  const [buscandoGrupos, setBuscandoGrupos] = useState(false);
  const [novo, setNovo]       = useState("");
  const [mesEnvio, setMesEnvio] = useState("");
  const [msg, setMsg]         = useState(null);
  const [salvando, setSalvando] = useState(false);
  const [enviando, setEnviando] = useState(false);

  const carregar = async () => {
    try {
      const r = await buscarConfigEmail();
      setCfg(r);
      setDest(r.destinatarios);
      setAtivo(r.ativo);
      setAvisoAtivo(r.avisoAtivo);
      setWaAtivo(r.whatsappAtivo);
      setWaDest(r.whatsappDestinos);
      setWaGrupos(r.whatsappGrupos || []);
      setMesEnvio(m => m || r.mesAnterior);
    } catch (e) {
      setMsg({ cor: VERMELHO, t: e.message });
    }
  };
  useEffect(() => { carregar(); }, []);

  const alterado = cfg && (ativo !== cfg.ativo || avisoAtivo !== cfg.avisoAtivo
    || dest.join(",") !== cfg.destinatarios.join(",")
    || waAtivo !== cfg.whatsappAtivo || waDest.join(",") !== cfg.whatsappDestinos.join(",")
    || waGrupos.map(g => g.id).join(",") !== (cfg.whatsappGrupos || []).map(g => g.id).join(","));

  const buscarGrupos = async () => {
    setBuscandoGrupos(true);
    setMsg(null);
    try {
      const r = await buscarGruposWhatsapp();
      setDisponiveis(r.grupos);
      if (!r.grupos.length) setMsg({ cor: "#f59e0b", t: "O número do sistema não participa de nenhum grupo." });
    } catch (e) {
      setMsg({ cor: VERMELHO, t: `Não foi possível listar os grupos: ${e.message}` });
    } finally {
      setBuscandoGrupos(false);
    }
  };

  const fmtFone = (n) => {
    const m = String(n).match(/^55(\d{2})(\d{4,5})(\d{4})$/);
    return m ? `(${m[1]}) ${m[2]}-${m[3]}` : n;
  };
  const adicionarWa = () => {
    let d = novoWa.replace(/\D/g, "");
    if (!d) return;
    if (d.length === 10 || d.length === 11) d = "55" + d;
    if (!/^55\d{10,11}$/.test(d)) return setMsg({ cor: VERMELHO, t: `Número inválido: ${novoWa} (use DDD + número)` });
    if (!waDest.includes(d)) setWaDest([...waDest, d]);
    setNovoWa("");
    setMsg(null);
  };
  const testarWa = async () => {
    if (alterado) return setMsg({ cor: VERMELHO, t: "Salve as alterações antes de testar." });
    setTestandoWa(true);
    setMsg(null);
    try {
      const r = await testarWhatsapp();
      setMsg({ cor: C.green, t: `✓ ${r.mensagem}` });
    } catch (e) {
      setMsg({ cor: VERMELHO, t: `Falha no WhatsApp: ${e.message}` });
    } finally {
      setTestandoWa(false);
    }
  };

  const adicionar = () => {
    const e = novo.trim().toLowerCase();
    if (!e) return;
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(e)) return setMsg({ cor: VERMELHO, t: `E-mail inválido: ${e}` });
    if (!dest.includes(e)) setDest([...dest, e]);
    setNovo("");
    setMsg(null);
  };

  const salvar = async () => {
    setSalvando(true);
    setMsg(null);
    try {
      await salvarConfigEmail({ destinatarios: dest, ativo, avisoAtivo, whatsappAtivo: waAtivo,
        whatsappDestinos: waDest, whatsappGrupos: waGrupos });
      setMsg({ cor: C.green, t: "✓ Configuração salva!" });
      await carregar();
    } catch (e) {
      setMsg({ cor: VERMELHO, t: e.message });
    } finally {
      setSalvando(false);
    }
  };

  const enviarAgora = async () => {
    if (alterado) return setMsg({ cor: VERMELHO, t: "Salve os destinatários antes de enviar." });
    if (!window.confirm(`Enviar agora a planilha com o fechamento de ${nomeMes(mesEnvio)} para ${dest.join(", ")}?`)) return;
    setEnviando(true);
    setMsg(null);
    try {
      const r = await enviarRelatorioAgora(mesEnvio);
      setMsg({ cor: C.green, t: `✓ ${r.mensagem}` });
    } catch (e) {
      setMsg({ cor: VERMELHO, t: `Falha no envio: ${e.message}` });
    } finally {
      setEnviando(false);
      carregar();
    }
  };

  if (!cfg) {
    return <div style={{ padding: 40, textAlign: "center", color: msg ? VERMELHO : C.textMuted, fontFamily: F }}>
      {msg ? msg.t : "Carregando..."}</div>;
  }

  const prox = dayjs(cfg.proximoEnvio);
  const mesDoProx = prox.subtract(1, "month").format("MMMM/YYYY");

  return (
    <div style={{ padding: "16px 12px", fontFamily: F }}>

      {/* Situação */}
      <div style={card}>
        <h3 style={titulo}>📧 Envio mensal da planilha pluviométrica</h3>
        <p style={sub}>No 1º dia útil de cada mês, às {cfg.horaEnvio}:00, a planilha completa (uma aba por ano)
          é enviada por e-mail com o resumo do mês que fechou.</p>

        <div style={{ display: "flex", flexWrap: "wrap", gap: 10, alignItems: "center" }}>
          {!cfg.smtpConfigurado
            ? <Badge cor={VERMELHO}>⚠ Conta de e-mail (SMTP) não configurada na VPS</Badge>
            : ativo && cfg.ativo
              ? <Badge cor={C.green}>● Próximo envio: {prox.format("dddd, DD/MM/YYYY")} às {cfg.horaEnvio}:00 — {mesDoProx}</Badge>
              : <Badge cor="#f59e0b">⏸ Envio automático desativado</Badge>}
        </div>

        <label style={{ display: "flex", alignItems: "center", gap: 8, marginTop: 14, color: C.text,
          fontSize: 14, cursor: "pointer" }}>
          <input type="checkbox" checked={ativo} onChange={e => setAtivo(e.target.checked)}
            style={{ width: 18, height: 18, cursor: "pointer" }} />
          Envio automático do fechamento mensal
        </label>
        {alterado && <small style={{ color: "#f59e0b", fontSize: 12 }}>Alterações não salvas — clique em 💾 Salvar abaixo.</small>}
      </div>

      {/* Aviso a cada apontamento */}
      <div style={card}>
        <h3 style={titulo}>🌧️ Aviso a cada apontamento de chuva</h3>
        <p style={sub}>Quando uma chuva é lançada, corrigida ou excluída, os destinatários recebem um e-mail com o que
          mudou e as medições do mês. O aviso sai cerca de 2 a 3 minutos depois da última alteração, então vários
          lançamentos seguidos chegam juntos em um e-mail só.</p>
        <label style={{ display: "flex", alignItems: "center", gap: 8, color: C.text, fontSize: 14, cursor: "pointer" }}>
          <input type="checkbox" checked={avisoAtivo} onChange={e => setAvisoAtivo(e.target.checked)}
            style={{ width: 18, height: 18, cursor: "pointer" }} />
          Avisar a cada novo apontamento
        </label>
      </div>

      {/* Destinatários */}
      <div style={card}>
        <h3 style={titulo}>Destinatários</h3>
        <p style={sub}>Quem recebe o fechamento mensal e os avisos de chuva.</p>

        <div style={{ display: "grid", gap: 8, marginBottom: 12 }}>
          {dest.map(e => (
            <div key={e} style={{ display: "flex", alignItems: "center", gap: 10, background: C.surface2,
              border: `1px solid ${C.border}`, borderRadius: 8, padding: "8px 12px" }}>
              <span style={{ color: C.text, fontSize: 14, flex: 1, wordBreak: "break-all" }}>{e}</span>
              <button onClick={() => setDest(dest.filter(x => x !== e))} title="Remover"
                style={btn("transparent", { color: VERMELHO, border: `1px solid ${VERMELHO}55`, padding: "4px 10px" })}>
                Remover</button>
            </div>
          ))}
          {!dest.length && <div style={{ color: C.textMuted, fontSize: 13 }}>Nenhum destinatário.</div>}
        </div>

        <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
          <input value={novo} onChange={e => setNovo(e.target.value)} placeholder="nome@empresa.com"
            onKeyDown={e => e.key === "Enter" && adicionar()} type="email"
            style={{ ...inp, flex: 1, minWidth: 220 }} />
          <button onClick={adicionar} style={btn(C.surface2, { color: C.text, border: `1px solid ${C.border}` })}>
            ➕ Adicionar</button>
          <button onClick={salvar} disabled={!alterado || salvando}
            style={btn(C.primary, { opacity: !alterado || salvando ? 0.5 : 1,
              cursor: !alterado || salvando ? "default" : "pointer" })}>
            {salvando ? "Salvando..." : "💾 Salvar"}</button>
        </div>
      </div>

      {/* WhatsApp */}
      <div style={card}>
        <h3 style={titulo}>💬 WhatsApp</h3>
        <p style={sub}>Os avisos de chuva e o resumo do fechamento mensal também saem pelo WhatsApp.
          A planilha continua indo só por e-mail.</p>
        {!cfg.zapiConfigurado && (
          <div style={{ marginBottom: 12 }}><Badge cor={VERMELHO}>⚠ WhatsApp (Z-API) não configurado na VPS</Badge></div>
        )}
        <label style={{ display: "flex", alignItems: "center", gap: 8, color: C.text, fontSize: 14, cursor: "pointer",
          marginBottom: 14 }}>
          <input type="checkbox" checked={waAtivo} onChange={e => setWaAtivo(e.target.checked)}
            style={{ width: 18, height: 18, cursor: "pointer" }} />
          Enviar também pelo WhatsApp
        </label>
        <div style={{ display: "grid", gap: 8, marginBottom: 12 }}>
          {waDest.map(n => (
            <div key={n} style={{ display: "flex", alignItems: "center", gap: 10, background: C.surface2,
              border: `1px solid ${C.border}`, borderRadius: 8, padding: "8px 12px" }}>
              <span style={{ color: C.text, fontSize: 14, flex: 1 }}>📱 {fmtFone(n)}</span>
              <button onClick={() => setWaDest(waDest.filter(x => x !== n))}
                style={btn("transparent", { color: VERMELHO, border: `1px solid ${VERMELHO}55`, padding: "4px 10px" })}>
                Remover</button>
            </div>
          ))}
          {waGrupos.map(g => (
            <div key={g.id} style={{ display: "flex", alignItems: "center", gap: 10, background: C.surface2,
              border: `1px solid ${C.border}`, borderRadius: 8, padding: "8px 12px" }}>
              <span style={{ color: C.text, fontSize: 14, flex: 1 }}>👥 {g.nome} <small style={{ color: C.textMuted }}>(grupo)</small></span>
              <button onClick={() => setWaGrupos(waGrupos.filter(x => x.id !== g.id))}
                style={btn("transparent", { color: VERMELHO, border: `1px solid ${VERMELHO}55`, padding: "4px 10px" })}>
                Remover</button>
            </div>
          ))}
          {!waDest.length && !waGrupos.length && <div style={{ color: C.textMuted, fontSize: 13 }}>Nenhum número ou grupo.</div>}
        </div>
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
          <input value={novoWa} onChange={e => setNovoWa(e.target.value)} placeholder="(34) 99999-8888"
            onKeyDown={e => e.key === "Enter" && adicionarWa()} inputMode="tel"
            style={{ ...inp, flex: 1, minWidth: 180 }} />
          <button onClick={adicionarWa} style={btn(C.surface2, { color: C.text, border: `1px solid ${C.border}` })}>
            ➕ Adicionar</button>
          <button onClick={testarWa} disabled={testandoWa || !cfg.zapiConfigurado || (!waDest.length && !waGrupos.length)}
            style={btn("#25d366", { opacity: testandoWa || !cfg.zapiConfigurado || (!waDest.length && !waGrupos.length) ? 0.5 : 1 })}>
            {testandoWa ? "Enviando..." : "📲 Enviar teste"}</button>
        </div>

        {/* Grupos */}
        <div style={{ marginTop: 14, paddingTop: 14, borderTop: `1px solid ${C.border}` }}>
          <div style={{ display: "flex", alignItems: "center", gap: 10, flexWrap: "wrap" }}>
            <span style={{ color: C.text, fontSize: 14, fontWeight: 600, flex: 1 }}>👥 Enviar para um grupo</span>
            <button onClick={buscarGrupos} disabled={buscandoGrupos || !cfg.zapiConfigurado}
              style={btn(C.surface2, { color: C.text, border: `1px solid ${C.border}`,
                opacity: buscandoGrupos || !cfg.zapiConfigurado ? 0.5 : 1 })}>
              {buscandoGrupos ? "Buscando..." : "🔎 Buscar grupos"}</button>
          </div>
          <small style={{ display: "block", color: C.textMuted, fontSize: 11.5, marginTop: 4 }}>
            O número do sistema precisa participar do grupo. Crie o grupo no celular do sistema (ou adicione o número)
            e depois clique em Buscar grupos.</small>
          {disponiveis && disponiveis.length > 0 && (
            <div style={{ display: "grid", gap: 6, marginTop: 10 }}>
              {disponiveis.map(g => {
                const ja = waGrupos.some(x => x.id === g.id);
                return (
                  <div key={g.id} style={{ display: "flex", alignItems: "center", gap: 10, padding: "6px 12px",
                    border: `1px dashed ${C.border}`, borderRadius: 8 }}>
                    <span style={{ color: C.text, fontSize: 13.5, flex: 1 }}>{g.nome}</span>
                    <button onClick={() => !ja && setWaGrupos([...waGrupos, g])} disabled={ja}
                      style={btn(ja ? C.surface2 : "#25d366", { padding: "4px 12px", color: ja ? C.textMuted : "#fff",
                        cursor: ja ? "default" : "pointer" })}>
                      {ja ? "✓ Adicionado" : "➕ Adicionar"}</button>
                  </div>
                );
              })}
            </div>
          )}
        </div>
        <small style={{ display: "block", color: C.textMuted, fontSize: 11.5, marginTop: 8 }}>
          Depois de adicionar ou remover números, clique em 💾 Salvar (no quadro de destinatários).</small>
      </div>

      {/* Enviar agora */}
      <div style={card}>
        <h3 style={titulo}>Enviar agora</h3>
        <p style={sub}>Para testar ou reenviar o fechamento de um mês.</p>
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap", alignItems: "center" }}>
          <input type="month" value={mesEnvio} onChange={e => setMesEnvio(e.target.value)}
            max={dayjs().format("YYYY-MM")} style={{ ...inp, colorScheme: "dark" }} />
          <button onClick={enviarAgora} disabled={enviando || !mesEnvio || !dest.length || !cfg.smtpConfigurado}
            style={btn("#1d6f42", { opacity: enviando || !cfg.smtpConfigurado ? 0.6 : 1 })}>
            {enviando ? "Enviando..." : "📤 Enviar agora"}</button>
          {mesEnvio && <span style={{ color: C.textMuted, fontSize: 12 }}>Fechamento de {nomeMes(mesEnvio)}</span>}
        </div>
      </div>

      {msg && (
        <div style={{ ...card, borderColor: msg.cor + "88", color: msg.cor, fontSize: 14, padding: "12px 16px" }}>
          {msg.t}
        </div>
      )}

      {/* Histórico */}
      <div style={card}>
        <h3 style={titulo}>Histórico de envios</h3>
        <p style={sub}>Últimos 30 envios.</p>
        {!cfg.historico.length ? (
          <div style={{ color: C.textMuted, fontSize: 13 }}>Nenhum envio ainda.</div>
        ) : (
          <div style={{ overflowX: "auto" }}>
            <table style={{ borderCollapse: "collapse", width: "100%" }}>
              <thead>
                <tr>
                  <th style={th}>Mês</th><th style={th}>Enviado em</th><th style={th}>Situação</th>
                  <th style={th}>Origem</th><th style={th}>Detalhe</th>
                </tr>
              </thead>
              <tbody>
                {cfg.historico.map(h => (
                  <tr key={h.id}>
                    <td style={{ ...td, whiteSpace: "nowrap", fontWeight: 600 }}>{nomeMes(h.mesRef)}</td>
                    <td style={{ ...td, whiteSpace: "nowrap" }}>{dayjs(h.enviadoEm).format("DD/MM/YYYY HH:mm")}</td>
                    <td style={td}>{h.status === "ok"
                      ? <Badge cor={C.green}>✓ Enviado</Badge>
                      : <Badge cor={VERMELHO}>✗ Erro</Badge>}</td>
                    <td style={{ ...td, whiteSpace: "nowrap" }}>
                      {h.origem === "aviso" ? "🌧️ Aviso de chuva"
                        : h.origem === "automatico" ? "📅 Fechamento automático"
                        : `📤 Manual${h.enviadoPor ? ` · ${h.enviadoPor}` : ""}`}</td>
                    <td style={{ ...td, color: h.status === "ok" ? C.textSec : VERMELHO }}>
                      {h.detalhe}{h.status === "ok" && <div style={{ color: C.textMuted, fontSize: 11 }}>{h.destinatarios}</div>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
