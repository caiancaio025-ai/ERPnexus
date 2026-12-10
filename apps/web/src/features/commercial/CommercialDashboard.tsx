import { useEffect, useMemo, useRef, useState } from "react";
import { ArrowLeft, Building2, FilePlus2, FileText, LogOut, Mail, MapPinned, PackagePlus, Pencil, Plus, Printer, Search, ShoppingBag, Trash2, Wrench } from "lucide-react";
import { useNavigate } from "react-router-dom";

import { apiClient } from "../../shared/api/apiClient";
import { SenticoSidebar } from "../../shared/ui/SenticoSidebar";
import { SenticoHeaderActions } from "../../shared/ui/SenticoHeaderActions";
import type { AuthUser } from "../auth/AuthCard";
import { CommercialQuoteEditor } from "./CommercialQuoteEditor";
import type { CommercialAssetLocationConfig, CommercialAssetMap, CommercialCompany, CommercialEquipment, CommercialPurpose, CommercialQuote, CompanyCode, CustomerLite, PreventiveOrder, QuoteType } from "./types";
import { CommercialMailSettings } from "./CommercialMailSettings";
import "./commercial.css";

type Props = { user: AuthUser; onLogout: () => void };
type Tab = "cadastros" | "ativos" | "mapa" | "orcamento" | "preventiva" | "relatorios" | "emails";

const tabLabels: Array<[Tab,string]> = [["cadastros","Cadastros"],["ativos","Patrimônio"],["mapa","Mapa Patrimonial"],["orcamento","Orçamento Aluguel/Venda"],["preventiva","Orçamento Preventiva"],["relatorios","Relatórios e O.S."],["emails","E-mails"]];
const canSeeMoney = (role:string) => ["gestao","super_admin"].includes(role);
const statusLabels: Record<string,string> = {
  draft:"Rascunho", issued:"Orçamento feito", approved:"Aprovado", rejected:"Reprovado", cancelled:"Cancelado",
  scheduled:"Programada", in_progress:"Em execução", completed:"Concluída", delivered:"Entregue",
  available:"Disponível", reserved:"Reservado", rented:"Locado", sold:"Vendido", maintenance:"Manutenção",
};
const statusLabel = (value:string) => statusLabels[value] ?? value;


function money(value:number|null|undefined){ return value == null ? "—" : value.toLocaleString("pt-BR",{style:"currency",currency:"BRL"}); }
function formatDate(value:string|null|undefined){ if(!value) return "—"; return new Intl.DateTimeFormat("pt-BR").format(new Date(`${value}T12:00:00`)); }

const blankEquipment = () => ({ company_code:"universo_eletronica" as CompanyCode, purpose:"rental_sale" as CommercialPurpose, equipment_type:"", manufacturer:"", model:"", power:"", voltage:"", manufacturer_serial:"", quantity:1, unit_cost:"", sale_price:"", rental_daily_price:"", rental_monthly_price:"", condition:"Bom", stock_status:"available", rental_customer_id:null as number|null, location:"", asset_location_id:null as number|null, acquisition_date:"", notes:"" });
const blankCustomer = () => ({ company_code:"universo_eletronica" as CompanyCode, legal_name:"", trade_name:"", document:"", phone:"", email:"", city:"", state:"" });
const blankCompany = () => ({ company_code:"universo_eletronica" as CompanyCode, legal_name:"", trade_name:"", document:"", state_registration:"", email:"", phone:"", address:"", city:"", state:"" });
const companyToForm = (company: CommercialCompany) => ({
  company_code: company.company_code,
  legal_name: company.legal_name,
  trade_name: company.trade_name ?? "",
  document: company.document ?? "",
  state_registration: company.state_registration ?? "",
  email: company.email ?? "",
  phone: company.phone ?? "",
  address: company.address ?? "",
  city: company.city ?? "",
  state: company.state ?? "",
});
const companyLocation = (company: CommercialCompany) => {
  const cityState = [company.city, company.state].filter(Boolean).join("/");
  return [company.address, cityState].filter(Boolean).join(" · ") || "Endereço não cadastrado";
};

export function CommercialDashboard({ user, onLogout }: Props) {
  const canManageMail = ["admin", "gestao", "super_admin"].includes(user.role);
  const visibleTabs = tabLabels.filter(([id]) => id !== "emails" || canManageMail);
  const navigate=useNavigate(); const [tab,setTab]=useState<Tab>("cadastros");
  const [equipment,setEquipment]=useState<CommercialEquipment[]>([]); const [customers,setCustomers]=useState<CustomerLite[]>([]); const [companies,setCompanies]=useState<CommercialCompany[]>([]); const [quotes,setQuotes]=useState<CommercialQuote[]>([]); const [preventiveOrders,setPreventiveOrders]=useState<PreventiveOrder[]>([]);
  const [assetLocations,setAssetLocations]=useState<CommercialAssetLocationConfig|null>(null); const [assetMap,setAssetMap]=useState<CommercialAssetMap|null>(null);
  const [search,setSearch]=useState(""); const [message,setMessage]=useState(""); const [error,setError]=useState(""); const [busy,setBusy]=useState(false);
  const [equipmentModal,setEquipmentModal]=useState(false); const [equipmentForm,setEquipmentForm]=useState(blankEquipment); const [editingEquipment,setEditingEquipment]=useState<number|null>(null);
  const [customerForm,setCustomerForm]=useState(blankCustomer); const [companyForm,setCompanyForm]=useState(blankCompany);
  const [quoteEditor,setQuoteEditor]=useState<{type:QuoteType;quote:CommercialQuote|null}|null>(null);
  const deepLinkHandled=useRef(false);
  const issuerFormInitialized=useRef(false);
  function selectIssuer(companyCode: CompanyCode) {
    const company = companies.find((candidate) => candidate.company_code === companyCode);
    if (company) setCompanyForm(companyToForm(company));
  }

  async function loadAll(){ setError(""); try { const [eq,cu,co,qu,po,locations,map]=await Promise.all([
    apiClient.get<CommercialEquipment[]>(`/commercial/equipment${search.trim()?`?search=${encodeURIComponent(search.trim())}`:""}`),
    apiClient.get<CustomerLite[]>("/customers"), apiClient.get<CommercialCompany[]>("/commercial/companies"), apiClient.get<CommercialQuote[]>("/commercial/quotes"), apiClient.get<PreventiveOrder[]>("/commercial/preventive-orders"),
    apiClient.get<CommercialAssetLocationConfig>("/commercial/asset-locations"), apiClient.get<CommercialAssetMap>("/commercial/asset-map")
  ]); setEquipment(eq); setCustomers(cu); setCompanies(co); setQuotes(qu); setPreventiveOrders(po); setAssetLocations(locations); setAssetMap(map);
    // Carregar os dados atuais da emitente apenas na primeira consulta. Repetir
    // essa inicialização em buscas/atualizações apagaria campos ainda em edição.
    if (!issuerFormInitialized.current && co.length > 0) {
      const first = co.find((company) => company.company_code === "universo_eletronica") ?? co[0];
      setCompanyForm(companyToForm(first));
      issuerFormInitialized.current = true;
    }
  } catch(reason){ setError(reason instanceof Error?reason.message:"Falha ao carregar o Comercial."); } }
  useEffect(()=>{ void loadAll(); },[search]);

  useEffect(()=>{
    if(deepLinkHandled.current) return;
    const params=new URLSearchParams(window.location.search);
    const requestedTab=params.get("tab") as Tab|null;
    const quoteId=Number(params.get("quote"));
    const hasQuoteId=Number.isInteger(quoteId)&&quoteId>0;

    if(hasQuoteId&&quotes.length===0) return;

    if(requestedTab&&visibleTabs.some(([value])=>value===requestedTab)){
      setTab(requestedTab);
    }

    if(hasQuoteId){
      const quote=quotes.find((item)=>item.id===quoteId);
      if(quote){
        setTab(quote.quote_type==="preventive"?"preventiva":"orcamento");
        setQuoteEditor({type:quote.quote_type,quote});
      }else{
        setError(`Orçamento #${quoteId} não encontrado.`);
      }
    }

    deepLinkHandled.current=true;
  },[quotes]);

  async function saveCustomer(event:React.FormEvent){ event.preventDefault(); setBusy(true); setError(""); try { await apiClient.post("/customers",{...customerForm, trade_name:customerForm.trade_name||null,document:customerForm.document||null,phone:customerForm.phone||null,email:customerForm.email||null,city:customerForm.city||null,state:customerForm.state||null,state_registration:null,municipal_registration:null,whatsapp:null,website:null,postal_code:null,address:null,address_number:null,complement:null,district:null,notes:null}); setCustomerForm(blankCustomer()); setMessage("Cliente cadastrado e disponível para os orçamentos."); await loadAll(); } catch(r){setError(r instanceof Error?r.message:"Falha ao cadastrar cliente.");} finally{setBusy(false);} }
  async function saveCompany(event:React.FormEvent){
    event.preventDefault();
    const company = companies.find((item) => item.company_code === companyForm.company_code);
    if (!company) { setError("Selecione uma empresa emitente cadastrada antes de salvar."); return; }
    setBusy(true); setError(""); setMessage("");
    try {
      const savedCompany = await apiClient.post<CommercialCompany>("/commercial/companies", {
        ...companyForm,
        legal_name: companyForm.legal_name.trim(),
        trade_name: companyForm.trade_name.trim() || null,
        document: companyForm.document.trim() || null,
        state_registration: companyForm.state_registration.trim() || null,
        email: companyForm.email.trim() || null,
        phone: companyForm.phone.trim() || null,
        address: companyForm.address.trim() || null,
        city: companyForm.city.trim() || null,
        state: companyForm.state.trim().toUpperCase() || null,
      });
      setCompanyForm(companyToForm(savedCompany));
      setMessage("Dados da emitente atualizados. O endereço aparecerá em novas emissões de orçamentos desta empresa.");
      await loadAll();
    } catch(r){setError(r instanceof Error?r.message:"Falha ao salvar empresa.");}
    finally{setBusy(false);}
  }

  function editEquipment(item:CommercialEquipment){ setEditingEquipment(item.id); setEquipmentForm({ company_code:item.company_code,purpose:item.purpose,equipment_type:item.equipment_type,manufacturer:item.manufacturer??"",model:item.model??"",power:item.power??"",voltage:item.voltage??"",manufacturer_serial:item.manufacturer_serial??"",quantity:1,unit_cost:item.unit_cost==null?"":String(item.unit_cost),sale_price:item.sale_price==null?"":String(item.sale_price),rental_daily_price:item.rental_daily_price==null?"":String(item.rental_daily_price),rental_monthly_price:item.rental_monthly_price==null?"":String(item.rental_monthly_price),condition:item.condition??"",stock_status:item.stock_status,rental_customer_id:item.rental_customer_id??null,location:item.location??"",asset_location_id:item.asset_location_id,acquisition_date:item.acquisition_date??"",notes:item.notes??"" }); setEquipmentModal(true); }
  async function saveEquipment(event:React.FormEvent){ event.preventDefault(); setBusy(true); setError(""); const payload={...equipmentForm,unit_cost:equipmentForm.unit_cost===""?null:Number(equipmentForm.unit_cost),sale_price:equipmentForm.sale_price===""?null:Number(equipmentForm.sale_price),rental_daily_price:equipmentForm.rental_daily_price===""?null:Number(equipmentForm.rental_daily_price),rental_monthly_price:equipmentForm.rental_monthly_price===""?null:Number(equipmentForm.rental_monthly_price),acquisition_date:equipmentForm.acquisition_date||null,manufacturer:equipmentForm.manufacturer||null,model:equipmentForm.model||null,power:equipmentForm.power||null,voltage:equipmentForm.voltage||null,condition:equipmentForm.condition||null,manufacturer_serial:equipmentForm.manufacturer_serial||null,location:equipmentForm.location||null,asset_location_id:equipmentForm.asset_location_id,rental_customer_id:equipmentForm.stock_status==="rented"?equipmentForm.rental_customer_id:null,notes:equipmentForm.notes||null}; try { if(editingEquipment) await apiClient.put(`/commercial/equipment/${editingEquipment}`,payload); else await apiClient.post("/commercial/equipment",payload); setMessage(editingEquipment?"Patrimônio atualizado.":"Patrimônio criado com etiqueta individual."); setEquipmentModal(false); setEditingEquipment(null); setEquipmentForm(blankEquipment()); await loadAll(); } catch(r){setError(r instanceof Error?r.message:"Falha ao salvar equipamento.");} finally{setBusy(false);} }
  async function deactivate(id:number){ if(!confirm("Inativar este equipamento do estoque comercial?")) return; await apiClient.delete(`/commercial/equipment/${id}`); await loadAll(); }

  const saleRentalQuotes=useMemo(()=>quotes.filter(q=>q.quote_type!=="preventive"),[quotes]); const preventiveQuotes=useMemo(()=>quotes.filter(q=>q.quote_type==="preventive"),[quotes]);
  async function createPreventiveOS(quote:CommercialQuote){ const date=prompt("Data programada (AAAA-MM-DD), ou deixe em branco:",""); if(date===null) return; try { await apiClient.post("/commercial/preventive-orders",{quote_id:quote.id,scheduled_date:date||null,technical_notes:null}); setMessage("O.S. preventiva gerada com sucesso."); await loadAll(); } catch(r){setError(r instanceof Error?r.message:"Falha ao gerar O.S. preventiva.");} }

  return <div className="com-layout sentico-shell">
    <SenticoSidebar
      user={user}
      onLogout={onLogout}
      sectionLabel="Comercial"
      sectionItems={visibleTabs.map(([id, label], index) => ({
        id, label,
        icon: [Building2, PackagePlus, MapPinned, ShoppingBag, Wrench, FileText, Mail][index],
        active: tab === id,
        onClick: () => setTab(id),
      }))}
    />
    <main className="com-main sentico-content"><header className="com-header sentico-page-header"><div className="sentico-page-heading"><p>SÊNTICO ERP</p><h1>Operação comercial</h1><span>Clientes, patrimônio, venda, locação e preventiva em um fluxo separado do Laboratório.</span></div><SenticoHeaderActions user={user} onLogout={onLogout} /></header>
      <div className="com-tabs">{visibleTabs.map(([value,label])=><button key={value} className={tab===value?"active":""} onClick={()=>setTab(value)}>{label}</button>)}</div>{message&&<div className="com-notice">{message}</div>}{error&&<div className="com-notice danger">{error}</div>}

      {tab==="emails" && canManageMail && <CommercialMailSettings/>}
      {tab==="cadastros"&&<div className="com-register-grid">
        <section className="com-card"><div className="com-section-title"><div><h2><Building2 size={19}/> Empresas emitentes</h2><p>Endereço, dados fiscais e contato usados no cabeçalho dos orçamentos.</p></div></div><div className="com-company-list">{companies.map(c=><article key={c.id}><strong>{c.trade_name||c.legal_name}</strong><span>{c.document||"Documento não informado"}</span><small>{c.email||"—"} · {c.phone||"—"}</small><small className="com-issuer-address">{companyLocation(c)}</small></article>)}</div><form className="com-form" onSubmit={saveCompany}><label>Empresa emitente<select value={companyForm.company_code} onChange={e=>selectIssuer(e.target.value)}>{companies.map((item)=><option key={item.id} value={item.company_code}>{item.trade_name||item.legal_name}</option>)}</select></label><p className="com-issuer-hint">Selecione a emitente para carregar seus dados antes de editar. Cada empresa terá seu próprio endereço no PDF.</p><label>Razão social<input required value={companyForm.legal_name} onChange={e=>setCompanyForm({...companyForm,legal_name:e.target.value})}/></label><div className="com-form-row"><label>Nome fantasia<input value={companyForm.trade_name} onChange={e=>setCompanyForm({...companyForm,trade_name:e.target.value})}/></label><label>CNPJ/CPF<input value={companyForm.document} onChange={e=>setCompanyForm({...companyForm,document:e.target.value})}/></label></div><div className="com-form-row"><label>E-mail<input type="email" value={companyForm.email} onChange={e=>setCompanyForm({...companyForm,email:e.target.value})}/></label><label>Telefone<input value={companyForm.phone} onChange={e=>setCompanyForm({...companyForm,phone:e.target.value})}/></label></div><div className="com-issuer-location"><strong>Endereço da emitente</strong><label>Endereço completo (rua, número, bairro e complemento)<input maxLength={240} placeholder="Ex.: Rua Industrial, 150, Galpão B, Bairro Centro" value={companyForm.address} onChange={e=>setCompanyForm({...companyForm,address:e.target.value})}/></label><div className="com-form-row"><label>Cidade<input maxLength={120} placeholder="Ex.: Recife" value={companyForm.city} onChange={e=>setCompanyForm({...companyForm,city:e.target.value})}/></label><label>UF<input maxLength={2} placeholder="PE" value={companyForm.state} onChange={e=>setCompanyForm({...companyForm,state:e.target.value.toUpperCase()})}/></label></div><small>Estes dados serão exibidos nos novos orçamentos vinculados à empresa selecionada.</small></div><button disabled={busy || companies.length === 0} className="com-btn primary">Salvar dados da emitente</button></form></section>
        <section className="com-card"><h2>Clientes comerciais</h2><p className="com-muted">O cliente fica no cadastro central do SÊNTICO e pode ser usado no Comercial sem duplicar dados.</p><div className="com-customer-scroll">{customers.slice(0,8).map(c=><article key={c.id}><strong>{c.trade_name||c.legal_name}</strong><span>{c.document||"Sem documento"}</span></article>)}</div><form className="com-form" onSubmit={saveCustomer}><label>Empresa vinculada<select value={customerForm.company_code} onChange={e=>setCustomerForm({...customerForm,company_code:e.target.value as CompanyCode})}>{companies.map((item)=><option key={item.id} value={item.company_code}>{item.trade_name||item.legal_name}</option>)}</select></label><label>Razão social / Nome<input required value={customerForm.legal_name} onChange={e=>setCustomerForm({...customerForm,legal_name:e.target.value})}/></label><div className="com-form-row"><label>Fantasia<input value={customerForm.trade_name} onChange={e=>setCustomerForm({...customerForm,trade_name:e.target.value})}/></label><label>CNPJ/CPF<input value={customerForm.document} onChange={e=>setCustomerForm({...customerForm,document:e.target.value})}/></label></div><div className="com-form-row"><label>E-mail<input value={customerForm.email} onChange={e=>setCustomerForm({...customerForm,email:e.target.value})}/></label><label>Telefone<input value={customerForm.phone} onChange={e=>setCustomerForm({...customerForm,phone:e.target.value})}/></label></div><button disabled={busy} className="com-btn primary">Cadastrar cliente</button></form></section>
      </div>}

      {tab==="ativos"&&<section className="com-card"><div className="com-section-title"><div><h2>Patrimônio individual</h2><p>Cada registro representa exatamente uma unidade física, com número patrimonial, etiqueta e localização própria.</p></div><button className="com-btn primary" onClick={()=>{setEditingEquipment(null);setEquipmentForm(blankEquipment());setEquipmentModal(true)}}><PackagePlus size={16}/> Novo patrimônio</button></div><div className="com-search-row"><Search size={17}/><input className="com-search" placeholder="Buscar patrimônio, serial, equipamento, fabricante ou modelo" value={search} onChange={e=>setSearch(e.target.value)}/></div><div className="com-table-wrap"><table className="com-table"><thead><tr><th>Patrimônio</th><th>Equipamento</th><th>S/N fabricante</th><th>Status</th><th>Local</th>{canSeeMoney(user.role)&&<><th>Venda</th><th>Locação/mês</th></>}<th>Ações</th></tr></thead><tbody>{equipment.map(item=><tr key={item.id}><td className="com-serial">{item.patrimony_code}</td><td><strong>{item.equipment_type}</strong><br/><small>{[item.manufacturer,item.model,item.power,item.voltage].filter(Boolean).join(" · ")||"—"}</small></td><td>{item.manufacturer_serial||"—"}</td><td><span className={`com-tag ${item.stock_status}`}>{statusLabel(item.stock_status)}</span></td><td>{item.location||"Sem localização"}</td>{canSeeMoney(user.role)&&<><td>{money(item.sale_price)}</td><td>{money(item.rental_monthly_price)}</td></>}<td><div className="com-row-actions"><button className="com-btn" onClick={()=>editEquipment(item)}><Pencil size={15}/></button><button className="com-btn" title="Imprimir etiqueta patrimonial" onClick={()=>window.open(`/api/commercial/equipment/${item.id}/label.pdf`,"_blank","noopener,noreferrer")}><Printer size={15}/></button><button className="com-btn danger" onClick={()=>void deactivate(item.id)}><Trash2 size={15}/></button></div></td></tr>)}</tbody></table></div></section>}

      {tab==="mapa"&&<section className="com-card com-asset-map"><div className="com-section-title"><div><h2><MapPinned size={19}/> Mapa patrimonial</h2><p>Visualização física dos patrimônios nas estantes. Cada patrimônio continua sendo uma unidade individual.</p></div></div><div className="com-asset-map-kpis"><article><span>Posições</span><strong>{assetMap?.total_positions??0}</strong></article><article><span>Ocupadas</span><strong>{assetMap?.occupied_positions??0}</strong></article><article><span>Livres</span><strong>{assetMap?.free_positions??0}</strong></article><article><span>Sem localização</span><strong>{assetMap?.assets_without_location??0}</strong></article></div><div className="com-rack-grid">{assetMap?.slots.reduce<Record<string,typeof assetMap.slots>>((acc,slot)=>{ const key=slot.rack_code||slot.area_code; (acc[key]??=[]).push(slot); return acc; },{}) && Object.entries(assetMap.slots.reduce<Record<string,typeof assetMap.slots>>((acc,slot)=>{ const key=slot.rack_code||slot.area_code; (acc[key]??=[]).push(slot); return acc; },{})).map(([key,slots])=><section className="com-rack" key={key}><header><strong>{slots[0]?.rack_name||slots[0]?.area_name}</strong><small>{key}</small></header><div className="com-rack-slots">{slots.map(slot=><article key={slot.location_id} className={slot.occupancy_count?"occupied":"free"}><span>{slot.location}</span><strong>{slot.occupancy_count}</strong>{slot.occupants.map(asset=><button key={asset.equipment_id} type="button" onClick={()=>{const found=equipment.find(item=>item.id===asset.equipment_id);if(found)editEquipment(found)}}><b>{asset.patrimony_code}</b><small>{asset.equipment_type}</small></button>)}</article>)}</div></section>)}</div></section>}

      {tab==="orcamento"&&<><section className="com-summary-grid"><article><ShoppingBag size={20}/><span>Venda / locação</span><strong>{saleRentalQuotes.length}</strong></article><article><FileText size={20}/><span>Emitidos</span><strong>{saleRentalQuotes.filter(q=>q.status==="issued").length}</strong></article><article><FilePlus2 size={20}/><span>Em rascunho</span><strong>{saleRentalQuotes.filter(q=>q.status==="draft").length}</strong></article></section><section className="com-card"><div className="com-section-title"><div><h2>Orçamentos de venda e locação</h2><p>Itens, quantidades, condições e PDF comercial.</p></div><div className="com-actions"><button className="com-btn primary" onClick={()=>setQuoteEditor({type:"sale",quote:null})}><Plus size={16}/> Venda</button><button className="com-btn primary" onClick={()=>setQuoteEditor({type:"rental",quote:null})}><Plus size={16}/> Locação</button></div></div><QuoteTable quotes={saleRentalQuotes} onOpen={q=>setQuoteEditor({type:q.quote_type,quote:q})}/></section></>}

      {tab==="preventiva"&&<><section className="com-card"><div className="com-section-title"><div><h2><Wrench size={19}/> Orçamento preventiva</h2><p>Fluxo próprio do Comercial, sem vínculo com O.S. do Laboratório.</p></div><button className="com-btn primary" onClick={()=>setQuoteEditor({type:"preventive",quote:null})}><Plus size={16}/> Nova preventiva</button></div><QuoteTable quotes={preventiveQuotes} onOpen={q=>setQuoteEditor({type:"preventive",quote:q})} preventive onCreateOS={q=>void createPreventiveOS(q)}/></section><section className="com-card"><h2>O.S. de preventiva</h2><div className="com-table-wrap"><table className="com-table"><thead><tr><th>O.S.</th><th>Cliente</th><th>Status</th><th>Programada</th><th>Atualização</th></tr></thead><tbody>{preventiveOrders.map(o=><tr key={o.id}><td className="com-serial">{o.order_number}</td><td>{o.customer_name}</td><td><span className="com-tag">{statusLabel(o.status)}</span></td><td>{formatDate(o.scheduled_date)}</td><td>{new Date(o.updated_at).toLocaleString("pt-BR")}</td></tr>)}</tbody></table></div></section></>}

      {tab==="relatorios"&&<section className="com-card"><div className="com-section-title"><div><h2>Relatórios e O.S.</h2><p>Histórico consolidado de venda, locação e preventiva.</p></div></div><div className="com-table-wrap"><table className="com-table"><thead><tr><th>Número</th><th>Tipo</th><th>Cliente</th><th>Status</th><th>Emissão</th>{canSeeMoney(user.role)&&<th>Total</th>}<th>PDF</th></tr></thead><tbody>{quotes.map(q=><tr key={q.id}><td className="com-serial">{q.quote_number}</td><td>{q.quote_type==="sale"?"Venda":q.quote_type==="rental"?"Locação":"Preventiva"}</td><td>{q.customer_name}</td><td><span className="com-tag">{q.emailed_at && q.status === "issued" ? "Orçamento enviado" : statusLabel(q.status)}</span></td><td>{formatDate(q.issue_date)}</td>{canSeeMoney(user.role)&&<td>{money(q.total)}</td>}<td><button className="com-btn" onClick={()=>window.open(`/api/commercial/quotes/${q.id}/pdf`,"_blank","noopener,noreferrer")}><Printer size={15}/></button></td></tr>)}</tbody></table></div></section>}
    </main>
    {equipmentModal&&<div className="com-modal"><form className="com-equipment-modal" onSubmit={saveEquipment}><header><div><span>PATRIMÔNIO</span><h2>{editingEquipment?"Editar patrimônio":"Novo patrimônio"}</h2></div><button type="button" className="com-icon-btn" onClick={()=>setEquipmentModal(false)}>×</button></header><div className="com-form-grid three"><label>Empresa<select value={equipmentForm.company_code} onChange={e=>setEquipmentForm({...equipmentForm,company_code:e.target.value as CompanyCode})}>{companies.map((item)=><option key={item.id} value={item.company_code}>{item.trade_name||item.legal_name}</option>)}</select></label><label>Finalidade<select value={equipmentForm.purpose} onChange={e=>setEquipmentForm({...equipmentForm,purpose:e.target.value as CommercialPurpose})}><option value="rental_sale">Venda / Locação</option><option value="preventive">Preventiva</option></select></label><label>Unidade<input value="1 unidade por patrimônio" disabled/></label></div><label>Equipamento<input required value={equipmentForm.equipment_type} onChange={e=>setEquipmentForm({...equipmentForm,equipment_type:e.target.value})}/></label><div className="com-form-grid two"><label>Fabricante<input value={equipmentForm.manufacturer} onChange={e=>setEquipmentForm({...equipmentForm,manufacturer:e.target.value})}/></label><label>Modelo<input value={equipmentForm.model} onChange={e=>setEquipmentForm({...equipmentForm,model:e.target.value})}/></label><label>Potência / Corrente<input value={equipmentForm.power} onChange={e=>setEquipmentForm({...equipmentForm,power:e.target.value})}/></label><label>Tensão<input value={equipmentForm.voltage} onChange={e=>setEquipmentForm({...equipmentForm,voltage:e.target.value})}/></label><label>Nº de série fabricante<input value={equipmentForm.manufacturer_serial} onChange={e=>setEquipmentForm({...equipmentForm,manufacturer_serial:e.target.value})} placeholder="Opcional"/></label><label>Condição<input value={equipmentForm.condition} onChange={e=>setEquipmentForm({...equipmentForm,condition:e.target.value})}/></label><label>Status<select value={equipmentForm.stock_status} onChange={e=>setEquipmentForm({...equipmentForm,stock_status:e.target.value,rental_customer_id:e.target.value==="rented"?equipmentForm.rental_customer_id:null})}><option value="available">Disponível</option><option value="reserved">Reservado</option><option value="rented">Locado</option><option value="sold">Vendido</option><option value="maintenance">Manutenção</option></select></label>{equipmentForm.stock_status==="rented"&&<label>Cliente da locação *<select required value={equipmentForm.rental_customer_id??""} onChange={e=>setEquipmentForm({...equipmentForm,rental_customer_id:e.target.value?Number(e.target.value):null})}><option value="">Selecione o cliente que está com o patrimônio</option>{customers.filter(c=>c.is_active&&c.company_code===equipmentForm.company_code).map(c=><option key={c.id} value={c.id}>{c.trade_name||c.legal_name}</option>)}</select><small>O nome será impresso na etiqueta patrimonial enquanto o status for Locado.</small></label>}<label>Localização<select value={equipmentForm.asset_location_id??""} onChange={e=>setEquipmentForm({...equipmentForm,asset_location_id:e.target.value?Number(e.target.value):null})}><option value="">Sem localização</option>{assetLocations?.locations.filter(item=>item.is_active).map(item=><option key={item.id} value={item.id}>{item.code} · {item.rack_name||item.area_name}</option>)}</select></label><label>Aquisição<input type="date" value={equipmentForm.acquisition_date} onChange={e=>setEquipmentForm({...equipmentForm,acquisition_date:e.target.value})}/></label></div>{canSeeMoney(user.role)&&<div className="com-form-grid four com-money-block"><label>Custo<input type="number" step="0.01" min="0" value={equipmentForm.unit_cost} onChange={e=>setEquipmentForm({...equipmentForm,unit_cost:e.target.value})}/></label><label>Venda<input type="number" step="0.01" min="0" value={equipmentForm.sale_price} onChange={e=>setEquipmentForm({...equipmentForm,sale_price:e.target.value})}/></label><label>Locação/dia<input type="number" step="0.01" min="0" value={equipmentForm.rental_daily_price} onChange={e=>setEquipmentForm({...equipmentForm,rental_daily_price:e.target.value})}/></label><label>Locação/mês<input type="number" step="0.01" min="0" value={equipmentForm.rental_monthly_price} onChange={e=>setEquipmentForm({...equipmentForm,rental_monthly_price:e.target.value})}/></label></div>}<label>Observações<textarea rows={4} value={equipmentForm.notes} onChange={e=>setEquipmentForm({...equipmentForm,notes:e.target.value})}/></label><footer><button type="button" className="com-btn" onClick={()=>setEquipmentModal(false)}>Cancelar</button><button disabled={busy} className="com-btn primary">Salvar patrimônio</button></footer></form></div>}
    {quoteEditor&&<CommercialQuoteEditor quoteType={quoteEditor.type} companies={companies} customers={customers} equipment={equipment} selected={quoteEditor.quote} canApprove={canSeeMoney(user.role)} onClose={()=>setQuoteEditor(null)} onEmailSent={quote => { setQuoteEditor({type:quote.quote_type,quote}); void loadAll(); }} onSaved={async(quote)=>{setQuoteEditor(null);setMessage(quote.status==="approved"?"Orçamento aprovado. Compras foi notificado.":"Orçamento atualizado.");await loadAll();}}/>}
  </div>;
}

function QuoteTable({quotes,onOpen,preventive=false,onCreateOS}:{quotes:CommercialQuote[];onOpen:(q:CommercialQuote)=>void;preventive?:boolean;onCreateOS?:(q:CommercialQuote)=>void}){
 return <div className="com-table-wrap"><table className="com-table"><thead><tr><th>Número</th><th>Cliente</th><th>Status</th><th>Validade</th><th>Total</th><th>Ações</th></tr></thead><tbody>{quotes.map(q=><tr key={q.id}><td className="com-serial">{q.quote_number}</td><td>{q.customer_name}</td><td><span className={`com-tag ${q.status}`}>{q.emailed_at && q.status === "issued" ? "Orçamento enviado" : statusLabel(q.status)}</span></td><td>{formatDate(q.valid_until)}</td><td>{money(q.total)}</td><td><div className="com-row-actions"><button className="com-btn" onClick={()=>onOpen(q)}><Pencil size={15}/> Abrir</button><button className="com-btn" onClick={()=>window.open(`/api/commercial/quotes/${q.id}/pdf`,"_blank","noopener,noreferrer")}><Printer size={15}/></button>{preventive&&q.status!=="draft"&&onCreateOS&&<button className="com-btn success" onClick={()=>onCreateOS(q)}><Wrench size={15}/> Gerar O.S.</button>}</div></td></tr>)}</tbody></table></div>;
}
