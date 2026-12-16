import { useEffect, useState } from "react";
import { Save } from "lucide-react";
import { apiClient } from "../../shared/api/apiClient";

type Signature = {
  mode: "default" | "text" | "image";
  name: string;
  role: string;
  company: string;
  phone: string;
  image: string;
};
type Response = { signature: Signature; login_name: string };

export function MailSignature({ code, company, onDirty }: {
  code: string; company: string; onDirty: (value: boolean) => void;
}) {
  const [form, setForm] = useState<Signature>();
  const [login, setLogin] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const url = "/mail-signatures/" + encodeURIComponent(code);

  useEffect(() => {
    let active = true;
    apiClient.get<Response>(url).then(result => {
      if (active) {
        setLogin(result.login_name);
        setForm(result.signature);
      }
    }).catch(() => { if (active) setError("Falha ao carregar a assinatura."); });
    return () => { active = false; };
  }, [url]);

  function update(changes: Partial<Signature>) {
    setForm(current => current && { ...current, ...changes });
    setNotice("");
    setError("");
    onDirty(true);
  }

  function choose(file?: File) {
    if (!file) return;
    if (!["image/png", "image/jpeg"].includes(file.type) || file.size > 1024 * 1024) {
      setError("Selecione um PNG ou JPG de até 1 MB.");
      return;
    }
    setBusy(true);
    const reader = new FileReader();
    reader.onload = () => update({ image: String(reader.result) });
    reader.onerror = () => setError("Falha ao ler a imagem.");
    reader.onloadend = () => setBusy(false);
    reader.readAsDataURL(file);
  }

  async function save() {
    setBusy(true);
    setNotice("");
    setError("");
    try {
      const result = await apiClient.put<Response>(url, form);
      setForm(result.signature);
      onDirty(false);
      setNotice("Assinatura salva para este login e esta empresa.");
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Falha ao salvar a assinatura.");
    } finally { setBusy(false); }
  }

  if (!form) return <p role="status">{error || "Carregando assinatura…"}</p>;
  return <fieldset disabled={busy} style={{ gridColumn: "1 / -1", minWidth: 0, border: "1px solid #738da566", borderRadius: 12, padding: 18 }}>
    <legend>Minha assinatura · {login}</legend>
    <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit,minmax(min(100%,270px),1fr))", gap: 20 }}>
      <div style={{ display: "grid", gap: 12 }}>
        <label>Formato
          <select value={form.mode} onChange={e => {
            const mode = e.target.value as Signature["mode"];
            update({ mode, image: "", name: "", role: "", phone: "", company: mode === "text" ? company : "" });
          }}>
            <option value="default">Nome do login e logo padrão</option>
            <option value="image">Imagem da assinatura pronta</option>
            <option value="text">Dados personalizados e logo</option>
          </select>
        </label>
        {form.mode === "text" && <>
          <label>Nome<input maxLength={120} placeholder={login} value={form.name} onChange={e => update({ name: e.target.value })}/></label>
          <label>Função<input maxLength={120} value={form.role} onChange={e => update({ role: e.target.value })}/></label>
          <label>Empresa<input maxLength={180} value={form.company} onChange={e => update({ company: e.target.value })}/></label>
          <label>Telefone<input type="tel" maxLength={60} value={form.phone} onChange={e => update({ phone: e.target.value })}/></label>
        </>}
        {form.mode !== "default" && <label>{form.mode === "image" ? "Imagem da assinatura" : "Logo da empresa"}
          <input type="file" accept="image/png,image/jpeg" onChange={e => { choose(e.target.files?.[0]); e.target.value = ""; }}/>
          <small>PNG ou JPG de até 1 MB e 2400 × 1600 pixels.</small>
        </label>}
        {form.image && <button type="button" onClick={() => update({ image: "" })}>Remover imagem</button>}
      </div>
      <div>
        <p>Assinatura nos orçamentos e cobranças</p>
        <div style={{ padding: 18, color: "#162636", background: "#fff", borderRadius: 10, lineHeight: 1.5, overflowWrap: "anywhere" }}>
          {form.mode !== "image" && <strong>{form.name.trim() || login}</strong>}
          {form.mode === "text" && <><div>{form.role}</div><div>{form.company}</div><div>{form.phone}</div></>}
          {form.mode === "default" && <div>Logo padrão da empresa</div>}
          {form.mode === "image" && !form.image && <span>Escolha uma imagem para visualizar.</span>}
          {form.image && <img src={form.image} alt="Prévia da assinatura" width={form.mode === "image" ? 420 : 132} style={{ display: "block", maxWidth: "100%", marginTop: 6 }}/>}
        </div>
      </div>
    </div>
    <button type="button" className="com-primary" style={{ marginTop: 16 }} disabled={form.mode === "image" && !form.image} onClick={() => void save()}>
      <Save size={16}/> Salvar minha assinatura
    </button>
    {notice && <p role="status">{notice}</p>}
    {error && <p role="alert">{error}</p>}
  </fieldset>;
}
