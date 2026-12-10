import { useEffect, useState } from "react";
import { RotateCcw, Save } from "lucide-react";
import { apiClient } from "./api/apiClient";
import "./quoteMail.css";

type Profile = {
  use_google: boolean; sender: string; has_password: boolean;
  body_template: string; default_template: string;
  follow_up_template: string; default_follow_up_template: string;
};

type Props = {code: string; onDirty: (dirty: boolean) => void; onSaving: (saving: boolean) => void};

export function IssuerMailEditor({code, onDirty, onSaving}: Props) {
  const endpoint = `/commercial/settings/companies/${encodeURIComponent(code)}/quote-email`;
  const [profile, setProfile] = useState<Profile | null>(null);
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<"body_template" | "follow_up_template">("body_template");

  useEffect(() => {
    let active = true;
    apiClient.get<Profile>(endpoint).then(data => { if (active) setProfile(data); })
      .catch(reason => { if (active) setError(reason instanceof Error ? reason.message : "Falha ao carregar a configuração."); });
    return () => { active = false; };
  }, [endpoint]);

  function update(change: Partial<Profile>) {
    setProfile(current => current && {...current, ...change});
    onDirty(true); setNotice(""); setError("");
  }

  async function save(event: React.FormEvent) {
    event.preventDefault();
    if (!profile || busy) return;
    setBusy(true); onSaving(true); setError(""); setNotice("");
    try {
      const data = await apiClient.put<Profile>(endpoint, {
        use_google: profile.use_google, sender: profile.sender,
        body_template: profile.body_template, follow_up_template: profile.follow_up_template,
        password: profile.use_google && password ? password : null,
      });
      setProfile(data); setPassword(""); onDirty(false); setNotice("Configuração salva para esta empresa.");
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Não foi possível salvar.");
    } finally { setBusy(false); onSaving(false); }
  }

  return <form onSubmit={save} className="com-form com-mail-settings">
    {profile ? <fieldset disabled={busy} className="quote-mail-fields">
      <h3>Conta de envio</h3>
      <label>Serviço de e-mail<select value={profile.use_google ? "google" : "default"}
        onChange={e => update({use_google: e.target.value === "google"})}>
        <option value="default">SMTP padrão da instalação</option>
        <option value="google">Gmail / Google Workspace desta empresa</option>
      </select></label>
      {profile.use_google && <div className="com-form-grid two">
        <label>E-mail remetente<input type="email" required autoComplete="off" value={profile.sender}
          onChange={e => update({sender: e.target.value})}/></label>
        <label>Senha de app do Google<input type="password" autoComplete="new-password" value={password}
          placeholder={profile.has_password ? "Deixe em branco para manter a senha" : "16 caracteres"}
          onChange={e => {setPassword(e.target.value); onDirty(true); setNotice("");}}/></label>
      </div>}
      <h3>Mensagens</h3>
      <div className="com-tabs" role="group" aria-label="Modelo de mensagem">
        {(["body_template", "follow_up_template"] as const).map(key => <button key={key} type="button"
          aria-pressed={message === key} className={message === key ? "active" : ""} onClick={() => setMessage(key)}>
          {key === "body_template" ? "Envio do orçamento" : "Cobrança de retorno"}
        </button>)}
      </div>
      <label>{message === "body_template" ? "Mensagem que acompanha o PDF" : "Mensagem de cobrança após três dias"}
        <textarea rows={11} maxLength={6000} value={profile[message]} onChange={e => update({[message]: e.target.value})}/>
      </label>
      <small>{"{saudacao}"} insere a saudação do horário, {"{orcamento}"} o número da revisão e {"{assinatura}"} o nome de quem envia.</small>
      <div className="quote-mail-actions">
        <button type="button" className="com-btn" onClick={() => update({[message]: message === "body_template"
          ? profile.default_template : profile.default_follow_up_template})}><RotateCcw size={15}/> Restaurar modelo</button>
        <button className="com-btn primary" disabled={!profile.body_template.trim() || !profile.follow_up_template.trim()}>
          <Save size={16}/> {busy ? "Salvando…" : "Salvar configuração"}
        </button>
      </div>
    </fieldset> : !error && <p role="status">Carregando configuração…</p>}
    {error && <p role="alert" className="quote-mail-error">{error}</p>}
    {notice && <p role="status" className="quote-mail-notice">{notice}</p>}
  </form>;
}
