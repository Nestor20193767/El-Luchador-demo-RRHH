import React,{useEffect,useMemo,useState} from 'react';
import {CalendarDays,ChevronLeft,ChevronRight,AlertTriangle} from 'lucide-react';
import {toast} from 'sonner';
import {api} from '../lib/api';
import type {Employee,GlobalFilters} from '../types/rrhh';
import type {VacationCalendar} from '../types/planner';
import {Badge,Button,Card,Input,Select} from './ui/primitives';
import {hour,matches} from './PlannerCoverage';

export function VacationMonth({filters,onChanged}:{filters:GlobalFilters;onChanged:()=>void}){
 const [month,setMonth]=useState(new Date().toISOString().slice(0,7));
 const [data,setData]=useState<VacationCalendar|null>(null);
 const [workers,setWorkers]=useState<Employee[]>([]);
 const [emp,setEmp]=useState('');
 const [start,setStart]=useState('');
 const [end,setEnd]=useState('');
 const [note,setNote]=useState('');
 const [busy,setBusy]=useState(false);
 const [selected,setSelected]=useState('');
 const [error,setError]=useState('');
 const load=()=>{setError('');api.getVacationCalendar(month).then(setData).catch(e=>setError(e.message))};
 useEffect(()=>{load();setSelected('')},[month]);
 useEffect(()=>{api.getEmployees(filters).then(r=>{setWorkers(r.items.filter(e=>e.estado_laboral!=='Desvinculado'));setEmp('')}).catch(()=>setWorkers([]))},[filters.razon_social,filters.local,filters.unidad]);
 const approved=(data?.aprobadas||[]).filter(v=>matches(v,filters));
 const pending=(data?.pendientes||[]).filter(v=>matches(v,filters));
 const conflicts=(data?.conflictos||[]).filter(v=>matches(v,filters));
 const offset=(new Date(month+'-01T12:00:00Z').getUTCDay()+6)%7;
 const grid=[...Array(offset).fill(''),...(data?.dates||[])];
 const move=(delta:number)=>{const d=new Date(month+'-01T12:00:00Z');d.setUTCMonth(d.getUTCMonth()+delta);setMonth(d.toISOString().slice(0,7))};
 const daysCritical=[...new Set(conflicts.map(c=>c.fecha))];
 const focus=selected||daysCritical[0]||'';
 const focusConflicts=conflicts.filter(c=>c.fecha===focus);
 const create=async()=>{if(!emp||!start||!end||end<start)return;setBusy(true);try{await api.createVacation({employee_id:emp,inicio:start,fin:end,tipo:'Vacaciones LCT',observacion:note,rol:filters.role});toast.success('Solicitud registrada; revisa el cruce antes de aprobar.');setNote('');load();onChanged()}catch(e:any){toast.error(e.message)}finally{setBusy(false)}};
 return <Card className="p-4 space-y-4">
  <div className="flex flex-wrap gap-2 items-center justify-between"><div><h2 className="text-lg font-bold flex items-center gap-2"><CalendarDays size={19}/> Calendario mensual de vacaciones</h2><p className="text-xs text-slate-500">El riesgo indica pérdida de cobertura al incluir vacaciones aprobadas y solicitudes pendientes.</p></div><div className="flex gap-1"><Button size="sm" variant="outline" onClick={()=>move(-1)}><ChevronLeft size={16}/></Button><Input type="month" className="w-40" value={month} onChange={e=>e.target.value&&setMonth(e.target.value)}/><Button size="sm" variant="outline" onClick={()=>move(1)}><ChevronRight size={16}/></Button></div></div>
  <div className="grid grid-cols-3 gap-3">{[[new Set(approved.map(x=>x.employee_id)).size,'Trabajadores con vacaciones aprobadas'],[new Set(pending.map(x=>x.employee_id)).size,'Trabajadores con solicitudes pendientes'],[daysCritical.length,'Días con riesgo de cobertura']].map(([n,label])=><div key={String(label)} className="border border-slate-200 dark:border-slate-700 rounded-lg p-3"><b className="text-2xl">{n}</b><div className="text-xs text-slate-500">{label}</div></div>)}</div>
  {error?<p className="text-xs text-rose-600">{error}</p>:<div className="overflow-x-auto"><div className="grid grid-cols-7 gap-1 min-w-[760px]">{["Lun","Mar","Mié","Jue","Vie","Sáb","Dom"].map(d=><div key={d} className="font-bold text-xs p-2 text-center">{d}</div>)}{grid.map((d,i)=>{const a=approved.filter(s=>s.fecha===d),p=pending.filter(s=>s.fecha===d),critical=daysCritical.includes(d);return d?<button key={d} onClick={()=>setSelected(d)} className={'min-h-24 border rounded p-2 text-left align-top '+(critical?'border-rose-500 bg-rose-500/10':'border-slate-200 dark:border-slate-700')+(selected===d?' ring-2 ring-blue-500':'')}><div className="flex justify-between"><b>{Number(d.slice(-2))}</b>{critical&&<AlertTriangle size={14} className="text-rose-500"/>}</div>{a.slice(0,4).map(x=><div key={x.employee_id} className="mt-1 rounded bg-emerald-500/10 px-1 text-[10px]">{x.nombre} · {x.local}</div>)}{p.slice(0,3).map(x=><div key={x.employee_id} className="mt-1 rounded bg-amber-500/15 px-1 text-[10px]">{x.nombre} · Pendiente</div>)}{a.length+p.length>7&&<div className="text-[10px]">+ más</div>}</button>:<div key={'empty'+i}/>})}</div></div>}
  {focus&&<div className="space-y-2"><h3 className="text-sm font-bold">{focus} · detalle</h3>{[...approved,...pending].filter(v=>v.fecha===focus).map((v,i)=><div key={i} className="text-xs">{v.nombre} · {v.local} · {v.area} <Badge variant={approved.includes(v)?'success':'warning'}>{approved.includes(v)?'Aprobada':'Pendiente'}</Badge></div>)}{focusConflicts.length>0&&<div className="overflow-auto max-h-48"><table className="text-xs w-full"><thead><tr><th className="text-left">Sucursal / área</th><th>Hora</th><th>Antes</th><th>Resultante</th><th>No disponibles</th></tr></thead><tbody>{focusConflicts.map((c,i)=><tr key={i} className="border-t border-slate-200 dark:border-slate-700"><td>{c.local} · {c.area}</td><td className="text-center">{hour(c.inicio)}–{hour(c.fin)}</td><td className="text-center">{c.antes_confirmados}/{c.minimo}</td><td className="text-center"><Badge variant="danger">{c.confirmados}/{c.minimo}</Badge></td><td>{c.ausentes.join(', ')}</td></tr>)}</tbody></table></div>}</div>}
  <div className="border-t border-slate-200 dark:border-slate-700 pt-3"><h3 className="text-sm font-bold mb-2">Registrar período de vacaciones</h3><div className="flex flex-wrap gap-2"><Select value={emp} className="w-56" onChange={e=>setEmp(e.target.value)}><option value="">Trabajador</option>{workers.map(e=><option key={e.id} value={e.id}>{e.nombre}</option>)}</Select><Input type="date" className="w-36" value={start} onChange={e=>setStart(e.target.value)}/><Input type="date" className="w-36" value={end} min={start} onChange={e=>setEnd(e.target.value)}/><Input value={note} className="w-48" onChange={e=>setNote(e.target.value)} placeholder="Observación"/><Button disabled={!emp||!start||!end||end<start||busy} onClick={create}>Registrar solicitud</Button></div></div>
 </Card>
}
