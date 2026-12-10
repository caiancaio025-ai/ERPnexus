import { useEffect, useRef, useState } from "react";
import { Mail, RotateCcw, Save, X } from "lucide-react";
import { apiClient } from "./api/apiClient";
import { ActionButton } from "../features/laboratory/components/ActionButton";
import "./quoteMail.css";

type Profile = {use_google: boolean; sender: string; has_password: boolean; body_template: string; default_template: string};

export function IssuerMailEditor({code, name, close}: {code:string; name:string; close:()=>void}) {
  const endpoint = `/laboratory/settings/companies/${encodeURIComponent(code)}/quote-email`;
  const [profile, setProfile] = useState<Profile | null>(null);
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const root = useRef<HTMLElement>(null);
  useEffect(() => {
    let active = true;
    root.current?.scrollIntoView({block:"nearest"});
    void apiClient.get<Profile>(endpoint).then(data => {if (active) setProfile(data);})
      .catch(cause => {if (active) setError(cause instanceof Error ? cause.message : "Falha ao consultar a empresa.");});
    return () => {active = false;};
  }, [endpoint]);
  function update(change: Partial<Profile>) {
    setProfile(current => current && {...current, ...change}); setNotice(""); setError("");
  }
  async function save() {
    if (!profile) return;
    setBusy(true); setError(""); setNotice("");
    try {
      const data = await apiClient.put<Profile>(endpoint, {use_google:profile.use_google, sender:profile.sender,
        body_template:profile.body_template, password:profile.use_google && password ? password : null});
      setProfile(data); setPassword(""); setNotice("Configuração salva para " + name + ".");
    } catch (cause) {setError(cause instanceof Error ? cause.message : "Não foi possível salvar.");}
    finally {setBusy(false);}
  }
  return <section className="quote-mail-card" ref={root}>
    <header className="quote-mail-heading"><Mail size={20}/><div><small>{name}</small><h3>E-mail de orçamento</h3></div>
      <button type="button" className="quote-mail-close" aria-label="Fechar configuração de e-mail" onClick={close}><X size={18}/></button></header>
    {profile && <fieldset disabled={busy} className="quote-mail-fields">
      <label>Conta de envio<select value={profile.use_google ? "google" : "default"} onChange={e => update({use_google:e.target.value==="google"})}>
        <option value="default">SMTP padrão da instalação</option><option value="google">Gmail / Google Workspace desta empresa</option></select></label>
      {profile.use_google && <div className="lab-grid"><label>E-mail remetente<input type="email" autoComplete="off" value={profile.sender} onChange={e => update({sender:e.target.value})}/></label>
        <label>Senha de app do Google<input type="password" autoComplete="new-password" value={password}
          placeholder={profile.has_password ? "Deixe em branco para manter a senha" : "16 caracteres"} onChange={e => {setPassword(e.target.value);setNotice("");}}/></label></div>}
      <label>Texto base<textarea rows={9} maxLength={6000} value={profile.body_template} onChange={e => update({body_template:e.target.value})}/></label>
      <small>Use {"{saudacao}"} para o horário, {"{orcamento}"} para o número da revisão e {"{assinatura}"} para o nome do usuário.</small>
      <div className="quote-mail-actions"><ActionButton type="button" variant="secondary" icon={<RotateCcw size={15}/>} onClick={() => update({body_template:profile.default_template})}>Restaurar texto padrão</ActionButton>
        <ActionButton type="button" loading={busy} disabled={!profile.body_template.trim()} icon={<Save size={16}/>} onClick={() => void save()}>Salvar configuração</ActionButton></div>
    </fieldset>}
    {error && <p role="alert" className="quote-mail-error">{error}</p>}
    {notice && <p role="status" className="quote-mail-notice">{notice}</p>}
  </section>;
}
