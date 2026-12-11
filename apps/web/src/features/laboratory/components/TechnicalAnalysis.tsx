import { useEffect, useState } from "react";
import { apiClient } from "../../../shared/api/apiClient";

type Analysis = { can_complete: boolean; description: string | null; suggested_part_value: string | number | null; confirmed_at: string | null; confirmed_by: string | null };

export function TechnicalAnalysis({ order, onComplete }: { order: number; onComplete: () => Promise<void> }) {
  const [saved, setSaved] = useState<Analysis | null>(null);
  const [description, setDescription] = useState("");
  const [price, setPrice] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const url = `/laboratory/work-orders/${order}/analysis`;
  useEffect(() => {
    let active = true;
    apiClient.get<Analysis>(url).then(result => {
      if (active) {
        setSaved(result);
        setDescription(result.description ?? "");
        setPrice(String(result.suggested_part_value ?? "").replace(".", ","));
      }
    }).catch(e => { if (active) setError(e.message); });
    return () => { active = false; };
  }, [url]);
  const validPrice = /^\d{1,12}([,.]\d{1,2})?$/.test(price);
  const changed = saved && (description.trim() !== saved.description || Number(price.replace(",", ".")) !== Number(saved.suggested_part_value));
  async function confirm() {
    if (!saved) return;
    setBusy(true); setError("");
    try {
      setSaved(await apiClient.put<Analysis>(url, { description, suggested_part_value: price.replace(",", "."), previous_confirmation: saved.confirmed_at, complete: saved.can_complete }));
      if (saved.can_complete) await onComplete();
    } catch (e) { setError(e instanceof Error ? e.message : "Falha ao confirmar análise."); }
    finally { setBusy(false); }
  }
  return <section><h3>Análise técnica</h3>
    <label>Descrição da análise<textarea rows={4} maxLength={10000} disabled={!saved || busy} value={description} onChange={e => setDescription(e.target.value)} /></label>
    <label>Valor da peça sugerida (R$)<input inputMode="decimal" placeholder="0,00" disabled={!saved || busy} value={price} onChange={e => setPrice(e.target.value)} /></label>
    <button className="lab-analysis-submit" type="button" disabled={!saved || (!changed && !saved.can_complete) || !description.trim() || !validPrice || busy} onClick={() => void confirm()}>{busy ? "Salvando…" : saved?.can_complete === false ? "Salvar alterações da análise" : "Concluir análise"}</button>
    {saved?.can_complete && <small>Ao concluir, a OS segue para orçamento.</small>}
    {saved?.confirmed_at && <p role="status">Última confirmação por {saved.confirmed_by} em {new Date(saved.confirmed_at).toLocaleString("pt-BR")}.</p>}
    {changed && <small>Alterações aguardando confirmação.</small>}
    {error && <p role="alert">{error}</p>}
  </section>;
}
