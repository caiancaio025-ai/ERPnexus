import { useEffect, useState } from "react";
import { Camera, ExternalLink, FileText, Image, Trash2, UploadCloud } from "lucide-react";

import { apiClient } from "../../../shared/api/apiClient";
import { CameraCapture } from "./CameraCapture";
import "./equipmentDocuments.css";
import { documentTypes } from "./OrderDocumentList";
import { ScannerCapture } from "./ScannerCapture";

type LaboratoryDocument = {
  id: number;
  work_order_id: number;
  category: string;
  original_name: string;
  mime_type: string;
  size_bytes: number;
  created_at: string;
};

export function EquipmentDocumentsPanel({ workOrderId, fiscal = false }: { workOrderId: number; fiscal?: boolean }) {
  const [documents, setDocuments] = useState<LaboratoryDocument[]>([]);
  const [category, setCategory] = useState("nf_entrada");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [showCamera, setShowCamera] = useState(false);

  async function load() {
    setError("");
    try {
      const rows = await apiClient.get<LaboratoryDocument[]>(`/laboratory/work-orders/${workOrderId}/documents`);
      setDocuments(rows.filter((document) => document.category !== "pintura" && Boolean(documentTypes[document.category]) === fiscal));
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Falha ao carregar fotos e anexos.");
    }
  }

  useEffect(() => { void load(); }, [workOrderId, fiscal]);

  async function upload(files: FileList | File[] | null) {
    if (!files?.length) return;
    setBusy(true); setError("");
    try {
      for (const file of Array.from(files)) {
        const body = new FormData();
        body.append("file", file);
        await apiClient.post(`/laboratory/work-orders/${workOrderId}/documents?category=${fiscal ? category : "entrada"}`, body);
      }
      await load();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Falha ao anexar arquivo.");
    } finally {
      setBusy(false);
    }
  }

  async function remove(documentId: number) {
    if (!window.confirm("Excluir este anexo da O.S.?")) return;
    setBusy(true); setError("");
    try {
      await apiClient.delete(`/laboratory/documents/${documentId}`);
      await load();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Falha ao excluir anexo.");
    } finally {
      setBusy(false);
    }
  }

  const previewUrl = (id: number) => `/api/laboratory/documents/${id}/preview`;

  return <section className={`equipment-documents ${fiscal ? "equipment-documents--fiscal" : ""}`}>
    <header className="equipment-documents__header">
      <div>
        <h3>{fiscal ? <><FileText size={20} /> Documentos da OS</> : <><Image size={20} /> Fotos do equipamento</>}</h3>
        <p>{fiscal ? "Os arquivos também aparecem em Documentos no cadastro do cliente vinculado à OS." : "Fotos e anexos do equipamento."}</p>
      </div>
      <div className="equipment-documents__actions">
        {fiscal && <label>Tipo de documento<select disabled={busy} value={category} onChange={e => setCategory(e.target.value)}>
          {Object.entries(documentTypes).map(([key, name]) => <option key={key} value={key}>{name}</option>)}
        </select></label>}
        <label className={`equipment-documents__upload ${busy ? "disabled" : ""}`}>
          <UploadCloud size={17} />
          <span>{busy ? "Enviando..." : "Adicionar arquivo"}</span>
          <input disabled={busy} type="file" multiple accept="image/jpeg,image/png,image/webp,application/pdf"
            onChange={(event) => { void upload(Array.from(event.target.files ?? [])); event.currentTarget.value = ""; }} />
        </label>
        {fiscal ? <ScannerCapture key={category} disabled={busy} destination="OS" startUrl={`/laboratory/work-orders/${workOrderId}/scans?category=${category}`} onComplete={load} /> : <button type="button" className={`equipment-documents__upload ${busy ? "disabled" : ""}`} disabled={busy} onClick={() => setShowCamera(true)}>
          <Camera size={17} />
          <span>Tirar foto</span>
        </button>}
      </div>
    </header>

    {error && <div className="equipment-documents__error">{error}</div>}
    {!documents.length && <div className="equipment-documents__empty">{fiscal ? "Nenhum documento anexado a esta OS." : "Nenhuma foto ou documento anexado nesta OS."}</div>}

    {showCamera && <CameraCapture title="Foto do equipamento" onClose={() => setShowCamera(false)} onCapture={(file) => {
      setShowCamera(false);
      void upload([file]);
    }} />}

    {!!documents.length && <div className="equipment-documents__grid">
      {documents.map((document) => {
        const isImage = document.mime_type.startsWith("image/");
        return <article className="equipment-document-card" key={document.id}>
          <a className="equipment-document-card__preview" href={previewUrl(document.id)} target="_blank" rel="noreferrer">
            {isImage
              ? <img src={previewUrl(document.id)} alt={document.original_name} loading="lazy" />
              : <div className="equipment-document-card__pdf"><FileText size={38} /><strong>PDF</strong></div>}
          </a>
          <div className="equipment-document-card__meta">
            {fiscal && <small>{documentTypes[document.category]}</small>}
            <strong title={document.original_name}>{document.original_name}</strong>
            <span>{formatBytes(document.size_bytes)} · {new Date(document.created_at).toLocaleString("pt-BR")}</span>
          </div>
          <div className="equipment-document-card__actions">
            <a href={previewUrl(document.id)} target="_blank" rel="noreferrer"><ExternalLink size={15} />Abrir</a>
            <button type="button" disabled={busy} onClick={() => void remove(document.id)}><Trash2 size={15} />Excluir</button>
          </div>
        </article>;
      })}
    </div>}
  </section>;
}

function formatBytes(bytes: number) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}
