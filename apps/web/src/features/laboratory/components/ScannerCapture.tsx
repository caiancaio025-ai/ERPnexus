import { useEffect, useRef, useState } from "react";
import { ScanLine, Download } from "lucide-react";
import "./scannerCapture.css";
import { apiClient } from "../../../shared/api/apiClient";

function workstationSite() {
  const { origin, protocol, hostname, port } = window.location;
  if (origin === "https://erp.universoeletronica.com") return "prod";
  if (protocol === "http:" && (hostname === "127.0.0.1" || hostname === "localhost"))
    return `${hostname === "localhost" ? "localhost" : "local"}-${port || "80"}`;
  throw new Error("Abra o ERP pelo domínio da empresa ou pelo endereço do instalador local.");
}

export function ScannerCapture({ startUrl, fields, destination, disabled, onComplete }: {
  startUrl: string; fields?: Record<string, string>; destination: "OS" | "cliente";
  disabled?: boolean; onComplete: () => Promise<void>;
}) {
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [launch, setLaunch] = useState("");
  const job = useRef("");
  const active = useRef(true);
  useEffect(() => {
    active.current = true;
    return () => {
      active.current = false;
      if (job.current) void apiClient.delete(`/laboratory/scans/${job.current}`).catch(() => {});
    };
  }, []);
  async function capture() {
    setBusy(true); setMessage(""); setLaunch("");
    try {
      const site = workstationSite();
      const result = await apiClient.post<{id: string; token: string}>(startUrl, fields);
      const statusUrl = `/laboratory/scans/${result.id}`;
      if (!active.current) { await apiClient.delete(statusUrl); return; }
      job.current = result.id;
      const uri = `erpnexus-scan://direct/${site}/${result.id}/${result.token}`;
      setLaunch(uri);
      setMessage("Selecione a impressora no Windows para digitalizar.");
      window.location.assign(uri);
      while (active.current && job.current === result.id) {
        await new Promise(resolve => setTimeout(resolve, 1500));
        if (!active.current || job.current !== result.id) return;
        const { state } = await apiClient.get<{state: string}>(statusUrl);
        if (!active.current || job.current !== result.id) return;
        if (state === "pending") continue;
        if (state === "complete") { await onComplete(); setMessage(`Digitalização anexada ${destination === "OS" ? "à OS" : "ao cliente"}.`); }
        else setMessage("Digitalização encerrada. Inicie outra captura para tentar novamente.");
        break;
      }
    } catch (e) {
      if (active.current) setMessage(e instanceof Error ? e.message : "Falha na digitalização.");
    } finally {
      job.current = "";
      if (active.current) { setLaunch(""); setBusy(false); }
    }
  }
  async function cancel() {
    if (!job.current) return;
    try {
      const result = await apiClient.delete<{state: string}>(`/laboratory/scans/${job.current}`);
      if (result.state === "complete") { await onComplete(); setMessage("Documento anexado."); }
      else setMessage("Captura cancelada.");
      job.current = "";
    } catch (e) { setMessage(e instanceof Error ? e.message : "Falha ao cancelar."); }
  }
  return <div className="erp-scan">
    <button type="button" className="erp-scan__trigger" disabled={disabled || busy} onClick={() => void capture()}>
      <ScanLine size={18} aria-hidden="true" />{busy ? "Digitalização em andamento…" : "Digitalizar na impressora"}
    </button>
    {launch && <div className="erp-scan__links"><a href={launch}>Abrir scanner do Windows</a><button type="button" onClick={() => void cancel()}>Cancelar</button></div>}
    {message && <p role="status">{message}</p>}
    <details><summary>Configurar scanner</summary>
      <p>Extraia o ZIP e execute <strong>INSTALAR_SCANNER.bat</strong> neste computador.</p>
      <a download href="/ERPnexus-Scanner-Windows.zip"><Download size={14} /> Baixar conector Windows</a>
    </details>
  </div>;
}
