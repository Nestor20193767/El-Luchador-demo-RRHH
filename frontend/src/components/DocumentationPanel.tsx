import { useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import { AlertTriangle, CarFront, FileCheck2, FilePlus2, Paperclip, ShieldCheck } from 'lucide-react';
import { api } from '../lib/api';
import { formatDateAR } from '../lib/utils';
import type { GlobalFilters } from '../types/rrhh';
import type { DocumentControl, DocumentationResponse, DocumentStatus } from '../types/documentation';
import { Badge, Button, Card, Drawer, Input, Select, Skeleton } from './ui/primitives';

type Tab = 'all' | 'sanitaria' | 'conducir' | 'habilitacion';
type Form = { employee: string; kind: Exclude<Tab, 'all'>; title: string; required: boolean; issued: string; expiry: string; classes: string };
const tabs: {id: Tab; label: string}[] = [
  {id:'all',label:'Todos'}, {id:'sanitaria',label:'Libretas sanitarias'},
  {id:'conducir',label:'Licencias de conducir'}, {id:'habilitacion',label:'Habilitaciones'},
];
const normalized = (s: string) => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().trim().replace(/\s+/g,' ');
const formKey = (f: Form) => f.kind === 'habilitacion' && f.title.trim() ? 'habilitacion:' + normalized(f.title) : f.kind;
const displayCategory = (f: Form) => f.kind === 'sanitaria' ? 'Libreta Sanitaria' : f.kind === 'conducir' ? 'Licencia de conducir' : f.title.trim() ? 'Habilitación: ' + f.title.trim() : 'Habilitación';
const fromRow = (r: DocumentControl): Form => ({
  employee:r.employee_id,kind:r.categoria_key.startsWith('habilitacion')?'habilitacion':r.categoria_key==='sanitaria'?'sanitaria':'conducir',
  title:r.categoria.startsWith('Habilitación:')?r.categoria.slice('Habilitación:'.length).trim():'',
  required:r.requerida,issued:r.fecha_emision||'',expiry:r.fecha_vencimiento||'',classes:r.clases||'',
});
const blank = (kind: Form['kind']='conducir', employee=''): Form => ({employee,kind,title:'',required:true,issued:'',expiry:'',classes:''});
const variant = (s:DocumentStatus) => s==='Vencida'?'danger':s==='Vigente'?'success':s==='No requerido'?'outline':'warning';
const pending = (r:DocumentControl) => r.estado==='Sin registrar'||r.estado==='Sin vencimiento informado';
const fmt = (value:string|null) => value ? formatDateAR(value) : '—';

export function DocumentationPanel({filters, anonymize, onDataChanged}: {filters:GlobalFilters;anonymize:boolean;onDataChanged?:()=>void}) {
  const [data,setData]=useState<DocumentationResponse|null>(null);
  const [loading,setLoading]=useState(true);
  const [error,setError]=useState('');
  const [notice,setNotice]=useState('');
  const [reload,setReload]=useState(0);
  const [tab,setTab]=useState<Tab>('all');
  const [query,setQuery]=useState('');
  const [stateFilter,setStateFilter]=useState('all');
  const [form,setForm]=useState<Form|null>(null);
  const [locked,setLocked]=useState(false);
  const [files,setFiles]=useState<File[]>([]);
  const [busy,setBusy]=useState(false);
  const [formError,setFormError]=useState('');
  useEffect(()=>{
    let live=true;
    setLoading(true);setError('');setForm(null);setFiles([]);
    api.getDocumentation(filters,anonymize).then(r=>{if(live)setData(r)}).catch(e=>{if(live)setError(e.message)})
      .finally(()=>{if(live)setLoading(false)});
    return()=>{live=false};
  },[filters.local,filters.razon_social,filters.unidad,anonymize,reload]);

  function open(r?:DocumentControl){
    const initial=blank(tab==='all'?'conducir':tab, data?.empleados.length===1?data.empleados[0].id:'');
    if(r)setForm(fromRow(r));else selectForm(initial);
    setLocked(!!r);setFiles([]);setFormError('');setNotice('');
  }
  function selectForm(next: Form) {
    const existing=data?.items.find(r=>r.employee_id===next.employee&&r.categoria_key===formKey(next));
    setForm(existing?fromRow(existing):next);
  }
  async function save(e:FormEvent){
    e.preventDefault();
    if(!form||!form.employee||anonymize||busy)return;
    const f=form;
    if(f.kind==='habilitacion'&&!f.title.trim()&&!locked){setFormError('Escribe el nombre de la habilitación.');return;}
    if(f.issued&&f.expiry&&f.issued>f.expiry){setFormError('El vencimiento no puede ser anterior a la emisión.');return;}
    setBusy(true);setFormError('');setNotice('');
    const cat=displayCategory(f);
    let saved=false;
    let uploaded=0;
    try{
      await api.saveDocumentControl(f.employee,{categoria:cat,requerida:f.required,fecha_emision:f.issued||null,fecha_vencimiento:f.expiry||null,clases:f.kind==='conducir'?f.classes:'',rol:filters.role});
      saved=true;
      for(const file of files){
        const fd=new FormData();
        fd.append('file',file);fd.append('categoria',cat);fd.append('solo_local','true');fd.append('rol',filters.role);
        // Metadata remains authoritative; attachments can include front/back of the same credential.
        await api.uploadEmployeeDocument(f.employee,fd);
        uploaded++;
      }
      setNotice('Control guardado'+(uploaded?` · ${uploaded} archivo(s) adjuntado(s).`:'.'));
    }catch(err){
      const message=err instanceof Error?err.message:'No se pudo guardar.';
      if(!saved){setFormError(message);return;}
      setNotice(`Control guardado. Se adjuntaron ${uploaded} de ${files.length} archivos. Revisa el legajo y vuelve a adjuntar solo los faltantes. Error: ${message}`);
    }finally{
      setBusy(false);
      if(saved){setForm(null);setFiles([]);setReload(n=>n+1);onDataChanged?.();}
    }
  }

  if(loading)return <Skeleton className="h-80 w-full"/>;
  if(error||!data)return <Card className="p-4"><p role="alert" className="text-sm text-rose-500">{error||'No se pudieron cargar los controles.'}</p><Button className="mt-3" variant="outline" onClick={()=>setReload(n=>n+1)}>Reintentar</Button></Card>;
  const tabItems=data.items.filter(r=>tab==='all'||(tab==='habilitacion'?r.categoria_key.startsWith('habilitacion'):r.categoria_key===tab));
  const visible=tabItems.filter(r=>(stateFilter==='all'||(stateFilter==='pending'?pending(r):r.estado===stateFilter))&&normalized([r.nombre,r.employee_id,r.local,r.categoria,r.rol].join(' ')).includes(normalized(query)));
  const branches=Array.from(new Set(data.empleados.map(e=>e.local))).sort();
  const stats=[
    {label:'Vencidas',count:tabItems.filter(r=>r.estado==='Vencida').length,style:'text-rose-500',filter:'Vencida'},
    {label:`Por vencer ≤${data.alerta_dias} días`,count:tabItems.filter(r=>r.estado==='Próxima').length,style:'text-amber-500',filter:'Próxima'},
    {label:'Pendientes de datos',count:tabItems.filter(pending).length,style:'text-amber-500',filter:'pending'},
    {label:'Vigentes',count:tabItems.filter(r=>r.estado==='Vigente').length,style:'text-emerald-500',filter:'Vigente'},
  ];
  const current=form?data.items.find(r=>r.employee_id===form.employee&&r.categoria_key===formKey(form)):undefined;
  const duplicate=!!current&&!locked;
  return <div className="space-y-5">
    <div className="flex flex-wrap gap-2 items-center justify-between">
      <div className="flex flex-wrap gap-1.5" role="group" aria-label="Tipo de documentación">
        {tabs.map(t=><Button key={t.id} size="sm" variant={tab===t.id?'primary':'outline'} onClick={()=>{setTab(t.id);setStateFilter('all')}}>
          {t.id==='sanitaria'&&<ShieldCheck size={14}/>}
          {t.id==='conducir'&&<CarFront size={14}/>}
          {t.id==='habilitacion'&&<FileCheck2 size={14}/>}
          {t.label}
        </Button>)}
      </div>
      {!anonymize&&<Button onClick={()=>open()} disabled={!data.empleados.length}><FilePlus2 size={16}/> Registrar requisito</Button>}
    </div>
    {notice&&<Card className="p-3 text-sm" role="status">{notice}</Card>}
    <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
      {stats.map(s=><button key={s.filter} type="button" onClick={()=>setStateFilter(stateFilter===s.filter?'all':s.filter)} className="text-left">
        <Card className={`p-4 h-full ${stateFilter===s.filter?'ring-2 ring-blue-500':''}`}>
          <p className="text-xs font-medium text-slate-500">{s.label}</p>
          <p className={`font-mono text-2xl font-bold mt-1 ${s.style}`}>{s.count}</p>
        </Card>
      </button>)}
    </div>
    <Card className="p-4 space-y-3">
      <h3 className="text-sm font-bold">Control por sucursal</h3>
      <div className="grid sm:grid-cols-2 xl:grid-cols-4 gap-3">
        {branches.map(b=>{
          const rows=tabItems.filter(r=>r.local===b&&r.requerida);
          return <div key={b} className="rounded-xl border border-slate-200 dark:border-slate-800 p-3 space-y-2">
            <div className="flex justify-between gap-2 text-xs"><b>{b}</b><span className="text-slate-500">{rows.length} controles</span></div>
            {rows.length?<div className="flex flex-wrap gap-1"><Badge variant="danger">{rows.filter(r=>r.estado==='Vencida').length} venc.</Badge><Badge variant="warning">{rows.filter(r=>r.estado==='Próxima'||pending(r)).length} revisar</Badge><Badge variant="success">{rows.filter(r=>r.estado==='Vigente').length} vig.</Badge></div>:<p className="text-xs text-slate-500">Sin requisitos registrados</p>}
          </div>
        })}
      </div>
      <p className="text-xs text-slate-500">Solo controles registrados o identificados por el puesto de chofer/conductor. La falta de datos no acredita habilitación.</p>
    </Card>
    <Card className="overflow-hidden">
      <div className="flex flex-wrap gap-2 items-center justify-between px-4 py-3 border-b border-slate-200 dark:border-slate-800">
        <h3 className="text-sm font-bold">Registro documental <span className="ml-1 font-normal text-slate-500">({visible.length})</span></h3>
        <div className="flex flex-wrap gap-2"><Input className="w-56" aria-label="Buscar trabajador" placeholder="Buscar trabajador o documento" value={query} onChange={e=>setQuery(e.target.value)}/>
          <Select aria-label="Estado" value={stateFilter} onChange={e=>setStateFilter(e.target.value)}>
            <option value="all">Todos los estados</option><option value="Vencida">Vencidas</option><option value="Próxima">Próximas</option><option value="pending">Pendientes de datos</option><option value="Vigente">Vigentes</option><option value="No requerido">No requerido</option>
          </Select>
        </div>
      </div>
      {!visible.length?<p className="p-8 text-center text-sm text-slate-500">No hay controles para estos filtros. {anonymize?'':'Usa Registrar requisito para agregar uno a un trabajador.'}</p>:
        <div className="overflow-x-auto"><table className="w-full text-left text-xs">
          <thead className="bg-slate-50 dark:bg-slate-900/60 uppercase text-slate-500"><tr>{['Trabajador','Sucursal','Documento','Emisión','Vencimiento','Estado','Adjuntos',''].map((v,i)=><th key={i} className="px-3 py-3">{v}</th>)}</tr></thead>
          <tbody className="divide-y divide-slate-200 dark:divide-slate-800">{visible.map(r=><tr key={r.employee_id+'|'+r.categoria_key}>
            <td className="px-3 py-3"><b>{r.nombre}</b><div className="text-[11px] text-slate-500">{r.employee_id} · {r.rol}</div></td>
            <td className="px-3 py-3">{r.local}<div className="text-[11px] text-slate-500">{r.razon_social}</div></td>
            <td className="px-3 py-3">{r.categoria}{r.clases&&<div className="text-[11px] text-slate-500">Clases: {r.clases}</div>}</td>
            <td className="px-3 py-3 whitespace-nowrap font-mono">{fmt(r.fecha_emision)}</td>
            <td className="px-3 py-3 whitespace-nowrap font-mono">{fmt(r.fecha_vencimiento)}{r.dias_restantes!==null&&<div className="text-[10px] text-slate-500">{r.dias_restantes<0?`Hace ${-r.dias_restantes}d`:`${r.dias_restantes}d restantes`}</div>}</td>
            <td className="px-3 py-3"><Badge variant={variant(r.estado)}>{r.estado}</Badge></td>
            <td className="px-3 py-3">{r.archivos?<span className="flex items-center gap-1"><Paperclip size={13}/>{r.archivos}</span>:<span className="text-slate-400">Sin archivo</span>}</td>
            <td className="px-3 py-3 text-right">{!anonymize&&<Button size="sm" variant="outline" onClick={()=>open(r)}>Gestionar</Button>}</td>
          </tr>)}</tbody>
        </table></div>}
    </Card>
    <Drawer open={!!form&&!anonymize} onClose={()=>{if(!busy)setForm(null)}} title={locked?'Gestionar documento':'Registrar requisito documental'} subtitle="Las fechas y archivos quedan asociados al ID del trabajador en SQL.">
      {form&&<form className="space-y-4" onSubmit={save}>
        <div className="grid sm:grid-cols-2 gap-3">
          <label className="text-xs font-medium space-y-1"><span>Trabajador</span><Select className="w-full" required disabled={busy||locked} value={form.employee} onChange={e=>selectForm(blank(form.kind,e.target.value))}>
            <option value="">Selecciona un trabajador</option>{data.empleados.map(e=><option key={e.id} value={e.id}>{e.nombre} · {e.local} ({e.id})</option>)}
          </Select></label>
          <label className="text-xs font-medium space-y-1"><span>Tipo de documento</span><Select className="w-full" disabled={busy||locked} value={form.kind} onChange={e=>selectForm(blank(e.target.value as Form['kind'],form.employee))}>
            <option value="sanitaria">Libreta sanitaria</option><option value="conducir">Licencia de conducir</option><option value="habilitacion">Otra habilitación</option>
          </Select></label>
          {form.kind==='habilitacion'&&<label className="text-xs font-medium space-y-1 sm:col-span-2"><span>Nombre de la habilitación</span><Input disabled={busy||locked} maxLength={65} placeholder="Ej. Manipulación de alimentos" value={form.title} onChange={e=>selectForm({...blank('habilitacion',form.employee),title:e.target.value})}/></label>}
          <label className="text-xs font-medium space-y-1"><span>Fecha de emisión (si se conoce)</span><Input type="date" max={data.hoy} disabled={busy} value={form.issued} onChange={e=>setForm({...form,issued:e.target.value})}/></label>
          <label className="text-xs font-medium space-y-1"><span>Fecha de vencimiento (si se conoce)</span><Input type="date" min={form.issued||undefined} disabled={busy} value={form.expiry} onChange={e=>setForm({...form,expiry:e.target.value})}/></label>
          {form.kind==='conducir'&&<label className="text-xs font-medium space-y-1 sm:col-span-2"><span>Clases de licencia (según el documento)</span><Input disabled={busy} maxLength={100} value={form.classes} onChange={e=>setForm({...form,classes:e.target.value})} placeholder="Ej. A.1.2, B.1, B.2"/></label>}
        </div>
        <label className="flex gap-2 items-center text-sm"><input type="checkbox" disabled={busy} checked={form.required} onChange={e=>setForm({...form,required:e.target.checked})}/> Requerido para su puesto</label>
        {!form.expiry&&form.required&&<p className="flex gap-2 items-center text-xs text-amber-600"><AlertTriangle size={14}/> Si no se informa un vencimiento, el control quedará pendiente.</p>}
        {duplicate&&<p className="text-xs text-blue-500">Este trabajador ya tiene este control. Se actualizará el mismo registro.</p>}
        <div className="border-t border-slate-200 dark:border-slate-800 pt-3 space-y-2">
          <p className="text-sm font-semibold">Archivos del legajo</p>
          {current?.adjuntos.map(a=><div key={a.id} className="flex items-center justify-between gap-2 text-xs"><span className="truncate">{a.nombre_archivo}</span><a className="text-blue-500 shrink-0" href={api.documentDownloadUrl(form.employee,a.id)} target="_blank" rel="noreferrer">Ver archivo</a></div>)}
          <label className="block text-xs text-slate-500">Adjuntar PDF o imágenes (frente, dorso u otros; hasta 10 MB por archivo)</label>
          <input type="file" multiple accept=".pdf,.png,.jpg,.jpeg,.webp" disabled={busy} onChange={e=>setFiles(Array.from(e.target.files||[]))} className="max-w-full text-xs text-slate-500 file:mr-2 file:rounded-lg file:border-0 file:px-3 file:py-2 file:bg-blue-600 file:text-white"/>
          <p className="text-xs text-slate-500">Los nuevos archivos se guardan en el equipo local. Los archivos anteriores se conservan.</p>
        </div>
        {formError&&<p role="alert" className="text-sm text-rose-500">{formError}</p>}
        <div className="flex justify-end gap-2"><Button type="button" variant="outline" disabled={busy} onClick={()=>setForm(null)}>Cancelar</Button><Button type="submit" disabled={busy||!form.employee}>{busy?'Guardando…':'Guardar control'}</Button></div>
      </form>}
    </Drawer>
  </div>
}
