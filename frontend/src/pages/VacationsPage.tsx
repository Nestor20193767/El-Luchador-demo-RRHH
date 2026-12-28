import React, { useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import { ArrowRight } from 'lucide-react';
import { api } from '../lib/api';
import { formatARS, formatDateAR } from '../lib/utils';
import type { GlobalFilters, ModuleId, VacationBalance, VacationRequest } from '../types/rrhh';
import { Badge, Button, Card, Input, Select, Skeleton } from '../components/ui/primitives';
import { VacationMonth } from '../components/VacationMonth';
import { MonitorPage } from './MonitorPage';
import { toast } from 'sonner';
import { AutomaticVacationPlanner } from '../components/AutomaticVacationPlanner';

const showDays = (n?: number | null) => n == null ? '—' : String(n);
const initialMonth = () => new Intl.DateTimeFormat('sv-SE', {timeZone:'America/Argentina/Buenos_Aires',year:'numeric',month:'2-digit'}).format(new Date());

export function VacationsPage({filters,onNavigate,anonymize=false}: {
  filters: GlobalFilters; onNavigate: (m: ModuleId) => void; anonymize?: boolean;
}) {
  const [solicitudes,setSolicitudes] = useState<VacationRequest[]>([]);
  const [saldos,setSaldos] = useState<VacationBalance[]>([]);
  const [month,setMonth] = useState(initialMonth);
  const year = Number(month.slice(0,4));
  const [today,setToday] = useState('');
  const [loading,setLoading] = useState(true);
  const [error,setError] = useState('');
  const [revision,setRevision] = useState(0);
  const [tab,setTab] = useState<'calendar'|'absence'|'auto'>('calendar');
  const [editing,setEditing] = useState<VacationBalance|null>(null);
  const [worked,setWorked] = useState('');
  const [working,setWorking] = useState('');
  const [busy,setBusy] = useState(false);
  const reload = () => setRevision(r=>r+1);
  const name = (r:{employee_id:string;nombre:string}) => anonymize ? 'Trabajador '+r.employee_id : r.nombre;
  useEffect(()=>{
    let live=true;
    setLoading(true);setError('');setEditing(null);
    api.getVacations(filters.local,year,filters.razon_social,filters.unidad)
      .then(r=>{if(live){setSolicitudes(r.solicitudes);setSaldos(r.saldos);setToday(r.hoy);}})
      .catch(e=>{if(live){setError(e.message);setSolicitudes([]);setSaldos([]);}})
      .finally(()=>{if(live)setLoading(false);});
    return ()=>{live=false;};
  },[filters.local,filters.razon_social,filters.unidad,year,revision]);
  const act = async (s:VacationRequest,estado:'Aprobada'|'Rechazada')=>{
    if(!window.confirm(estado==='Aprobada'?'¿Revisaste los cruces de vacaciones, ausentismo y cobertura?':'¿Rechazar esta solicitud?'))return;
    try{await api.resolveVacation(s.id,{estado,rol:filters.role});reload();}catch(e:any){toast.error(e.message);}
  };
  const follow = async (s:VacationRequest, values:Record<string,unknown>)=>{
    try{await api.followUpVacation(s.id,{...values,rol:filters.role});reload();}catch(e:any){toast.error(e.message);}
  };
  const saveEvidence = async (remove=false)=>{
    if(!editing)return;
    setBusy(true);
    try{
      await api.saveVacationEligibility(editing.employee_id,year,{...(remove?{quitar:true}:{dias_computables:Number(worked),dias_habiles:Number(working)}),rol:filters.role});
      toast.success('Servicios computables actualizados.');setEditing(null);reload();
    }catch(e:any){toast.error(e.message);}finally{setBusy(false);}
  };
  const active = saldos.filter(b=>b.dias_lct!=null);
  const sum = (key:'dias_aprobados'|'dias_tomados'|'dias_pendientes_solicitud'|'dias_programados')=>saldos.reduce((n,b)=>n+b[key],0);
  return <motion.div initial={{opacity:0,y:8}} animate={{opacity:1,y:0}} className="space-y-5">
    <div className="flex flex-wrap items-end justify-between gap-4">
      <div><h1 className="text-2xl font-extrabold text-slate-900 dark:text-white">Vacaciones y ausentismo</h1>
        <p className="text-sm text-slate-500">Disponibilidad, planificación y saldos de vacaciones por trabajador y sucursal.</p></div>
      <Button size="sm" onClick={()=>onNavigate('requests')}>Ir a Solicitudes <ArrowRight className="h-3.5 w-3.5"/></Button>
    </div>
    <div className="flex gap-2 flex-wrap"><Button variant={tab==='calendar'?'primary':'outline'} onClick={()=>setTab('calendar')}>Calendario y vacaciones</Button><Button variant={tab==='auto'?'primary':'outline'} onClick={()=>setTab('auto')}>Distribución automática</Button><Button variant={tab==='absence'?'primary':'outline'} onClick={()=>setTab('absence')}>Indicadores de ausentismo</Button></div>
    {tab==='absence'?<MonitorPage key={revision} filters={filters} anonymize={anonymize} section="absence"/>:tab==='auto'?<AutomaticVacationPlanner filters={filters} anonymize={anonymize} today={today} onSaved={m=>{setMonth(m);setTab('calendar');reload();toast.success('Propuestas remitidas al calendario como solicitudes pendientes.');}}/>:<>
      <VacationMonth anonymize={anonymize} filters={filters} revision={revision} month={month} onMonthChange={setMonth} onChanged={reload}/>
      <Card className="p-4 space-y-3">
        <div className="flex items-center justify-between flex-wrap gap-2"><h2 className="text-base font-bold">Referencia anual LCT</h2><label className="text-xs flex items-center gap-2">Año <Select value={String(year)} onChange={e=>setMonth(e.target.value+'-01')} className="w-24">{Array.from({length:9},(_,i)=>new Date().getFullYear()-3+i).concat(year).filter((v,i,a)=>a.indexOf(v)===i).sort((a,b)=>a-b).map(y=><option key={y}>{y}</option>)}</Select></label></div>
        <p className="text-xs text-slate-500">Antigüedad al 31/12/{year}: hasta 5 años, 14 días; más de 5 a 10, 21; más de 10 a 20, 28; más de 20, 35. Son días corridos. Los servicios computables o reingresos pueden alterar el derecho; sin dato suficiente se deja pendiente. El calendario no determina por sí solo a qué año de derecho pertenece una licencia.</p>
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">{[
          [active.reduce((n,b)=>n+(b.dias_lct??0),0),'Días de referencia calculados'],
          [sum('dias_programados'),'Días aprobados desde hoy'],
          [sum('dias_tomados'),'Días de disfrute confirmado'],
          [sum('dias_pendientes_solicitud'),'Días en solicitudes pendientes'],
        ].map(([n,label])=><div key={String(label)} className="rounded-xl border border-slate-200 dark:border-slate-700 p-3"><b className="text-2xl font-mono">{loading?'—':n}</b><div className="text-xs text-slate-500">{label}</div></div>)}</div>
        <p className="text-xs text-slate-500">{saldos.length-active.length} trabajadores sin derecho calculable. Los importes usan el promedio mensual anual proyectado de los pagos; pago completo = sueldo / 25 × días; plus = diferencia frente a sueldo / 30. La reserva mensual de costos usa el mismo cálculo.</p>
      </Card>
      {error&&<Card className="p-4 text-sm text-rose-600">{error}</Card>}
      <Card className="overflow-hidden">
        <div className="border-b border-slate-200 px-5 py-3 dark:border-slate-800"><h3 className="text-sm font-bold">Saldos por trabajador · {year}</h3><p className="text-xs text-slate-500">Referencia de derechos del año frente a fechas del calendario. El saldo del período resta solo las vacaciones imputadas expresamente a ese año; si falta imputación, no es definitivo.</p></div>
        <div className="overflow-x-auto"><table className="w-full text-left text-xs">
          <thead className="bg-slate-50/80 text-slate-500 dark:bg-slate-900/60"><tr>{['Trabajador / sucursal','Antigüedad al 31/12','Derecho est.','Aprob. calendario','Futuras','Pasadas sin confirmar','Disfrutadas','Pendientes','Sin año asignado','Imputadas al período','Saldo período est.','Pago total est.','Plus est.'].map(h=><th key={h} className="px-3 py-3 min-w-[76px]">{h}</th>)}</tr></thead>
          <tbody className="divide-y divide-slate-200/70 dark:divide-slate-800/70">
          {loading?<tr><td colSpan={13} className="p-4"><Skeleton className="h-8 w-full"/></td></tr>:saldos.map(b=><tr key={b.employee_id} className="hover:bg-slate-50/60 dark:hover:bg-slate-900/40">
            <td className="px-3 py-3 min-w-[170px]"><b>{name(b)}</b><div className="text-slate-500">{b.local} · {b.employee_id}</div></td>
            <td className="px-3 py-3 min-w-[200px]"><b>{b.antiguedad_texto}</b><div className="text-slate-500">Ingreso: {b.fecha_ingreso?formatDateAR(b.fecha_ingreso):'Sin ingreso'}</div><div className="text-slate-500">Base antigüedad: {b.fecha_base_antiguedad?formatDateAR(b.fecha_base_antiguedad):'Sin registrar'}</div><div className="text-xs text-amber-600">{b.criterio}</div><button className="text-blue-500 text-xs underline" onClick={()=>{setEditing(b);setWorked(b.dias_computables==null?'':String(b.dias_computables));setWorking(b.dias_habiles==null?'':String(b.dias_habiles));}}>Servicios computables</button></td>
            <td className="px-3 py-3 font-bold font-mono">{showDays(b.dias_lct)}{b.dias_lct==null&&b.dias_escala!=null?<div className="text-xs font-normal text-slate-500">Escala {b.dias_escala}</div>:null}</td>
            {[b.dias_aprobados,b.dias_programados,b.dias_transcurridos_sin_confirmar,b.dias_tomados,b.dias_pendientes_solicitud,b.dias_sin_periodo_asignado,b.dias_imputados].map((n,i)=><td key={i} className="px-3 py-3 font-mono">{n}</td>)}
            <td className="px-3 py-3"><Badge variant={(b.exceso_periodo??0)>0?'danger':b.dias_sin_periodo_asignado>0?'warning':'outline'}>{showDays(b.saldo_periodo)}{(b.exceso_periodo??0)>0?' · exceso '+b.exceso_periodo:''}</Badge>{(b.exceso_calendario??0)>0&&<div className="text-xs text-amber-600">Revisar {b.exceso_calendario} d adicionales en calendario</div>}</td>
            <td className="px-3 py-3 font-mono">{formatARS(b.monto_vacaciones_est)}</td><td className="px-3 py-3 font-mono">{formatARS(b.plus_vacacional_est)}</td>
          </tr>)}
          {!loading&&!saldos.length&&<tr><td colSpan={13} className="p-4 text-slate-500">Sin trabajadores para los filtros actuales.</td></tr>}
          </tbody>
        </table></div>
        {editing&&<div className="border-t p-4 space-y-2"><h4 className="text-sm font-semibold">Servicios computables de {name(editing)} · {year}</h4><p className="text-xs text-slate-500">Usa los días computables y los días hábiles del año validados por RRHH/contador; no deduzcas automáticamente los días computables de las ausencias.</p><div className="flex flex-wrap gap-2 items-end"><label className="text-xs">Días computables<Input type="number" min="0" max="366" step="1" value={worked} onChange={e=>setWorked(e.target.value)} className="w-32"/></label><label className="text-xs">Días hábiles<Input type="number" min="1" max="366" step="1" value={working} onChange={e=>setWorking(e.target.value)} className="w-32"/></label><Button disabled={busy||worked===''||working===''} onClick={()=>saveEvidence()}>Guardar</Button><Button variant="outline" disabled={busy} onClick={()=>saveEvidence(true)}>Quitar dato</Button><Button variant="outline" onClick={()=>setEditing(null)}>Cancelar</Button></div></div>}
      </Card>
      <Card className="p-4 space-y-2"><h3 className="text-sm font-bold">Períodos registrados · {solicitudes.length}</h3><p className="text-xs text-slate-500">Se muestran los períodos que coinciden con el calendario o están imputados al año seleccionado. Asigna el año de derecho solo cuando esté confirmado. Pago y disfrute son confirmaciones independientes, no transferencias.</p>
        {solicitudes.map(s=><div key={s.id} className="flex flex-wrap gap-2 items-center border border-slate-200 dark:border-slate-800 rounded-xl p-3 text-xs">
          <div className="min-w-[190px]"><b>{name(s)}</b><div className="text-slate-500">{s.local} · {formatDateAR(s.inicio)} al {formatDateAR(s.fin)} · {s.dias} días</div></div>
          <Badge variant={s.estado==='Aprobada'?'success':s.estado==='Pendiente'?'warning':'outline'}>{s.estado}</Badge><span>{s.tipo}</span>{s.auto_vacaciones&&<Badge variant="primary">Propuesta automática</Badge>}
          {s.estado!=='Rechazada'&&s.tipo.toLowerCase().includes('vacacion')&&<label className="text-xs">Año de derecho<Select className="w-36" value={s.periodo_vacacional==null?'':String(s.periodo_vacacional)} onChange={e=>follow(s,{periodo_vacacional:e.target.value?Number(e.target.value):null})}><option value="">Sin asignar</option>{[...new Set([year-1,year,year+1,Number(s.inicio.slice(0,4))-1,Number(s.inicio.slice(0,4)),s.periodo_vacacional].filter((v):v is number=>v!=null))].sort((a,b)=>a-b).map(y=><option key={y}>{y}</option>)}</Select></label>}
          {s.estado==='Pendiente'&&<><Button size="sm" variant="outline" onClick={()=>act(s,'Aprobada')}>Aprobar</Button><Button size="sm" variant="outline" onClick={()=>act(s,'Rechazada')}>Rechazar</Button></>}
          {s.estado==='Aprobada'&&s.tipo.toLowerCase().includes('vacacion')&&<>
            <label className="flex items-center gap-1"><input type="checkbox" checked={!!s.disfrute_confirmado} disabled={!today||s.fin>=today} onChange={e=>follow(s,{disfrute_confirmado:e.target.checked})}/> Disfrute confirmado</label>
            <label className="flex items-center gap-1"><input type="checkbox" checked={!!s.pago_confirmado} onChange={e=>follow(s,{pago_confirmado:e.target.checked})}/> Pago confirmado</label>
          </>}
        </div>)}
        {!loading&&!solicitudes.length&&<p className="text-xs text-slate-500">Sin períodos registrados para este año y filtros.</p>}
      </Card>
    </>}
  </motion.div>;
}
