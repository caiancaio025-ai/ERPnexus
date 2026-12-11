import { useEffect, useState } from "react";
import { apiClient } from "../../../shared/api/apiClient";

export const documentTypes: Record<string, string> = { nf_entrada: "NF de entrada", nf_saida: "NF de saída", nfse: "NFS-e", canhoto: "Canhoto assinado" };
type Row = { id: number; name: string; category: string; number: string };

export function CustomerOrderDocuments({ customer }: { customer: number }) {
  const [page, setPage] = useState(1);
  const [data, setData] = useState<{items: Row[]; more: boolean} | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    let active = true;
    setData(null); setError("");
    apiClient.get<{items: Row[]; more: boolean}>(`/customers/${customer}/order-documents?page=${page}`)
      .then(result => { if (active) setData(result); })
      .catch(e => { if (active) setError(e.message); });
    return () => { active = false; };
  }, [customer, page]);
  return <section><h3>Documentos das ordens de serviço</h3>
    {error && <p role="alert">{error}</p>}
    {!error && !data && <p>Carregando documentos…</p>}
    {data && !data.items.length && <p>Nenhum documento de OS nesta página.</p>}
    {data && <ul>{data.items.map(row => <li key={row.id}><a target="_blank" rel="noreferrer" href={`/api/customers/${customer}/order-documents/${row.id}`}>OS {row.number} · {documentTypes[row.category]} · {row.name}</a></li>)}</ul>}
    {(page > 1 || data?.more) && <div><button type="button" disabled={page === 1} onClick={() => setPage(page - 1)}>Anterior</button> Página {page} <button type="button" disabled={!data?.more} onClick={() => setPage(page + 1)}>Próxima</button></div>}
  </section>;
}
