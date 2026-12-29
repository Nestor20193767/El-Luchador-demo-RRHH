import {useEffect,useRef,useState} from 'react';
import {ChevronLeft,ChevronRight,Clock,AlertTriangle} from 'lucide-react';
import {toast} from 'sonner';
import {Badge,Button,Card,Input,Select} from './ui/primitives';
import {EmployeeSelect} from './EmployeeSelect';
import {mondayISO} from './PlannerCoverage';
import type {Employee,GlobalFilters} from '../types/rrhh';

export type OvertimeSeed={employee_id:string;fecha:string;inicio:string;fin?:string};
type Proposal=OvertimeSeed&{fin:string};
type Alert={codigo:string;mensaje:string;bloquea_aprobacion:boolean;bloquea_solicitud:boolean};
type Review={fecha:string;jornada:string|null;jornada_confirmada:boolean;intervalos_habituales:string[][];local:string;horas_habituales:number;horas_extra:number;horas_totales_dia:number;horas_totales_semana:number;horas_extra_mes:number;horas_extra_anio:number;descanso_anterior_min:number|null;descanso_siguiente_min:number|null;alertas:Alert[];puede_solicitar:boolean;puede_aprobar:boolean;recargo_pct:number;costo_estimado_ars:number|null};
type Row={id:number;employee_id:string;nombre:string;local:string;unidad_negocio:string;fecha:string;inicio_hhmm:string|null;fin_hhmm:string|null;horas:number;recargo_pct:number;costo_total_ars:number;estado:string;justificacion:string;solicitante:string|null;revisor:string|null;motivo_decision:string|null};
const endpoint=(import.meta.env.VITE_API_BASE_URL||'')+'/api/v1/productivity/planned-overtime';
async function request<T>(path='',method='GET',payload?:unknown):Promise<T>{
  const res=await fetch(endpoint+path,{method,headers:{'Content-Type':'application/json'},...(payload===undefined?{}:{body:JSON.stringify(payload)})});
  const data=await res.json().catch(()=>({}));
  if(!res.ok)throw new Error(typeof data.detail==='string'?data.detail:'No se pudo completar la operación ('+res.status+').');
  return data as T;
}
function addDays(date:string,n:number){const d=new Date(date+'T12:00:00Z');d.setUTCDate(d.getUTCDate()+n);return d.toISOString().slice(0,10)}
const money=(n:number)=>n.toLocaleString('es-AR',{style:'currency',currency:'ARS',maximumFractionDigits:2});
const num=(n:number)=>n.toLocaleString('es-AR',{maximumFractionDigits:2});
const rest=(n:number|null)=>n===null?'Sin turno contiguo':Math.max(0,Math.floor(n/60))+' h '+Math.max(0,n%60)+' min';
const activeFilter=(v:string)=>!!v&&!['Todas','Todos'].includes(v);
function query(start:string,f:GlobalFilters){const p=new URLSearchParams({start,end:addDays(start,6)});for(const k of ['razon_social','local','unidad'] as const)if(activeFilter(f[k]))p.set(k,f[k]);return '?'+p.toString()}
function useRows(start:string,filters:GlobalFilters){
  const [rows,setRows]=useState<Row[]>([]),[error,setError]=useState(''),[loading,setLoading]=useState(true),[version,setVersion]=useState(0);
  const path=query(start,filters);
  useEffect(()=>{let active=true;setLoading(true);setError('');setRows([]);request<{items:Row[]}>(path).then(v=>{if(active)setRows(v.items)}).catch(e=>{if(active)setError(e.message)}).finally(()=>{if(active)setLoading(false)});return()=>{active=false}},[path,version]);
  return {rows,error,loading,reload:()=>setVersion(v=>v+1)};
}
function ReviewDetails({review:r}:{review:Review}){
  return <div className="space-y-3 rounded-xl border border-slate-200 dark:border-slate-700 p-4">
    <div className="flex flex-wrap justify-between gap-2"><p className="font-semibold">{r.local} · {r.fecha}</p><Badge variant={r.jornada_confirmada?'success':'warning'}>{r.jornada_confirmada?'Jornada confirmada':'Jornada por confirmar'}</Badge></div>
    <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 text-sm">
      <div><p className="text-xs text-slate-500">Habitual</p><p className="font-bold">{num(r.horas_habituales)} h</p><p className="text-xs">{r.intervalos_habituales.map(v=>v.join('–')).join(' / ')||'Sin horario'}</p></div>
      <div><p className="text-xs text-slate-500">Extra solicitada</p><p className="font-bold text-blue-500">{num(r.horas_extra)} h</p></div>
      <div><p className="text-xs text-slate-500">Total del día</p><p className="font-bold">{num(r.horas_totales_dia)} h</p></div>
      <div><p className="text-xs text-slate-500">Total semanal previsto</p><p className="font-bold">{num(r.horas_totales_semana)} h</p></div>
      <div><p className="text-xs text-slate-500">Descanso anterior</p><p className="font-semibold">{rest(r.descanso_anterior_min)}</p></div>
      <div><p className="text-xs text-slate-500">Descanso siguiente</p><p className="font-semibold">{rest(r.descanso_siguiente_min)}</p></div>
      <div><p className="text-xs text-slate-500">Extra acumulada mes / año</p><p className="font-semibold">{num(r.horas_extra_mes)} / {num(r.horas_extra_anio)} h</p></div>
      <div><p className="text-xs text-slate-500">Costo estimado · +{r.recargo_pct}%</p><p className="font-semibold">{r.costo_estimado_ars===null?'Pendiente':money(r.costo_estimado_ars)}</p></div>
    </div>
    {r.alertas.length===0?<p className="text-sm text-emerald-500">Sin conflictos detectados en el horario disponible.</p>:r.alertas.map(a=><div key={a.codigo} className={'rounded p-2 flex gap-2 text-sm '+(a.bloquea_aprobacion?'bg-rose-500/10 text-rose-600 dark:text-rose-300':'bg-amber-500/10 text-amber-700 dark:text-amber-300')}><AlertTriangle size={16} className="shrink-0"/><span>{a.bloquea_aprobacion?'Bloqueo: ':'Aviso: '}{a.mensaje}</span></div>)}
    <p className="text-xs text-slate-500">Cálculo de planificación, no liquidación salarial. Los límites dependen del régimen aplicable.</p>
  </div>
}
function Rows({rows,onReview}:{rows:Row[];onReview?:(r:Row)=>void}){
  return rows.length?<div className="overflow-x-auto"><table className="w-full text-sm min-w-[700px]"><thead className="text-left text-xs text-slate-500"><tr><th className="py-2">Trabajador / sucursal</th><th>Fecha</th><th>Franja extra</th><th>Horas</th><th>Estado</th><th>Costo estimado</th>{onReview&&<th>Acción</th>}</tr></thead><tbody>{rows.map(r=><tr key={r.id} className="border-t border-slate-200 dark:border-slate-800"><td className="py-2 pr-2 font-medium">{r.nombre}<div className="text-xs font-normal text-slate-500">{r.local} · {r.unidad_negocio}</div>{r.justificacion&&<p className="text-xs text-slate-500">{r.justificacion}</p>}{r.solicitante&&<p className="text-xs text-slate-500">Solicitó: {r.solicitante}</p>}{r.revisor&&<p className="text-xs text-slate-500">Revisó: {r.revisor} · {r.motivo_decision}</p>}</td><td>{r.fecha}</td><td>{r.inicio_hhmm&&r.fin_hhmm?r.inicio_hhmm+'–'+r.fin_hhmm:<span className="text-amber-500">Sin intervalo</span>}</td><td>{num(r.horas)} h</td><td><Badge variant={r.estado==='Aprobada'?'success':r.estado==='Pendiente'?'warning':'danger'}>{r.estado}</Badge></td><td>{money(r.costo_total_ars||0)}</td>{onReview&&<td>{r.estado==='Pendiente'&&<Button size="sm" variant="outline" onClick={()=>onReview(r)}>Revisar</Button>}</td>}</tr>)}</tbody></table></div>:<p className="text-sm text-slate-500 py-3">No hay registros en esta semana.</p>
}
export function OvertimeWeekSummary({start,filters,areas}:{start:string;filters:GlobalFilters;areas:string[]|null}){
  const {rows,loading,error}=useRows(start,filters);
  const visible=rows.filter(r=>areas===null||areas.includes(r.unidad_negocio));
  const approved=visible.filter(r=>r.estado==='Aprobada');
  return <Card className="p-4 space-y-2"><div className="flex justify-between flex-wrap gap-2"><h2 className="font-bold flex items-center gap-2"><Clock size={16}/> Horas extra aprobadas</h2><span className="text-sm text-slate-500">{num(approved.reduce((s,r)=>s+r.horas,0))} h · {visible.filter(r=>r.estado==='Pendiente').length} pendientes</span></div><p className="text-xs text-slate-500">Separadas de la jornada habitual. Solo las aprobadas con una franja válida y trabajador disponible cuentan en la cobertura; los registros históricos sin intervalo no se incluyen.</p>{loading?<p className="text-sm text-slate-500">Cargando…</p>:error?<p className="text-sm text-amber-500">{error}</p>:<Rows rows={approved}/>}</Card>
}

export function PlannedOvertimePanel({filters,employees,start,onStart,initial}:{filters:GlobalFilters;employees:Employee[];start:string;onStart:(v:string)=>void;initial:OvertimeSeed|null}){
  const [form,setForm]=useState<Proposal>({...initial,employee_id:initial?.employee_id||'',fecha:initial?.fecha||start,inicio:initial?.inicio||'',fin:initial?.fin||''});
  const [reason,setReason]=useState(''),[requester,setRequester]=useState('');
  const [review,setReview]=useState<Review|null>(null),[busy,setBusy]=useState(false);
  const [selected,setSelected]=useState<Row|null>(null),[decisionReview,setDecisionReview]=useState<Review|null>(null),[reviewer,setReviewer]=useState(''),[decisionNote,setDecisionNote]=useState(''),[ack,setAck]=useState(false),[decisionError,setDecisionError]=useState('');
  const requestId=useRef(''),revision=useRef(0);
  const {rows,error,loading,reload}=useRows(start,filters);
  const eligible=employees.filter(e=>!['Desvinculado','Licencia'].includes(e.estado_laboral)&&(!activeFilter(filters.razon_social)||e.razon_social===filters.razon_social)&&(!activeFilter(filters.local)||e.local===filters.local)&&(!activeFilter(filters.unidad)||e.unidad_negocio===filters.unidad)).sort((a,b)=>a.nombre.localeCompare(b.nombre,'es'));
  const change=(part:Partial<Proposal>)=>{revision.current++;setForm(f=>({...f,...part}));setReview(null);requestId.current=''};
  useEffect(()=>{if(form.fecha<start||form.fecha>addDays(start,6))change({fecha:start});setSelected(null)},[start]);
  useEffect(()=>{if(form.employee_id&&!eligible.some(e=>e.id===form.employee_id))change({employee_id:''});setSelected(null)},[filters.razon_social,filters.local,filters.unidad]);
  const valid=!!form.employee_id&&form.fecha>=start&&form.fecha<=addDays(start,6)&&/^\d{2}:\d{2}$/.test(form.inicio)&&/^\d{2}:\d{2}$/.test(form.fin);
  async function preview(){const rev=revision.current;setBusy(true);setReview(null);try{const r=await request<Review>('/preview','POST',form);if(rev===revision.current)setReview(r)}catch(e:any){toast.error(e.message)}finally{setBusy(false)}}
  async function create(){if(!review?.puede_solicitar)return;setBusy(true);try{if(!requestId.current)requestId.current=crypto.randomUUID();await request('','POST',{...form,request_id:requestId.current,justificacion:reason.trim(),solicitante:requester.trim()});toast.success('Solicitud pendiente registrada');change({fin:''});setReason('');reload()}catch(e:any){toast.error(e.message)}finally{setBusy(false)}}
  async function openDecision(row:Row){setSelected(row);setDecisionReview(null);setDecisionNote('');setAck(false);setDecisionError('');if(!row.inicio_hhmm)return;setBusy(true);try{setDecisionReview(await request<Review>('/'+row.id+'/review'))}catch(e:any){setDecisionError(e.message)}finally{setBusy(false)}}
  async function decide(estado:'Aprobada'|'Rechazada'){if(!selected)return;setBusy(true);try{await request('/'+selected.id+'/decision','POST',{estado,revisor:reviewer.trim(),motivo:decisionNote.trim(),revisar_alertas:ack});toast.success('Solicitud '+estado.toLowerCase());setSelected(null);reload()}catch(e:any){setDecisionError(e.message);if(estado==='Aprobada'){setDecisionReview(null);setAck(false)}}finally{setBusy(false)}}
  return <div className="space-y-4">
    <Card className="p-4 flex flex-wrap items-center gap-2"><Button disabled={busy} size="sm" variant="outline" aria-label="Semana anterior" onClick={()=>onStart(addDays(start,-7))}><ChevronLeft size={16}/></Button><Button disabled={busy} size="sm" variant="outline" onClick={()=>onStart(mondayISO())}>Semana actual</Button><Input disabled={busy} type="date" className="w-36" value={start} onChange={e=>e.target.value&&onStart(mondayISO(e.target.value))}/><Button disabled={busy} size="sm" variant="outline" aria-label="Semana siguiente" onClick={()=>onStart(addDays(start,7))}><ChevronRight size={16}/></Button><span className="text-sm text-slate-500">{start} al {addDays(start,6)}</span></Card>
    <Card className="p-5 space-y-4"><h2 className="font-bold text-lg">Solicitar horas extra</h2><p className="text-sm text-slate-500">Añade una franja extraordinaria a la jornada habitual sin cambiar el turno base.</p>
      <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-3">
        <label className="text-sm space-y-1">Trabajador<EmployeeSelect disabled={busy} value={form.employee_id} onChange={v=>change({employee_id:v})} options={eligible.map(e=>({id:e.id,label:e.nombre+' · '+e.local}))}/></label>
        <label className="text-sm space-y-1">Fecha<Input disabled={busy} type="date" min={start} max={addDays(start,6)} value={form.fecha} onChange={e=>change({fecha:e.target.value})}/></label>
        <label className="text-sm space-y-1">Inicio extra<Input disabled={busy} placeholder="15:00" value={form.inicio} onChange={e=>change({inicio:e.target.value})}/></label>
        <label className="text-sm space-y-1">Fin extra<Input disabled={busy} placeholder="20:00" value={form.fin} onChange={e=>change({fin:e.target.value})}/></label>
        <label className="text-sm space-y-1">Solicitante<Input disabled={busy} value={requester} onChange={e=>{setRequester(e.target.value);requestId.current=''}} maxLength={120} placeholder="Nombre"/></label>
        <label className="text-sm space-y-1 lg:col-span-3">Motivo<Input disabled={busy} value={reason} onChange={e=>{setReason(e.target.value);requestId.current=''}} maxLength={500} placeholder="Ej. Refuerzo de cajas por alta demanda"/></label>
      </div><p className="text-xs text-slate-500">Formato HH:MM. Si cruza medianoche, registra cada fecha por separado.</p>
      <Button variant="outline" disabled={!valid||busy} onClick={preview}>Previsualizar jornada y descanso</Button>
      {review&&<><ReviewDetails review={review}/><Button disabled={busy||!review.puede_solicitar||!reason.trim()||requester.trim().length<2} onClick={create}>Enviar solicitud a revisión</Button>{!review.puede_aprobar&&review.puede_solicitar&&<p className="text-xs text-amber-500">Puede registrarse, pero no aprobarse hasta resolver los bloqueos.</p>}</>}
    </Card>
    <Card className="p-5 space-y-3"><h2 className="font-bold">Solicitudes y horas registradas</h2><div className="flex gap-4 flex-wrap text-sm"><span>{rows.filter(r=>r.estado==='Pendiente').length} pendientes</span><span>{num(rows.filter(r=>r.estado==='Aprobada').reduce((s,r)=>s+r.horas,0))} h aprobadas</span></div>{loading?<p>Cargando…</p>:error?<p className="text-rose-500">{error}</p>:<Rows rows={rows} onReview={r=>{if(!busy)openDecision(r)}}/>}</Card>
    {selected&&<Card className="p-5 space-y-3"><h2 className="font-bold">Revisar solicitud de {selected.nombre}</h2><p className="text-sm">{selected.fecha} · {selected.inicio_hhmm||'Sin intervalo'} {selected.fin_hhmm||''} · {selected.horas} h</p>{decisionReview?<ReviewDetails review={decisionReview}/>:!selected.inicio_hhmm?<p className="text-sm text-amber-500">Registro anterior sin horario exacto. No se puede aprobar: recházalo y crea una nueva solicitud con la franja.</p>:<p className="text-sm text-slate-500">{busy?'Validando…':'Vuelve a revisar el horario antes de aprobar.'}</p>}
      {decisionError&&<p className="text-sm text-rose-500">{decisionError}</p>}
      <div className="grid sm:grid-cols-2 gap-3"><label className="text-sm">Revisor<Input disabled={busy} value={reviewer} onChange={e=>setReviewer(e.target.value)} placeholder="Nombre de quien revisa" maxLength={120}/></label><label className="text-sm">Motivo de decisión<Input disabled={busy} value={decisionNote} onChange={e=>setDecisionNote(e.target.value)} maxLength={500}/></label></div>
      {!!decisionReview?.alertas.length&&decisionReview.puede_aprobar&&<label className="flex gap-2 text-sm"><input type="checkbox" checked={ack} onChange={e=>setAck(e.target.checked)}/> Revisé las advertencias y el régimen de jornada aplicable.</label>}
      <div className="flex gap-2 flex-wrap"><Button disabled={busy||!decisionReview?.puede_aprobar||!!decisionReview?.alertas.length&&!ack||reviewer.trim().length<2||!decisionNote.trim()} onClick={()=>decide('Aprobada')}>Aprobar</Button><Button variant="outline" disabled={busy||reviewer.trim().length<2||!decisionNote.trim()} onClick={()=>decide('Rechazada')}>Rechazar</Button>{selected.inicio_hhmm&&<Button variant="outline" disabled={busy} onClick={()=>openDecision(selected)}>Revalidar</Button>}<Button variant="outline" disabled={busy} onClick={()=>setSelected(null)}>Cerrar</Button></div>
      <p className="text-xs text-slate-500">La identidad del revisor se declara manualmente en este entorno local.</p>
    </Card>}
  </div>
}
