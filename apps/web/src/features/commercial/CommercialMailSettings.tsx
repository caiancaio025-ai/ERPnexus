import { useEffect, useState } from "react";
import { MailSignature } from "./MailSignature";
import { Mail } from "lucide-react";
import { apiClient } from "../../shared/api/apiClient";
import { IssuerMailEditor } from "../../shared/IssuerMailEditor";
import type { CommercialCompany } from "./types";

export function CommercialMailSettings({ canManage }: { canManage: boolean }) {
  const [companies, setCompanies] = useState<CommercialCompany[]>([]);
  const [code, setCode] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [signatureDirty, setSignatureDirty] = useState(false);
  const [dirty, setDirty] = useState(false);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    let active = true;
    apiClient.get<CommercialCompany[]>("/commercial/companies").then(rows => {
      if (active) {
        setCompanies(rows);
        setCode(rows[0]?.company_code ?? "");
      }
    }).catch(reason => {
      if (active) setError(reason instanceof Error ? reason.message : "Falha ao carregar empresas.");
    }).finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, []);

  return <section className="com-card">
    <div className="com-section-title"><div><h2><Mail size={19}/> E-mails</h2>
      <p>Selecione a empresa para personalizar sua assinatura.</p></div></div>
    {error && <p role="alert" className="com-notice danger">{error}</p>}
    {loading ? <p role="status">Carregando empresas…</p> : companies.length > 0 ?
      <div className="com-form">
        <label>Empresa emissora<select value={code} disabled={saving} onChange={event => {
          if ((dirty || signatureDirty) && !window.confirm("Descartar as alterações desta empresa?")) return;
          setDirty(false);
          setSignatureDirty(false);
          setCode(event.target.value);
        }}>{companies.map(company => <option key={company.company_code} value={company.company_code}>
          {company.trade_name || company.legal_name}
        </option>)}</select></label>
        <MailSignature onDirty={setSignatureDirty} key={code} code={code} company={companies.find(item => item.company_code === code)?.legal_name ?? ""} />
        {canManage && <IssuerMailEditor key={code + "-smtp"} code={code} onDirty={setDirty} onSaving={setSaving}/>}
      </div> : !error && <p>Nenhuma empresa ativa cadastrada.</p>}
  </section>;
}
