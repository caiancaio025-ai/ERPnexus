import { useEffect, useRef, useState } from "react";

type ScanDirectory = { name: string; getFileHandle(name: string): Promise<{getFile(): Promise<File>}> };
type Picker = (options: {id: string; startIn: string}) => Promise<ScanDirectory>;
let scanDirectory: ScanDirectory | undefined;

async function readFile(dir: ScanDirectory, name: string) {
  try { return await (await dir.getFileHandle(name)).getFile(); }
  catch (e) { if (e instanceof DOMException && e.name === "NotFoundError") return null; throw e; }
}

export function ScannerCapture({ onScan, disabled }: { onScan: (file: File) => Promise<void>; disabled: boolean }) {
  const [message, setMessage] = useState("");
  const [scanning, setScanning] = useState(false);
  const session = useRef(0);
  useEffect(() => () => { session.current++; }, []);
  async function capture() {
    const run = ++session.current;
    setMessage(""); setScanning(true);
    try {
      const browser = window as Window & {showDirectoryPicker?: Picker};
      if (!browser.showDirectoryPicker) throw new Error("Abra o ERP no Chrome ou Edge usando HTTPS ou localhost, ou use Adicionar arquivo.");
      if (!scanDirectory) {
        const dir = await browser.showDirectoryPicker({id: "erp-scanner", startIn: "pictures"});
        if (dir.name !== "ERPnexus-Scanner") throw new Error("Selecione a pasta Imagens → ERPnexus-Scanner criada pelo instalador.");
        scanDirectory = dir;
        if (session.current === run) setMessage("Pasta vinculada. Clique em Digitalizar na impressora para iniciar.");
        return;
      }
      if (session.current !== run) return;
      const id = crypto.randomUUID();
      window.location.href = `erpnexus-scan://capture/${id}`;
      setMessage("Autorize a abertura do scanner e digitalize uma página.");
      const end = Date.now() + 180000;
      while (Date.now() < end && session.current === run) {
        const file = await readFile(scanDirectory, id + ".jpg");
        if (session.current !== run) return;
        if (file) {
          await onScan(new File([file], "Digitalização-" + id + ".jpg", {type: "image/jpeg"}));
          if (session.current === run) setMessage("");
          return;
        }
        if (await readFile(scanDirectory, id + ".error")) throw new Error("Digitalização cancelada ou recusada pelo scanner.");
        await new Promise(resolve => setTimeout(resolve, 800));
      }
      if (session.current === run) throw new Error("Tempo esgotado. Confira a instalação do scanner ou anexe a imagem salva na pasta.");
    } catch (e) {
      if (e instanceof DOMException && e.name === "NotAllowedError") scanDirectory = undefined;
      if (session.current === run) setMessage(e instanceof Error ? e.message : "Falha ao digitalizar.");
    } finally { if (session.current === run) setScanning(false); }
  }
  return <div><button type="button" disabled={disabled || scanning} onClick={() => void capture()}>Digitalizar na impressora</button>
    {scanning && <button type="button" onClick={() => { session.current++; setScanning(false); setMessage("Captura interrompida."); }}>Cancelar captura</button>}
    <small>Na primeira vez, execute INSTALAR_SCANNER.bat no computador da impressora e selecione a pasta Imagens → ERPnexus-Scanner.</small>
    {message && <p role="status">{message}</p>}
  </div>;
}
