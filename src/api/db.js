// Cliente da API Flask (substitui src/firebase/db.js).
// As assinaturas foram mantidas (o parâmetro uid é ignorado) para não mudar as telas.

async function api(metodo, url, corpo) {
  const res = await fetch(url, {
    method: metodo,
    credentials: "same-origin",
    headers: corpo ? { "Content-Type": "application/json" } : undefined,
    body: corpo ? JSON.stringify(corpo) : undefined,
  });
  if (res.status === 401 && !url.endsWith("/login")) {
    window.dispatchEvent(new Event("sessao-expirada"));
  }
  const dados = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(dados.erro || `Erro ${res.status}`);
  return dados;
}

// ── Sessão ───────────────────────────────────────────────────────
export const login           = async (usuario, senha) => (await api("POST", "/api/login", { usuario, senha })).usuario;
export const logout          = ()    => api("POST", "/api/logout");
export const verificarSessao = async () => (await api("GET", "/api/sessao")).usuario || null;
export const alterarMinhaSenha = (atual, nova) => api("PUT", "/api/minha-senha", { atual, nova });

// ── Usuários (somente admin) ─────────────────────────────────────
export const listarUsuarios  = ()          => api("GET", "/api/usuarios");
export const criarUsuario    = (dados)     => api("POST", "/api/usuarios", dados);
export const editarUsuario   = (id, dados) => api("PUT", `/api/usuarios/${id}`, dados);
export const excluirUsuario  = (id)        => api("DELETE", `/api/usuarios/${id}`);

// ── E-mail mensal (somente admin) ────────────────────────────────
export const buscarConfigEmail = ()                       => api("GET", "/api/relatorio-email");
export const salvarConfigEmail = (dados)                   => api("PUT", "/api/relatorio-email", dados);
export const testarWhatsapp     = ()                        => api("POST", "/api/relatorio-email/whatsapp-teste");
export const buscarGruposWhatsapp = ()                      => api("GET", "/api/relatorio-email/whatsapp-grupos");
export const enviarRelatorioAgora = (mes)                 => api("POST", "/api/relatorio-email/enviar", { mes });

// ── Temperatura / Umidade ────────────────────────────────────────
export const salvarLeitura = (_uid, data, turno, temp, tempUmida, umidade, tempMax = null, tempMin = null, obs = "") =>
  api("PUT", `/api/leituras/${data}/${turno}`, {
    temp, temp_umida: tempUmida, umidade, temp_max: tempMax, temp_min: tempMin, observacao: obs,
  });

export const buscarLeiturasDia   = (_uid, data) => api("GET", `/api/leituras?data=${data}`);
export const buscarTodasLeituras = ()           => api("GET", "/api/leituras");
export const deletarLeitura      = (data, turno) => api("DELETE", `/api/leituras/${data}/${turno}`);

// ── Chuva ────────────────────────────────────────────────────────
export const salvarChuva       = (_uid, data, hora, mm, obs) => api("POST", "/api/chuvas", { data, hora, mm, obs });
export const buscarTodasChuvas = ()                         => api("GET", "/api/chuvas");
export const buscarChuvasDia   = (_uid, data)               => api("GET", `/api/chuvas?data=${data}`);
export const deletarChuva      = (id)                       => api("DELETE", `/api/chuvas/${id}`);
export const atualizarChuva    = (id, hora, mm, obs)        => api("PUT", `/api/chuvas/${id}`, { hora, mm, obs });
