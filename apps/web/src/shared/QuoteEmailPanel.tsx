import { useEffect, useState } from "react";
import { apiClient } from "./api/apiClient";

type Delivery = {
  email: string; status: "accepted" | "refused" | "pending" | "unknown"; time: string; sender: string;
};
type MailPanel = { contacts: {name: string; email: string}[]; history: Delivery[] };
const labels = { accepted: "Enviado", refused: "Falha no envio", pending: "Envio em andamento", unknown: "Sem confirmação do SMTP" };

export function QuoteEmailPanel({ endpoint, onSent }: {endpoint: string; onSent: () => void}) {
  const [panel, setPanel] = useState<MailPanel | null>(null);
  const [selected, setSelected] = useState<string[]>([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [retry, setRetry] = useState(false);
  const [refresh, setRefresh] = useState(0);
  useEffect(() => {
    let active = true;
    setError(""); setSelected([]); setRetry(false); setPanel(null);
    void apiClient.get<MailPanel>(endpoint).then(data => {
      if (active) setPanel(data);
    }).catch(cause => { if (active) setError(cause instanceof Error ? cause.message : "Falha ao consultar contatos."); });
    return () => { active = false; };
  }, [endpoint, refresh]);

  const history = new Map(panel?.history.map(row => [row.email.toLowerCase(), row] as const));
  const uncertain = selected.some(email => history.get(email.toLowerCase())?.status === "unknown");

  async function send() {
    setBusy(true); setError("");
    try {
      const result = await apiClient.post<MailPanel>(endpoint, {recipients: selected, retry_unknown: retry}, {timeoutMs: 120000});
      setPanel(result); setSelected([]); setRetry(false);
      if (result.history.some(row => row.status === "accepted")) onSent();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Não foi possível confirmar o envio. Atualize os destinatários.");
    } finally { setBusy(false); }
  }

  return <section aria-label="Envio do orçamento por e-mail" className="quote-email-panel">
    <h3>Enviar orçamento por e-mail</h3>
    {panel && (panel.contacts.length ? <fieldset disabled={busy}><legend>Selecione os destinatários</legend>
      {panel.contacts.map(contact => {
        const state = history.get(contact.email.toLowerCase())?.status;
        return <label key={contact.email} style={{display:"flex",alignItems:"center",gap:8}}>
          <input type="checkbox" style={{width:"auto"}} disabled={state === "accepted" || state === "pending"}
            checked={selected.includes(contact.email)} onChange={event => setSelected(event.target.checked
              ? [...selected, contact.email] : selected.filter(value => value !== contact.email))} />
          <span>{contact.name} · {contact.email}</span>
        </label>;
      })}
    </fieldset> : <p>Cadastre um e-mail em Clientes → Contatos e atualize os destinatários.</p>)}
    {uncertain && <label><input type="checkbox" checked={retry} onChange={event => setRetry(event.target.checked)} /> Conferi o envio anterior e desejo tentar novamente.</label>}
    {!!panel?.history.length && <ul aria-label="Resultado por endereço" aria-live="polite">{panel.history.map(row =>
      <li key={row.email}>{row.email} · {labels[row.status]} · {row.sender} · {new Date(row.time).toLocaleString("pt-BR")}</li>
    )}</ul>}
    {error && <p role="alert">{error}</p>}
    <button type="button" disabled={busy} onClick={() => setRefresh(value => value + 1)}>Atualizar destinatários</button>
    <button type="button" disabled={busy || !selected.length || (uncertain && !retry)} onClick={() => void send()}>
      {busy ? "Enviando…" : "Enviar PDF por e-mail"}
    </button>
  </section>;
}
