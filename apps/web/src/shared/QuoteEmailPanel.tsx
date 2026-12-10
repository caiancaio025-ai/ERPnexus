import { useEffect, useState } from "react";
import { apiClient } from "./api/apiClient";

import { Mail, RefreshCw, Send } from "lucide-react";
import { ActionButton } from "../features/laboratory/components/ActionButton";
import "./quoteMail.css";

type PdfLayout = "artistic" | "simple";
const layoutNames = {artistic: "Artístico", simple: "Simplificado"};
type Delivery = {
  layout?: PdfLayout;
  email: string; status: "accepted" | "refused" | "pending" | "unknown"; time: string; sender: string; notice?: string;
};
type MailPanel = { follow_up_at?: string | null; sender?: string; subject?: string; body?: string; contacts: {name: string; email: string}[]; history: Delivery[] };
const labels = { accepted: "Enviado", refused: "Falha no envio", pending: "Envio em andamento", unknown: "Sem confirmação do SMTP" };

export function QuoteEmailPanel({ endpoint, onSent }: {endpoint: string; onSent: () => void}) {
  const [followUp, setFollowUp] = useState(false);
  return <MailForm key={endpoint + String(followUp)} endpoint={followUp ? endpoint + "?follow_up=true" : endpoint}
    followUp={followUp} changeMode={setFollowUp} onSent={onSent}/>;
}

function MailForm({endpoint, followUp, changeMode, onSent}: {
  endpoint: string; followUp: boolean; changeMode: (value: boolean) => void; onSent: () => void;
}) {
  const [panel, setPanel] = useState<MailPanel | null>(null);
  const chooseLayout = endpoint.startsWith("/laboratory/quotes/");
  const [layout, setLayout] = useState<PdfLayout>("artistic");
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

  const due = panel?.follow_up_at ? Date.parse(panel.follow_up_at) : null;
  const [now, setNow] = useState(Date.now);
  useEffect(() => {
    if (due === null) return;
    const timer = window.setTimeout(() => setNow(Date.now()), Math.max(0, due - Date.now()) + 50);
    return () => window.clearTimeout(timer);
  }, [due]);

  const history = new Map(panel?.history.map(row => [row.email.toLowerCase(), row] as const));
  const uncertain = selected.some(email => history.get(email.toLowerCase())?.status === "unknown");

  async function send() {
    setBusy(true); setError("");
    try {
      const result = await apiClient.post<MailPanel>(endpoint, {recipients: selected, retry_unknown: retry, ...(chooseLayout ? {layout} : {})}, {timeoutMs: 120000});
      setPanel(current => ({...current, ...result})); setSelected([]); setRetry(false);
      const addresses = new Set(selected.map(address => address.toLowerCase()));
      const latest = result.history.filter(row => addresses.has(row.email.toLowerCase()));
      const failed = latest.find(row => row.status !== "accepted");
      if (failed) setError(failed.notice || "Um ou mais destinatários não tiveram o envio confirmado. Confira o resultado abaixo.");
      if (!followUp && latest.some(row => row.status === "accepted")) {
        onSent();
        const updated = await apiClient.get<MailPanel>(endpoint);
        setPanel(updated);
      }
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Não foi possível confirmar o envio. Atualize os destinatários.");
    } finally { setBusy(false); }
  }

  return <section aria-label="Envio do orçamento por e-mail" className="quote-mail-card">
    <header className="quote-mail-heading"><Mail size={20}/><div><small>{panel?.sender || "Envio de orçamento"}</small><h3>{panel?.subject || "Enviar por e-mail"}</h3></div></header>
    {followUp && <ActionButton type="button" variant="secondary" disabled={busy} onClick={() => changeMode(false)}>Voltar ao orçamento</ActionButton>}
    {!followUp && due !== null && (now >= due
      ? <ActionButton type="button" variant="secondary" icon={<Mail size={16}/>} disabled={busy} onClick={() => changeMode(true)}>Cobrar retorno</ActionButton>
      : <small>Acompanhamento disponível em {new Date(due).toLocaleString("pt-BR")}.</small>)}
    {chooseLayout && panel && <label>Formato do PDF em anexo
      <select disabled={busy} value={layout} onChange={event => setLayout(event.target.value === "simple" ? "simple" : "artistic")}>
        <option value="artistic">Artístico</option><option value="simple">Simplificado (estilo DANFE)</option>
      </select>
    </label>}
    {panel?.body && <details className="quote-mail-preview" open={followUp || undefined}><summary>Conferir mensagem e assinatura</summary><p>{panel.body}</p><small>Anexo: {chooseLayout ? `PDF ${layoutNames[layout].toLowerCase()} da revisão emitida` : "PDF da revisão emitida"}</small></details>}
    {panel && (panel.contacts.length ? <fieldset disabled={busy} className="quote-mail-recipients"><legend>Selecione os destinatários</legend>
      {panel.contacts.map(contact => {
        const state = history.get(contact.email.toLowerCase())?.status;
        return <label key={contact.email} className="quote-mail-contact">
          <input type="checkbox" style={{width:"auto"}} disabled={state === "accepted" || state === "pending"}
            checked={selected.includes(contact.email)} onChange={event => setSelected(event.target.checked
              ? [...selected, contact.email] : selected.filter(value => value !== contact.email))} />
          <span><strong>{contact.name}</strong><small>{contact.email}</small></span>
        </label>;
      })}
    </fieldset> : <p>{followUp ? "Nenhum contato com envio confirmado há três dias." : "Cadastre um e-mail em Clientes → Contatos e atualize os destinatários."}</p>)}
    {uncertain && <label><input type="checkbox" checked={retry} onChange={event => setRetry(event.target.checked)} /> Conferi o envio anterior e desejo tentar novamente.</label>}
    {!!panel?.history.length && <ul aria-label="Resultado por endereço" aria-live="polite">{panel.history.map(row =>
      <li key={row.email}>{row.email} · {labels[row.status]}{row.layout ? " · PDF " + layoutNames[row.layout].toLowerCase() : ""}{row.notice ? " · " + row.notice : ""} · {row.sender} · {new Date(row.time).toLocaleString("pt-BR")}</li>
    )}</ul>}
    {error && <p role="alert" className="quote-mail-error">{error}</p>}
    <div className="quote-mail-actions">
      <ActionButton type="button" variant="secondary" icon={<RefreshCw size={15}/>} disabled={busy} onClick={() => setRefresh(value => value + 1)}>Atualizar contatos</ActionButton>
      <ActionButton type="button" loading={busy} icon={<Send size={16}/>} disabled={!selected.length || (uncertain && !retry)} onClick={() => void send()}>{followUp ? "Enviar cobrança de retorno" : "Enviar orçamento"}</ActionButton>
    </div>
  </section>;
}
