import { useEffect, useState } from "react";
import { apiClient } from "../../shared/api/apiClient";

type Config = {routes: Record<string,string>; bot_ready: boolean; pending: number; last_sent: string|null; last_error: string|null};
type Sector = {value: string; label: string};
const endpoint = "/notifications/telegram";

export function TelegramSettings({sectors}: {sectors: Sector[]}) {
  const [config, setConfig] = useState<Config|null>(null);
  const [routes, setRoutes] = useState<Record<string,string>>({});
  const [token, setToken] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    let active = true;
    apiClient.get<Config>(endpoint).then(value => {
      if (active) {setConfig(value); setRoutes(value.routes);}
    }).catch(e => {if (active) setError(e.message);});
    return () => {active = false;};
  }, []);
  async function submit(module?: string) {
    setBusy(true); setError(""); setNotice("");
    try {
      const entries = Object.entries(routes).map(([key, value]) => [key, value.trim()]).filter(([,link]) => link);
      const result = module ? await apiClient.post<Config>(endpoint + "/test/" + module, {})
        : await apiClient.put<Config>(endpoint, {routes:Object.fromEntries(entries), ...(token.trim() ? {token:token.trim()} : {})});
      setConfig(result);
      if (!module) {setRoutes(result.routes); setToken("");}
      setNotice(module ? "Teste colocado na fila. Confira o tópico no Telegram." : "Configuração salva.");
    } catch(e) {setError(e instanceof Error ? e.message : "Falha ao configurar o Telegram.");}
    finally {setBusy(false);}
  }
  async function refresh() {
    setBusy(true); setError("");
    try {setConfig(await apiClient.get<Config>(endpoint));}
    catch(e) {setError(e instanceof Error ? e.message : "Falha ao consultar a fila.");}
    finally {setBusy(false);}
  }
  return <section className="sentico-notifications__filters">
    <h2>Notificações no Telegram</h2>
    <p>Cole o link de cada tópico do grupo privado. Deixe em branco os setores que deseja desativar.</p>
    {config && <>
      <label>Token do bot<input type="password" autoComplete="new-password" spellCheck={false} disabled={busy}
        value={token} placeholder={config.bot_ready ? "Bot configurado. Preencha para trocar o token." : "Cole o token do BotFather"}
        onChange={e => {setToken(e.target.value); setNotice("");}}/></label>
      <fieldset disabled={busy} className="telegram-routes">{sectors.map(s => <div key={s.value}>
        <label>{s.label}<input type="url" placeholder="https://t.me/c/…" value={routes[s.value] || ""}
          onChange={e => {setRoutes({...routes,[s.value]:e.target.value});setNotice("");}}/></label>
        <button type="button" disabled={!!token.trim() || !config.bot_ready || !config.routes[s.value] || routes[s.value] !== config.routes[s.value]}
          onClick={() => void submit(s.value)}>Testar tópico</button>
      </div>)}</fieldset>
      <div className="sentico-notifications__filter-actions">
        <button type="button" disabled={busy} onClick={() => void submit()}>Salvar configuração</button>
        <button type="button" disabled={busy} onClick={() => void refresh()}>Consultar fila</button>
      </div>
      <p>Pendentes: {config.pending} · Último envio: {config.last_sent ? new Date(config.last_sent).toLocaleString("pt-BR") : "nenhum"}</p>
      {config.last_error && <p role="status">{config.last_error}</p>}
    </>}
    {error && <p role="alert" className="sentico-notifications__error">{error}</p>}
    {notice && <p role="status">{notice}</p>}
  </section>;
}
