import {useEffect,useState,type FormEvent,type ReactNode} from 'react';
import {Scale,Plus,CalendarClock,FileText,Download,Wallet,CheckCircle2,AlertTriangle,ChevronLeft,Paperclip,Lock,KeyRound} from 'lucide-react';
import {toast} from 'sonner';
import {api,clearLegalAccessKey,getLegalAccessKey,setLegalAccessKey} from '../lib/api';
import {Badge,Button,Card,Input,Select} from '../components/ui/primitives';
import type {GlobalFilters} from '../types/rrhh';
import type {LegalCase,LegalCaseInput,LegalDetail,LegalStage} from '../types/legal';

const stages:LegalStage[]=['Negociación','Conciliación','Judicial','Acuerdo','Cerrado'];
const companies=['Misión','Il Comendatori'];
const locals:Record<string,string[]>={'Misión':['Entrada','Savio'],'Il Comendatori':['Ruta 26','Colectora']};
const eventTypes=['Carta documento recibida','Carta documento enviada','Comunicación con abogado','Audiencia / reunión','Notificación judicial','Otro'];
const movementLabels:Record<string,string>={ahorro:'Ahorro registrado',pago_reserva:'Pago con la reserva',pago_externo:'Pago con otros fondos',retiro:'Retiro de la reserva',reversion:'Reversión'};
const today=()=>{const p=new Intl.DateTimeFormat('en-CA',{timeZone:'America/Argentina/Buenos_Aires',year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(new Date());return ['year','month','day'].map(k=>p.find(v=>v.type===k)?.value).join('-')};
const cash=(n:number|null|undefined)=>n==null?'Sin informar':(n/100).toLocaleString('es-AR',{style:'currency',currency:'ARS'});
const amount=(n:number|null|undefined)=>n==null?'':(n/100).toFixed(2);
const localOnly=()=>['localhost','127.0.0.1','[::1]'].includes(window.location.hostname);
const area='w-full rounded-xl border border-slate-200 dark:border-slate-700 dark:bg-slate-900/70 px-3 py-2 text-sm min-h-[80px]';
const dateText=(d?:string|null)=>d?d.split('-').reverse().join('/'):'Sin fecha';
const err=(e:unknown)=>e instanceof Error?e.message:'No se pudo completar la operación.';
const fresh=(f:GlobalFilters):LegalCaseInput=>{
  const company=companies.includes(f.razon_social)?f.razon_social:companies.find(c=>locals[c].includes(f.local))||companies[0];
  return {razon_social:company,local:locals[company].includes(f.local)?f.local:null,fase:'Negociación',reclamante:'',asunto:'',reclamo:'',fecha_apertura:today(),abogado:'',demandados:'',juzgado:'',expediente:'',estimado_ars:'',minimo_ars:'',maximo_ars:'',fecha_estimacion:'',nota_estimacion:'',fecha_objetivo:''};
};
const edit=(c:LegalDetail):LegalCaseInput=>({razon_social:c.razon_social,local:c.local,fase:c.fase,reclamante:c.reclamante,asunto:c.asunto,reclamo:c.reclamo,fecha_apertura:c.fecha_apertura,abogado:c.abogado,demandados:c.demandados,juzgado:c.juzgado,expediente:c.expediente,estimado_ars:amount(c.estimado_centavos),minimo_ars:amount(c.minimo_centavos),maximo_ars:amount(c.maximo_centavos),fecha_estimacion:c.fecha_estimacion||'',nota_estimacion:c.nota_estimacion,fecha_objetivo:c.fecha_objetivo||'',version:c.version});
function Field({label,children}:{label:string;children:ReactNode}){return <label className="block text-xs font-medium text-slate-500 space-y-1"><span>{label}</span>{children}</label>}
function Stage({stage}:{stage:LegalStage}){return <Badge variant={stage==='Judicial'?'danger':stage==='Negociación'?'warning':stage==='Cerrado'?'outline':'success'}>{stage}</Badge>}
function Stat({label,value,note,tone=''}:{label:string;value:string|number;note?:string;tone?:string}){return <div className="rounded-xl border border-slate-200 dark:border-slate-800 p-3"><p className="text-xs text-slate-500">{label}</p><p className={'mt-1 text-xl font-bold tabular-nums '+tone}>{value}</p>{note&&<p className="text-xs text-slate-500 mt-1">{note}</p>}</div>}

export function LegalCasesPage({filters,anonymize}:{filters:GlobalFilters;anonymize:boolean}){
  const [items,setItems]=useState<LegalCase[]>([]);
  const [selected,setSelected]=useState<LegalDetail|null>(null);
  const [creating,setCreating]=useState(false);
  const [form,setForm]=useState<LegalCaseInput>(()=>fresh(filters));
  const [tab,setTab]=useState<'ficha'|'correspondencia'|'acciones'|'reserva'>('ficha');
  const [loading,setLoading]=useState(false);
  const [access,setAccess]=useState(false);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');
  const [search,setSearch]=useState('');
  const [stage,setStage]=useState('Todas');
  const [eventForm,setEventForm]=useState({tipo:eventTypes[0],fecha:today(),detalle:''});
  const [files,setFiles]=useState<File[]>([]);
  const [fileRevision,setFileRevision]=useState(0);
  const [task,setTask]=useState({tarea:'',fecha_limite:''});
  const [movement,setMovement]=useState({tipo:'ahorro',fecha:today(),importe_ars:'',nota:''});
  const [reverse,setReverse]=useState<{id:string;motivo:string}|null>(null);
  const [uploading,setUploading]=useState<string|null>(null);
  const [legalStatus,setLegalStatus]=useState<{mode:string;disabled:boolean;configured:boolean;requires_key:boolean;swa_auth:boolean;blob_storage:boolean}|null>(null);
  const [statusLoading,setStatusLoading]=useState(true);
  const [keyInput,setKeyInput]=useState('');
  const [unlocked,setUnlocked]=useState(()=>localOnly()||Boolean(getLegalAccessKey()));
  const [unlockError,setUnlockError]=useState('');
  const [unlocking,setUnlocking]=useState(false);

  useEffect(()=>{
    let active=true;
    setStatusLoading(true);
    api.getLegalStatus()
      .then(s=>{if(active){setLegalStatus(s);if(s.mode==='local'||s.swa_auth)setUnlocked(true);}})
      .catch(()=>{if(active)setLegalStatus(localOnly()?{mode:'local',disabled:false,configured:true,requires_key:false,swa_auth:false,blob_storage:false}:{mode:'cloud',disabled:false,configured:false,requires_key:true,swa_auth:false,blob_storage:false});})
      .finally(()=>{if(active)setStatusLoading(false);});
    return()=>{active=false};
  },[]);

  const allow=!anonymize&&!statusLoading&&Boolean(legalStatus?.configured)&&(unlocked||legalStatus?.mode==='local'||legalStatus?.swa_auth);
  const reload=async()=>{const r=await api.getLegalCases(filters);setItems(r.items)};
  const load=async(id:string)=>{const c=await api.getLegalCase(id);setSelected(c);setForm(edit(c));return c};
  useEffect(()=>{
    let active=true;
    setSelected(null);setCreating(false);setItems([]);setError('');setAccess(false);
    if(!allow)return;
    setLoading(true);
    api.getLegalCases(filters)
      .then(r=>{if(active){setItems(r.items);setAccess(true);}})
      .catch(e=>{
        if(!active)return;
        const msg=err(e);
        if(legalStatus?.requires_key&&/clave|autorizado|403/i.test(msg)){
          clearLegalAccessKey();setUnlocked(false);setUnlockError(msg);
        }else{
          setError(msg);
        }
      })
      .finally(()=>{if(active)setLoading(false)});
    return()=>{active=false};
  },[filters.razon_social,filters.local,allow]);

  const handleUnlock=async(e:FormEvent)=>{
    e.preventDefault();
    if(!keyInput.trim())return;
    setUnlocking(true);setUnlockError('');
    setLegalAccessKey(keyInput.trim());
    try{
      const r=await api.getLegalCases(filters);
      setItems(r.items);setAccess(true);setUnlocked(true);setKeyInput('');
      toast.success('Acceso confidencial de Gestión legal habilitado para esta sesión');
    }catch(ex){
      clearLegalAccessKey();setUnlocked(false);
      setUnlockError(err(ex));
    }finally{setUnlocking(false);}
  };

  const handleLock=()=>{
    clearLegalAccessKey();setUnlocked(false);setItems([]);setSelected(null);setCreating(false);setAccess(false);
    toast.success('Sesión de Gestión legal bloqueada');
  };
  const action=async(fn:()=>Promise<void>,message?:string)=>{setBusy(true);setError('');try{await fn();if(message)toast.success(message)}catch(e){setError(err(e));toast.error(err(e))}finally{setBusy(false)}};
  const open=(id:string)=>action(async()=>{await load(id);setTab('ficha');setCreating(false);setFiles([]);setEventForm({tipo:eventTypes[0],fecha:today(),detalle:''});setTask({tarea:'',fecha_limite:''});setMovement({tipo:'ahorro',fecha:today(),importe_ars:'',nota:''});setReverse(null)});
  const start=()=>{setSelected(null);setCreating(true);setForm(fresh(filters));setTab('ficha')};
  const set=(k:keyof LegalCaseInput,v:string)=>setForm(prev=>({...prev,[k]:v,...(k==='razon_social'?{local:null}:{})}));
  const save=(e:FormEvent)=>{e.preventDefault();action(async()=>{const c=await api.saveLegalCase(form,creating?undefined:selected?.id);setSelected(c);setForm(edit(c));setCreating(false);await reload()},'Expediente guardado')};
  const refresh=async()=>{if(selected)await load(selected.id);await reload()};
  const addEvent=(e:FormEvent)=>{e.preventDefault();if(!selected)return;const id=selected.id, attachments=[...files];
    action(async()=>{const result=await api.addLegalEvent(id,eventForm);setEventForm({tipo:eventTypes[0],fecha:today(),detalle:''});setFiles([]);setFileRevision(v=>v+1);const failed:string[]=[];
      for(const file of attachments){try{await api.uploadLegalAttachment(id,result.id,file)}catch(ex){failed.push(file.name+': '+err(ex))}}
      await refresh();if(failed.length)throw new Error('Evento guardado; adjuntos pendientes: '+failed.join(' · '))},'Comunicación registrada')};
  const upload=(event:string,files:FileList|null)=>{if(!selected||!files?.length)return;const id=selected.id;setUploading(event);
    action(async()=>{const failures=[];for(const file of Array.from(files)){try{await api.uploadLegalAttachment(id,event,file)}catch(e){failures.push(file.name+': '+err(e))}} await refresh();if(failures.length)throw new Error(failures.join(' · '))},'Adjuntos guardados').finally(()=>setUploading(null))};
  const addTask=(e:FormEvent)=>{e.preventDefault();if(selected)action(async()=>{await api.addLegalTask(selected.id,task);setTask({tarea:'',fecha_limite:''});await refresh()},'Tarea registrada')};
  const addMovement=(e:FormEvent)=>{e.preventDefault();if(selected)action(async()=>{await api.addLegalMovement(selected.id,movement);setMovement({tipo:'ahorro',fecha:today(),importe_ars:'',nota:''});await refresh()},'Movimiento registrado')};
  if(anonymize)return <Card className="p-5"><h2 className="font-bold">Gestión legal</h2><p className="text-sm text-slate-500 mt-2">Desactivá el modo anonimizado para consultar los expedientes privados.</p></Card>;
  if(statusLoading)return <Card className="p-5 text-sm text-slate-500">Verificando seguridad de Gestión legal…</Card>;
  if(!legalStatus?.configured)return <Card className="p-5 space-y-2"><h2 className="flex items-center gap-2 font-bold"><Lock size={18} className="text-amber-500"/> Gestión legal · Pendiente de activar en Azure</h2><p className="text-sm text-slate-500">Por seguridad, los expedientes judiciales permanecen bloqueados hasta configurar la variable secreta <code className="rounded bg-slate-100 px-1.5 py-0.5 text-xs dark:bg-slate-800">RRHH_LEGAL_ACCESS_KEY</code> (o SWA Linked Backend) en <b>Azure Container Apps</b>.</p></Card>;
  if(!allow)return <Card className="mx-auto max-w-md p-6 space-y-4">
    <div className="flex items-center gap-3">
      <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-blue-500/15 text-blue-500"><KeyRound size={20}/></div>
      <div>
        <h2 className="font-bold text-slate-900 dark:text-white">Acceso Confidencial · Gestión legal</h2>
        <p className="text-xs text-slate-500">Expedientes, cartas documento y reservas legales (Azure SQL + Blob Storage privado).</p>
      </div>
    </div>
    <form onSubmit={handleUnlock} className="space-y-3">
      <Field label="Clave confidencial de Gestión legal">
        <Input type="password" autoFocus required value={keyInput} onChange={e=>setKeyInput(e.target.value)} placeholder="Ingresá la clave de acceso…" disabled={unlocking}/>
      </Field>
      {unlockError&&<p className="text-xs text-rose-500">{unlockError}</p>}
      <Button type="submit" disabled={unlocking||!keyInput.trim()} className="w-full">{unlocking?'Verificando…':'Desbloquear Gestión legal'}</Button>
      <p className="text-[11px] text-slate-500">La clave se valida en el servidor y se conserva solo en esta pestaña (se borra automáticamente al cerrar sesión o la ventana).</p>
    </form>
  </Card>;
  const openCases=items.filter(c=>c.fase!=='Cerrado');
  const sum=(key:'estimado_centavos'|'saldo_centavos'|'faltante_centavos',rows=openCases)=>{const vals=rows.map(c=>c.reserva[key]).filter((v):v is number=>v!==null);return vals.length?vals.reduce((a,b)=>a+b,0):null};
  const cases=items.filter(c=>(stage==='Todas'||c.fase===stage)&&[c.asunto,c.reclamante,c.expediente,c.razon_social,c.local].some(x=>String(x||'').toLowerCase().includes(search.toLowerCase())));
  const locked=busy||selected?.fase==='Cerrado';
  return <div className="space-y-4">
    <Card className="p-5">
      <div className="flex flex-wrap gap-3 justify-between items-center"><div><h2 className="flex items-center gap-2 text-xl font-bold"><Scale className="text-blue-500"/> Gestión legal</h2><p className="text-xs text-slate-500 mt-1">Reclamos, cartas documento, expedientes y previsiones de caja · {legalStatus?.blob_storage?'Azure SQL + Blob Storage privado':'almacenamiento local privado'}</p></div><div className="flex items-center gap-2">{legalStatus?.requires_key&&<Button size="sm" variant="outline" onClick={handleLock}><Lock size={14}/> Bloquear</Button>}<Button disabled={busy||loading||!access} onClick={start}><Plus size={16}/> Nuevo expediente</Button></div></div>
      <div className="mt-4 grid gap-2 grid-cols-2 xl:grid-cols-4">
        <Stat label="Casos abiertos" value={openCases.length} note={openCases.filter(c=>c.fase==='Judicial').length+' en etapa judicial'}/>
        <Stat label="Estimación informada" value={cash(sum('estimado_centavos'))} note={openCases.filter(c=>c.estimado_centavos==null).length+' abiertos sin estimar'}/>
        <Stat label="Saldo reservado real registrado" value={cash(sum('saldo_centavos',items))} note="Incluye casos cerrados con saldo" tone="text-emerald-500"/>
        <Stat label="Faltante conocido · abiertos" value={cash(sum('faltante_centavos'))} note="No incluye casos sin estimación" tone="text-amber-500"/>
      </div>
    </Card>
    {error&&<Card role="alert" className="p-3 border-rose-500/40 text-sm text-rose-500">{error}</Card>}
    {!selected&&!creating?<Card className="p-4 space-y-3">
      <div className="flex gap-2 flex-wrap"><Input className="max-w-xs" placeholder="Buscar por reclamante o expediente" value={search} onChange={e=>setSearch(e.target.value)}/><Select value={stage} onChange={e=>setStage(e.target.value)}><option>Todas</option>{stages.map(s=><option key={s}>{s}</option>)}</Select></div>
      {loading?<p className="text-sm text-slate-500">Cargando expedientes…</p>:cases.length?<div className="overflow-x-auto"><table className="w-full min-w-[700px] text-sm text-left"><thead className="text-xs text-slate-500"><tr><th className="p-2">Reclamo</th><th className="p-2">Razón social / sucursal</th><th className="p-2">Etapa</th><th className="p-2 text-right">Faltante</th><th className="p-2">Acciones</th></tr></thead><tbody>{cases.map(c=><tr key={c.id} className="border-t dark:border-slate-800"><td className="p-2"><b>{c.asunto}</b><p className="text-xs text-slate-500">{c.reclamante}</p></td><td className="p-2">{c.razon_social}<p className="text-xs">{c.local||'Empresa · sin sucursal específica'}</p></td><td className="p-2"><Stage stage={c.fase}/></td><td className="p-2 text-right tabular-nums">{cash(c.reserva.faltante_centavos)}</td><td className="p-2"><Button size="sm" variant="outline" disabled={busy} onClick={()=>open(c.id)}>Ver expediente</Button>{(c.tareas_vencidas>0||c.reserva.vencido)&&<div className="text-xs text-amber-500 mt-1">Pendientes vencidos</div>}</td></tr>)}</tbody></table></div>:<p className="p-6 text-center text-sm text-slate-500">No hay expedientes en esta selección. Agregá el primero con Nuevo expediente.</p>}
    </Card>:<Card className="p-4 space-y-4">
      <div className="flex flex-wrap gap-2 items-center justify-between"><div className="flex gap-2 items-center"><Button size="sm" variant="outline" disabled={busy} onClick={()=>{setSelected(null);setCreating(false)}}><ChevronLeft size={16}/> Volver</Button><div><h3 className="font-bold">{creating?'Nuevo expediente':selected?.asunto}</h3>{selected&&<p className="text-xs text-slate-500">{selected.razon_social} · {selected.reclamante} · {selected.expediente||'Sin número judicial'}</p>}</div></div>{selected&&<Stage stage={selected.fase}/>}</div>
      <div className="flex flex-wrap gap-2 border-b dark:border-slate-800 pb-2">{([['ficha','Ficha del caso'],['correspondencia','Cartas y seguimiento'],['acciones','Plan de acción'],['reserva','Reserva legal']] as const).map(([id,label])=><Button key={id} disabled={busy||(creating&&id!=='ficha')} size="sm" variant={tab===id?'primary':'ghost'} onClick={()=>setTab(id)}>{label}</Button>)}</div>
      {tab==='ficha'&&<form onSubmit={save} className="space-y-4">
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
          <Field label="Razón social"><Select className="w-full" value={form.razon_social} disabled={busy} onChange={e=>set('razon_social',e.target.value)}>{companies.map(c=><option key={c}>{c}</option>)}</Select></Field>
          <Field label="Sucursal (opcional)"><Select className="w-full" value={form.local||''} onChange={e=>set('local',e.target.value)} disabled={busy}><option value="">Empresa · sin sucursal específica</option>{locals[form.razon_social]?.map(l=><option key={l}>{l}</option>)}</Select></Field>
          <Field label="Estado del caso"><Select className="w-full" value={form.fase} onChange={e=>set('fase',e.target.value)} disabled={busy}>{stages.map(k=><option key={k}>{k}</option>)}</Select></Field>
          <Field label="Quién reclama"><Input required maxLength={200} value={form.reclamante} onChange={e=>set('reclamante',e.target.value)} disabled={busy}/></Field>
          <Field label="Asunto"><Input required maxLength={200} value={form.asunto} onChange={e=>set('asunto',e.target.value)} disabled={busy} placeholder="Ej. Reclamo laboral"/></Field>
          <Field label="Fecha de apertura"><Input required type="date" max={today()} value={form.fecha_apertura} onChange={e=>set('fecha_apertura',e.target.value)} disabled={busy}/></Field>
          <div className="sm:col-span-2 xl:col-span-3"><Field label="Qué reclama / detalle"><textarea className={area} required value={form.reclamo} onChange={e=>set('reclamo',e.target.value)} disabled={busy}/></Field></div>
          <Field label="Abogado/a responsable"><Input value={form.abogado} onChange={e=>set('abogado',e.target.value)} disabled={busy}/></Field>
          <Field label="Juzgado (si corresponde)"><Input value={form.juzgado} onChange={e=>set('juzgado',e.target.value)} disabled={busy}/></Field>
          <Field label="Número de expediente"><Input value={form.expediente} onChange={e=>set('expediente',e.target.value)} disabled={busy}/></Field>
          <div className="sm:col-span-2 xl:col-span-3"><Field label="Personas y empresas demandadas / involucradas"><textarea className={area} value={form.demandados} onChange={e=>set('demandados',e.target.value)} disabled={busy}/></Field></div>
        </div>
        <div className="flex gap-2 items-center"><Button disabled={busy} type="submit">Guardar ficha</Button>{creating&&<span className="text-xs text-slate-500">Después de crearla podés añadir todas las comunicaciones, acciones y estimaciones.</span>}</div>
      </form>}
      {tab==='correspondencia'&&selected&&<div className="space-y-4">
        <form onSubmit={addEvent} className="rounded-xl border dark:border-slate-700 p-3 space-y-2"><h4 className="font-semibold">Registrar comunicación o evento</h4><div className="grid gap-2 sm:grid-cols-2"><Field label="Tipo"><Select className="w-full" value={eventForm.tipo} disabled={locked} onChange={e=>setEventForm({...eventForm,tipo:e.target.value})}>{eventTypes.map(t=><option key={t}>{t}</option>)}</Select></Field><Field label="Fecha"><Input type="date" required value={eventForm.fecha} disabled={locked} onChange={e=>setEventForm({...eventForm,fecha:e.target.value})}/></Field></div><Field label="Descripción / respuesta"><textarea className={area} required value={eventForm.detalle} disabled={locked} onChange={e=>setEventForm({...eventForm,detalle:e.target.value})}/></Field><Field label="Adjuntos (PDF o imágenes, hasta 10 MB por archivo)"><input key={fileRevision} type="file" multiple accept=".pdf,.png,.jpg,.jpeg,.webp" disabled={locked} onChange={e=>setFiles(Array.from(e.target.files||[]))}/></Field><Button disabled={locked} type="submit"><Paperclip size={16}/> Registrar evento{files.length?' y '+files.length+' adjuntos':''}</Button></form>
        <h4 className="font-semibold">Historial del expediente</h4>
        <div className="space-y-2">{selected.eventos.map(ev=><div key={ev.id} className="border-l-2 border-blue-500/40 pl-3 py-2"><div className="flex flex-wrap justify-between gap-2"><b className="text-sm">{ev.tipo}</b><span className="text-xs text-slate-500">{dateText(ev.fecha)}</span></div><p className="mt-1 text-sm whitespace-pre-wrap break-words">{ev.detalle}</p>{ev.adjuntos.map(d=><div key={d.id} className="rounded border dark:border-slate-800 mt-2 p-2 flex items-center gap-2 text-xs"><FileText size={15}/><span className="flex-1 break-all">{d.nombre}</span><Button size="sm" variant="outline" onClick={()=>action(()=>api.downloadLegalAttachment(selected.id,d.id,d.nombre))}><Download size={14}/> Descargar</Button></div>)}{eventTypes.includes(ev.tipo)&&!locked&&<label className="inline-flex items-center gap-1 text-xs text-blue-500 cursor-pointer mt-2"><Paperclip size={14}/>{uploading===ev.id?'Subiendo…':'Añadir adjuntos'}<input type="file" multiple accept=".pdf,.png,.jpg,.jpeg,.webp" className="sr-only" disabled={busy} onChange={e=>{upload(ev.id,e.target.files);e.target.value=''}}/></label>}</div>)}</div>
      </div>}
      {tab==='acciones'&&selected&&<div className="space-y-4">
        <form className="rounded-xl border dark:border-slate-700 p-3 space-y-2" onSubmit={addTask}><h4 className="font-semibold">Nueva acción pendiente</h4><div className="grid gap-2 sm:grid-cols-[2fr_1fr]"><Field label="Qué se debe hacer"><Input required value={task.tarea} disabled={locked} onChange={e=>setTask({...task,tarea:e.target.value})} placeholder="Ej. Solicitar estimación al abogado"/></Field><Field label="Fecha límite (opcional)"><Input type="date" value={task.fecha_limite} disabled={locked} onChange={e=>setTask({...task,fecha_limite:e.target.value})}/></Field></div><Button disabled={locked} type="submit"><Plus size={15}/> Agregar acción</Button></form>
        <p className="text-sm text-slate-500">{selected.tareas_pendientes} pendientes · {selected.tareas_vencidas} vencidas</p>
        {selected.tareas.map(t=><label key={t.id} className="flex flex-wrap items-center gap-2 p-3 rounded-lg border dark:border-slate-800"><input type="checkbox" disabled={locked} checked={t.completada} onChange={e=>action(async()=>{await api.setLegalTask(selected.id,t.id,e.target.checked);await refresh()})}/><span className={'flex-1 '+(t.completada?'line-through text-slate-500':'')}>{t.tarea}</span><span className="text-xs text-slate-500">{dateText(t.fecha_limite)}</span>{!t.completada&&t.fecha_limite&&t.fecha_limite<today()&&<Badge variant="danger">Vencida</Badge>}{t.completada&&<CheckCircle2 className="text-emerald-500" size={17}/>}</label>)}
        {!selected.tareas.length&&<p className="text-sm text-slate-500">Todavía no hay acciones. Ejemplos: responder carta, preparar documentación, negociar, verificar juzgado o solicitar presupuesto.</p>}
      </div>}
      {tab==='reserva'&&selected&&<div className="space-y-4">
        <form onSubmit={save} className="rounded-xl border border-violet-500/30 p-3 space-y-3"><h4 className="font-semibold flex items-center gap-2"><Wallet size={18} className="text-violet-500"/> Estimación informada por el abogado (ARS)</h4><div className="grid gap-2 sm:grid-cols-2 xl:grid-cols-3">
          <Field label="Estimado mínimo (opcional)"><Input type="number" min="0" step=".01" value={form.minimo_ars} disabled={busy} onChange={e=>set('minimo_ars',e.target.value)}/></Field>
          <Field label="Estimado de referencia"><Input type="number" min="0" step=".01" value={form.estimado_ars} disabled={busy} onChange={e=>set('estimado_ars',e.target.value)}/></Field>
          <Field label="Estimado máximo (opcional)"><Input type="number" min="0" step=".01" value={form.maximo_ars} disabled={busy} onChange={e=>set('maximo_ars',e.target.value)}/></Field>
          <Field label="Fecha de la estimación"><Input type="date" max={today()} value={form.fecha_estimacion} disabled={busy} onChange={e=>set('fecha_estimacion',e.target.value)}/></Field>
          <Field label="Fecha prevista para tener el dinero"><Input type="date" value={form.fecha_objetivo} disabled={busy} onChange={e=>set('fecha_objetivo',e.target.value)}/></Field>
          <div className="sm:col-span-2 xl:col-span-3"><Field label="Observaciones del abogado / conceptos incluidos"><textarea className={area} value={form.nota_estimacion} disabled={busy} onChange={e=>set('nota_estimacion',e.target.value)} placeholder="Honorarios, acuerdo, costas, intereses, etc. Solo lo informado."/></Field></div>
        </div><Button type="submit" disabled={busy}>Guardar estimación y recalcular</Button><p className="text-xs text-slate-500">No se calcula la indemnización ni el resultado judicial. Sin importe o fecha informados, no se inventa una meta.</p></form>
        <div className="grid gap-2 grid-cols-2 xl:grid-cols-4"><Stat label="Estimado total" value={cash(selected.reserva.estimado_centavos)}/><Stat label="Pagos registrados" value={cash(selected.reserva.pagado_centavos)}/><Stat label="Saldo reservado" value={cash(selected.reserva.saldo_centavos)} tone="text-emerald-500"/><Stat label="Faltante por ahorrar" value={cash(selected.reserva.faltante_centavos)} tone="text-amber-500"/></div>
        <div className="rounded-xl border border-violet-500/40 p-3"><div className="flex flex-wrap items-center gap-2"><CalendarClock size={17} className="text-violet-500"/><b>Plan de ahorro · objetivo {dateText(selected.fecha_objetivo)}</b>{selected.reserva.vencido&&<Badge variant="danger">Vencido · revisar fecha</Badge>}</div><div className="mt-3 grid grid-cols-3 gap-2"><Stat label="Por día corrido" value={cash(selected.reserva.diario_centavos)}/><Stat label="Próximos 7 días" value={cash(selected.reserva.semanal_centavos)}/><Stat label="Resto del mes" value={cash(selected.reserva.mes_restante_centavos)}/></div><p className="mt-2 text-xs text-slate-500">Desde hoy, en {selected.reserva.dias_restantes??'—'} días hasta la fecha objetivo. Se descuenta lo que ya pagaste y el saldo efectivamente registrado. No mueve dinero ni se suma a la reserva salarial.</p></div>
        <form onSubmit={addMovement} className="rounded-xl border dark:border-slate-800 p-3 space-y-3"><h4 className="font-semibold">Registrar movimiento real</h4><div className="grid gap-2 sm:grid-cols-2 xl:grid-cols-4"><Field label="Tipo"><Select className="w-full" value={movement.tipo} disabled={locked} onChange={e=>setMovement({...movement,tipo:e.target.value})}>{Object.entries(movementLabels).filter(([k])=>k!=='reversion').map(([k,v])=><option key={k} value={k}>{v}</option>)}</Select></Field><Field label="Fecha"><Input type="date" max={today()} required value={movement.fecha} disabled={locked} onChange={e=>setMovement({...movement,fecha:e.target.value})}/></Field><Field label="Importe (ARS)"><Input type="number" min=".01" step=".01" required value={movement.importe_ars} disabled={locked} onChange={e=>setMovement({...movement,importe_ars:e.target.value})}/></Field><Field label="Referencia / nota"><Input required value={movement.nota} disabled={locked} onChange={e=>setMovement({...movement,nota:e.target.value})}/></Field></div><Button type="submit" disabled={locked}>Registrar movimiento</Button></form>
        {selected.movimientos.length>0&&<div className="overflow-x-auto"><table className="w-full min-w-[650px] text-sm text-left"><thead className="text-xs text-slate-500"><tr><th className="p-2">Fecha</th><th>Tipo</th><th>Importe</th><th>Nota</th><th>Acción</th></tr></thead><tbody>{[...selected.movimientos].reverse().map(m=>{const reversed=selected.movimientos.some(x=>x.reversa_de===m.id);return <tr key={m.id} className={'border-t dark:border-slate-800 '+(reversed?'opacity-60':'')}><td className="p-2">{dateText(m.fecha)}</td><td>{movementLabels[m.tipo]||m.tipo}{reversed&&<Badge variant="outline">Revertido</Badge>}</td><td>{cash(m.centavos)}</td><td>{m.nota}</td><td>{!reversed&&m.tipo!=='reversion'&&<Button disabled={locked} size="sm" variant="outline" onClick={()=>setReverse({id:m.id,motivo:''})}>Revertir</Button>}</td></tr>})}</tbody></table></div>}
        {reverse&&<form className="rounded-xl border border-amber-500/40 p-3 space-y-2" onSubmit={e=>{e.preventDefault();action(async()=>{await api.reverseLegalMovement(selected.id,reverse.id,reverse.motivo);setReverse(null);await refresh()},'Movimiento revertido')}}><p className="text-sm font-semibold"><AlertTriangle size={16} className="inline text-amber-500"/> Reversión de movimiento (se conserva el historial)</p><Input required placeholder="Motivo de la corrección" value={reverse.motivo} onChange={e=>setReverse({...reverse,motivo:e.target.value})}/><div className="flex gap-2"><Button type="submit" disabled={locked}>Confirmar reversión</Button><Button type="button" variant="outline" onClick={()=>setReverse(null)}>Cancelar</Button></div></form>}
      </div>}
    </Card>}
  </div>
}
