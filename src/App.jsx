import { useState, useEffect } from "react";
import { C } from "./utils/theme";
import Registrar  from "./pages/Registrar";
import Historico  from "./pages/Historico";
import Graficos   from "./pages/Graficos";
import Relatorios    from "./pages/Relatorios";
import Mensal        from "./pages/Mensal";
import Pluviometrico from "./pages/Pluviometrico";
import Usuarios      from "./pages/Usuarios";
import EmailMensal   from "./pages/EmailMensal";
import { login, logout, verificarSessao, alterarMinhaSenha } from "./api/db";

const TABS = [
  { key:"registrar",  label:"✏️ Registrar" },
  { key:"historico",  label:"📋 Histórico" },
  { key:"graficos",   label:"📈 Gráficos"  },
  { key:"relatorios", label:"📤 Relatórios" },
  { key:"mensal",        label:"📅 Mensal"        },
  { key:"pluviometrico", label:"🌧️ Pluviométrico" },
  { key:"email",         label:"📧 E-mail mensal", admin:true },
  { key:"usuarios",      label:"👤 Usuários", admin:true },
];

const campo = {
  width:"100%", background:C.surface2, border:`2px solid ${C.border}`,
  borderRadius:12, padding:"13px 16px", color:C.text, fontSize:15,
  fontFamily:"'Inter',sans-serif", outline:"none", boxSizing:"border-box", transition:"border-color 0.2s",
};

function TelaLogin({ onSuccess }) {
  const [usuario, setUsuario] = useState("");
  const [senha, setSenha]     = useState("");
  const [erro, setErro]       = useState("");
  const [shake, setShake]     = useState(false);
  const [enviando, setEnviando] = useState(false);

  const entrar = async (e) => {
    e.preventDefault();
    if (!usuario || !senha || enviando) return;
    setEnviando(true);
    try {
      onSuccess(await login(usuario.trim().toLowerCase(), senha));
    } catch (err) {
      setErro(err.message || "Usuário ou senha incorretos");
      setShake(true);
      setSenha("");
      setTimeout(() => setShake(false), 500);
    } finally {
      setEnviando(false);
    }
  };

  return (
    <div style={{
      minHeight:"100vh", background:C.bg, display:"flex",
      alignItems:"center", justifyContent:"center",
      fontFamily:"'Inter',sans-serif", padding:16,
    }}>
      <form onSubmit={entrar} style={{
        background:C.surface, border:`1px solid ${C.border}`,
        borderRadius:20, padding:"40px 32px", width:"100%", maxWidth:360,
        textAlign:"center",
        animation: shake ? "shake 0.4s ease" : "none",
      }}>
        <style>{`
          @keyframes shake {
            0%,100%{transform:translateX(0)}
            20%{transform:translateX(-8px)}
            40%{transform:translateX(8px)}
            60%{transform:translateX(-6px)}
            80%{transform:translateX(6px)}
          }
        `}</style>

        <div style={{ fontSize:42, marginBottom:12 }}>🌡</div>
        <h2 style={{ margin:"0 0 4px", color:C.text, fontSize:20, fontWeight:800 }}>
          Diário Climático
        </h2>
        <p style={{ margin:"0 0 24px", color:C.textMuted, fontSize:13 }}>
          Entre com seu usuário e senha
        </p>

        <input
          value={usuario}
          onChange={e => { setUsuario(e.target.value); setErro(""); }}
          autoFocus autoCapitalize="none" autoCorrect="off" autoComplete="username"
          placeholder="Usuário"
          style={{ ...campo, marginBottom:12, borderColor: erro ? "#f87171" : C.border }}
        />
        <input
          type="password"
          value={senha}
          onChange={e => { setSenha(e.target.value); setErro(""); }}
          autoComplete="current-password"
          placeholder="Senha"
          style={{ ...campo, borderColor: erro ? "#f87171" : C.border }}
        />

        {erro && (
          <p style={{ margin:"10px 0 0", color:"#f87171", fontSize:13 }}>
            {erro}
          </p>
        )}

        <button type="submit" style={{
          marginTop:20, width:"100%", background:C.primary, color:"#fff",
          border:"none", borderRadius:12, padding:"14px", fontSize:15,
          fontWeight:700, cursor:"pointer", fontFamily:"'Inter',sans-serif",
          opacity: enviando ? 0.7 : 1,
        }} disabled={enviando}>
          {enviando ? "Entrando..." : "Entrar"}
        </button>
      </form>
    </div>
  );
}

function ModalSenha({ onFechar }) {
  const [atual, setAtual] = useState("");
  const [nova, setNova]   = useState("");
  const [nova2, setNova2] = useState("");
  const [msg, setMsg]     = useState(null);

  const salvar = async () => {
    if (nova !== nova2) return setMsg({ cor:"#f87171", t:"As senhas não conferem." });
    try {
      await alterarMinhaSenha(atual, nova);
      setMsg({ cor:C.green, t:"✓ Senha alterada!" });
      setTimeout(onFechar, 1200);
    } catch (e) { setMsg({ cor:"#f87171", t:e.message }); }
  };

  const inp = { ...campo, fontSize:14, padding:"10px 12px", borderWidth:1, marginBottom:10 };
  return (
    <div style={{ position:"fixed", inset:0, background:"#000a", zIndex:200, display:"flex",
      alignItems:"center", justifyContent:"center", padding:16 }}>
      <div style={{ background:C.surface, border:`1px solid ${C.border}`, borderRadius:16, padding:24,
        width:"100%", maxWidth:340, fontFamily:"'Inter',sans-serif" }}>
        <h3 style={{ color:C.text, margin:"0 0 16px", fontSize:16 }}>🔑 Alterar minha senha</h3>
        <input type="password" placeholder="Senha atual" value={atual} onChange={e=>setAtual(e.target.value)} style={inp} autoFocus autoComplete="current-password"/>
        <input type="password" placeholder="Nova senha (mín. 6)" value={nova} onChange={e=>setNova(e.target.value)} style={inp} autoComplete="new-password"/>
        <input type="password" placeholder="Repita a nova senha" value={nova2} onChange={e=>setNova2(e.target.value)} style={inp} autoComplete="new-password"/>
        {msg && <p style={{ color:msg.cor, fontSize:13, margin:"4px 0 0" }}>{msg.t}</p>}
        <div style={{ display:"flex", gap:10, marginTop:16 }}>
          <button onClick={salvar} style={{ flex:1, background:C.primary, color:"#fff", border:"none", borderRadius:8,
            padding:"11px 0", fontWeight:700, cursor:"pointer", fontFamily:"'Inter',sans-serif" }}>Salvar</button>
          <button onClick={onFechar} style={{ flex:1, background:"transparent", color:C.textSec, border:`1px solid ${C.border}`,
            borderRadius:8, padding:"11px 0", cursor:"pointer", fontFamily:"'Inter',sans-serif" }}>Cancelar</button>
        </div>
      </div>
    </div>
  );
}

export default function App() {
  const [aba, setAba]         = useState("registrar");
  const [usuario, setUsuario] = useState(undefined); // undefined = verificando, null = sem login
  const [trocarSenha, setTrocarSenha] = useState(false);

  useEffect(() => {
    verificarSessao().then(setUsuario).catch(() => setUsuario(null));
    const expirou = () => setUsuario(null);
    window.addEventListener("sessao-expirada", expirou);
    return () => window.removeEventListener("sessao-expirada", expirou);
  }, []);

  const sair = async () => { await logout().catch(() => {}); setUsuario(null); setAba("registrar"); };

  if (usuario === undefined) {
    return <div style={{ minHeight:"100vh", background:C.bg, color:C.textMuted, display:"flex",
      alignItems:"center", justifyContent:"center", fontFamily:"'Inter',sans-serif" }}>Carregando...</div>;
  }

  if (!usuario) {
    return <TelaLogin onSuccess={setUsuario} />;
  }

  const isAdmin = usuario.perfil === "admin";
  const abas = TABS.filter(t => !t.admin || isAdmin);
  const USER = { uid: usuario.id, ...usuario };   // telas antigas usam user.uid

  return (
    <div style={{ minHeight:"100vh", background:C.bg, fontFamily:"'Inter',sans-serif" }}>

      {/* Header */}
      <div style={{ background:C.surface, borderBottom:`1px solid ${C.border}`, position:"sticky", top:0, zIndex:100 }}>
        <div style={{ maxWidth:900, margin:"0 auto", padding:"0 16px" }}>
          <div style={{ padding:"12px 0 0" }}>
            <div style={{ display:"flex", alignItems:"center", gap:8 }}>
              <span style={{ fontSize:22 }}>🌡</span>
              <span style={{ color:C.text, fontWeight:700, fontSize:17 }}>Diário Climático</span>
              <span style={{ marginLeft:"auto", color:C.textSec, fontSize:12, whiteSpace:"nowrap" }}>
                👤 {usuario.nome}{isAdmin && " ⭐"}
              </span>
              <button onClick={()=>setTrocarSenha(true)} title="Alterar minha senha" style={{ background:"transparent",
                border:`1px solid ${C.border}`, color:C.textMuted, borderRadius:8, padding:"4px 10px", fontSize:12,
                cursor:"pointer", fontFamily:"'Inter',sans-serif" }}>🔑</button>
              <button onClick={sair} style={{ background:"transparent", border:`1px solid ${C.border}`,
                color:C.textMuted, borderRadius:8, padding:"4px 12px", fontSize:12, cursor:"pointer",
                fontFamily:"'Inter',sans-serif" }}>Sair</button>
            </div>
          </div>

          {/* Tabs */}
          <div style={{ display:"flex", gap:0, marginTop:8, overflowX:"auto" }}>
            {abas.map(t => (
              <button key={t.key} onClick={()=>setAba(t.key)} style={{
                padding:"10px 18px", border:"none", cursor:"pointer", fontSize:13,
                fontFamily:"'Inter',sans-serif", whiteSpace:"nowrap",
                background: aba===t.key ? C.primary : "transparent",
                color:      aba===t.key ? "#fff"    : C.textMuted,
                borderRadius:"8px 8px 0 0",
                fontWeight: aba===t.key ? 700 : 400,
                transition: "all 0.15s",
              }}>{t.label}</button>
            ))}
          </div>
        </div>
      </div>

      {/* Content */}
      <div style={{ maxWidth:900, margin:"0 auto" }}>
        {aba === "registrar"  && <Registrar  user={USER} />}
        {aba === "historico"  && <Historico  key={Date.now()} user={USER} />}
        {aba === "graficos"   && <Graficos   user={USER} />}
        {aba === "relatorios" && <Relatorios user={USER} />}
        {aba === "mensal"        && <Mensal        user={USER} />}
        {aba === "pluviometrico" && <Pluviometrico user={USER} />}
        {aba === "email"    && isAdmin && <EmailMensal />}
        {aba === "usuarios" && isAdmin && <Usuarios usuarioLogado={usuario} />}
      </div>

      {trocarSenha && <ModalSenha onFechar={()=>setTrocarSenha(false)} />}
    </div>
  );
}
