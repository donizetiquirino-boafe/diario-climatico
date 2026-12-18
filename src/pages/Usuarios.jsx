import { useState, useEffect } from "react";
import dayjs from "dayjs";
import { C } from "../utils/theme";
import { listarUsuarios, criarUsuario, editarUsuario, excluirUsuario } from "../api/db";

const F = "'Inter',sans-serif";

const inp = {
  width: "100%", background: C.surface2, border: `1px solid ${C.border}`, borderRadius: 8,
  padding: "10px 12px", color: C.text, fontSize: 14, fontFamily: F, outline: "none", boxSizing: "border-box",
};
const lbl = { display: "block", color: C.textSec, fontSize: 12, marginBottom: 4, fontWeight: 600 };
const btn = (bg, extra = {}) => ({
  background: bg, color: "#fff", border: "none", borderRadius: 7, padding: "6px 12px",
  fontSize: 12, fontWeight: 700, cursor: "pointer", fontFamily: F, whiteSpace: "nowrap", ...extra,
});
const th = { padding: "10px 12px", textAlign: "left", fontSize: 12, fontWeight: 700, color: "#fff", whiteSpace: "nowrap" };
const td = { padding: "10px 12px", fontSize: 13, color: C.text, borderTop: `1px solid ${C.border}`, whiteSpace: "nowrap" };

function Badge({ cor, children }) {
  return (
    <span style={{ background: cor + "22", color: cor, border: `1px solid ${cor}55`, borderRadius: 20,
      padding: "2px 10px", fontSize: 11, fontWeight: 700 }}>{children}</span>
  );
}

function ModalUsuario({ usuario, onFechar, onSalvo }) {
  const novo = !usuario;
  const [login, setLogin]   = useState(usuario?.usuario ?? "");
  const [nome, setNome]     = useState(usuario?.nome ?? "");
  const [perfil, setPerfil] = useState(usuario?.perfil ?? "operador");
  const [senha, setSenha]   = useState("");
  const [senha2, setSenha2] = useState("");
  const [erro, setErro]     = useState("");
  const [salvando, setSalvando] = useState(false);

  const salvar = async () => {
    setErro("");
    if (novo && !senha) return setErro("Informe a senha.");
    if (senha !== senha2) return setErro("As senhas não conferem.");
    setSalvando(true);
    try {
      if (novo) await criarUsuario({ usuario: login.trim().toLowerCase(), nome: nome.trim(), perfil, senha });
      else await editarUsuario(usuario.id, { nome: nome.trim(), perfil, ativo: usuario.ativo, senha });
      onSalvo(novo ? "✓ Usuário criado!" : "✓ Usuário atualizado!");
    } catch (e) {
      setErro(e.message);
    } finally {
      setSalvando(false);
    }
  };

  return (
    <div style={{ position: "fixed", inset: 0, background: "#000a", zIndex: 200, display: "flex",
      alignItems: "center", justifyContent: "center", padding: 16 }}>
      <div style={{ background: C.surface, border: `1px solid ${C.border}`, borderRadius: 16, padding: 24,
        width: "100%", maxWidth: 400, fontFamily: F }}>
        <h3 style={{ color: C.text, margin: "0 0 18px", fontSize: 16 }}>
          {novo ? "➕ Novo usuário" : `✏️ Editar · ${usuario.usuario}`}
        </h3>

        <div style={{ display: "grid", gap: 12 }}>
          <div>
            <label style={lbl}>Usuário (login)</label>
            <input value={login} onChange={e => setLogin(e.target.value.toLowerCase().replace(/\s/g, ""))}
              disabled={!novo} placeholder="ex.: carlos" autoFocus={novo}
              style={{ ...inp, opacity: novo ? 1 : 0.6 }} />
            {novo && <small style={{ color: C.textMuted, fontSize: 11 }}>
              Letras minúsculas, números, ponto, hífen ou _. Não pode ser alterado depois.</small>}
          </div>
          <div>
            <label style={lbl}>Nome</label>
            <input value={nome} onChange={e => setNome(e.target.value)} placeholder="ex.: CARLOS CEZAR" style={inp} />
          </div>
          <div>
            <label style={lbl}>Perfil</label>
            <select value={perfil} onChange={e => setPerfil(e.target.value)} style={inp}>
              <option value="operador">Operador — registra, edita e consulta</option>
              <option value="admin">Administrador — tudo + gerenciar usuários</option>
            </select>
          </div>
          <div>
            <label style={lbl}>{novo ? "Senha" : "Nova senha (deixe em branco para manter)"}</label>
            <input type="password" value={senha} onChange={e => setSenha(e.target.value)}
              placeholder="mínimo 6 caracteres" style={inp} autoComplete="new-password" />
          </div>
          {(novo || senha) && (
            <div>
              <label style={lbl}>Repita a senha</label>
              <input type="password" value={senha2} onChange={e => setSenha2(e.target.value)} style={inp}
                autoComplete="new-password" />
            </div>
          )}
        </div>

        {erro && <p style={{ color: C.red, fontSize: 13, margin: "14px 0 0" }}>{erro}</p>}

        <div style={{ display: "flex", gap: 10, marginTop: 20 }}>
          <button onClick={salvar} disabled={salvando}
            style={btn(C.primary, { flex: 1, padding: "11px 0", fontSize: 14, opacity: salvando ? 0.6 : 1 })}>
            {salvando ? "Salvando..." : "💾 Salvar"}
          </button>
          <button onClick={onFechar}
            style={btn("transparent", { flex: 1, padding: "11px 0", fontSize: 14, color: C.textSec, border: `1px solid ${C.border}` })}>
            Cancelar
          </button>
        </div>
      </div>
    </div>
  );
}

export default function Usuarios({ usuarioLogado }) {
  const [lista, setLista]     = useState([]);
  const [loading, setLoading] = useState(true);
  const [modal, setModal]     = useState(null); // null | "novo" | objeto usuário
  const [toast, setToast]     = useState(null);

  const showToast = (msg, cor = C.green) => { setToast({ msg, cor }); setTimeout(() => setToast(null), 2800); };

  const carregar = async () => {
    try { setLista(await listarUsuarios()); }
    catch (e) { showToast(e.message, C.red); }
    finally { setLoading(false); }
  };

  useEffect(() => { carregar(); }, []);

  const alternarAtivo = async (u) => {
    const acao = u.ativo ? "Desativar" : "Ativar";
    if (!confirm(`${acao} o usuário ${u.nome}?`)) return;
    try {
      await editarUsuario(u.id, { nome: u.nome, perfil: u.perfil, ativo: !u.ativo });
      showToast(u.ativo ? "Usuário desativado." : "✓ Usuário ativado!", u.ativo ? C.yellow : C.green);
      carregar();
    } catch (e) { showToast(e.message, C.red); }
  };

  const excluir = async (u) => {
    if (!confirm(`Excluir definitivamente o usuário ${u.nome}?\n\nOs registros lançados por ele continuam no sistema.`)) return;
    try { await excluirUsuario(u.id); showToast("Usuário excluído.", C.red); carregar(); }
    catch (e) { showToast(e.message, C.red); }
  };

  return (
    <div style={{ padding: 16, fontFamily: F }}>
      {toast && (
        <div style={{ position: "fixed", top: 16, right: 16, background: toast.cor, color: "#020817", zIndex: 300,
          padding: "10px 18px", borderRadius: 10, fontWeight: 700, fontSize: 13 }}>{toast.msg}</div>
      )}

      <div style={{ background: C.surface, border: `1px solid ${C.border}`, borderRadius: 16, padding: 20 }}>
        <div style={{ display: "flex", alignItems: "center", gap: 12, flexWrap: "wrap", marginBottom: 16 }}>
          <h2 style={{ color: C.text, fontSize: 17, margin: 0 }}>👤 Gerenciar Usuários</h2>
          <button onClick={() => setModal("novo")} style={btn(C.primary, { marginLeft: "auto", padding: "9px 16px", fontSize: 13 })}>
            ➕ Novo Usuário
          </button>
        </div>

        {loading ? (
          <p style={{ color: C.textMuted, textAlign: "center", padding: 30 }}>Carregando...</p>
        ) : (
          <div style={{ overflowX: "auto", borderRadius: 10, border: `1px solid ${C.border}` }}>
            <table style={{ width: "100%", borderCollapse: "collapse" }}>
              <thead>
                <tr style={{ background: "#0c4a6e" }}>
                  <th style={th}>Usuário</th>
                  <th style={th}>Nome</th>
                  <th style={th}>Perfil</th>
                  <th style={th}>Status</th>
                  <th style={th}>Último acesso</th>
                  <th style={{ ...th, textAlign: "center" }}>Ações</th>
                </tr>
              </thead>
              <tbody>
                {lista.map(u => {
                  const eu = u.id === usuarioLogado.id;
                  return (
                    <tr key={u.id} style={{ opacity: u.ativo ? 1 : 0.55 }}>
                      <td style={{ ...td, fontWeight: 700 }}>{u.usuario}</td>
                      <td style={td}>{u.nome}{eu && <span style={{ color: C.textMuted, fontSize: 11 }}> (você)</span>}</td>
                      <td style={td}>
                        {u.perfil === "admin" ? <Badge cor={C.yellow}>⭐ Admin</Badge> : <Badge cor={C.blue}>Operador</Badge>}
                      </td>
                      <td style={td}>{u.ativo ? <Badge cor={C.green}>Ativo</Badge> : <Badge cor={C.red}>Inativo</Badge>}</td>
                      <td style={{ ...td, color: C.textSec }}>
                        {u.ultimoAcesso ? dayjs(u.ultimoAcesso).format("DD/MM/YYYY HH:mm") : "—"}
                      </td>
                      <td style={{ ...td, textAlign: "center" }}>
                        <div style={{ display: "inline-flex", gap: 6 }}>
                          <button onClick={() => setModal(u)} style={btn("#2563eb")}>✏️ Editar</button>
                          {!eu && (
                            <button onClick={() => alternarAtivo(u)} style={btn(u.ativo ? "#ea580c" : "#16a34a")}>
                              {u.ativo ? "⏸ Desativar" : "▶ Ativar"}
                            </button>
                          )}
                          {!eu && <button onClick={() => excluir(u)} title="Excluir" style={btn("#dc2626")}>🗑</button>}
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {modal && (
        <ModalUsuario
          usuario={modal === "novo" ? null : modal}
          onFechar={() => setModal(null)}
          onSalvo={(msg) => { setModal(null); showToast(msg); carregar(); }}
        />
      )}
    </div>
  );
}
