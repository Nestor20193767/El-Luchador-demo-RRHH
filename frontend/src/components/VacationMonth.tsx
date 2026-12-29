import React, { useEffect, useState } from 'react';
import { CalendarDays, ChevronLeft, ChevronRight, AlertTriangle } from 'lucide-react';
import { toast } from 'sonner';
import { api } from '../lib/api';
import type { Employee, GlobalFilters } from '../types/rrhh';
import type { VacationCalendar } from '../types/planner';
import { Badge, Button, Card, Input, Select } from './ui/primitives';
import {EmployeeSelect} from './EmployeeSelect';
import { hour, matches } from './PlannerCoverage';

export function VacationMonth({filters, onChanged, month, onMonthChange, revision, anonymize=false}: {
  filters: GlobalFilters; onChanged: () => void; month: string; onMonthChange: (m: string) => void; revision: number; anonymize?: boolean;
}) {
  const [data, setData] = useState<VacationCalendar | null>(null);
  const [workers, setWorkers] = useState<Employee[]>([]);
  const [emp, setEmp] = useState('');
  const [start, setStart] = useState('');
  const [end, setEnd] = useState('');
  const [note, setNote] = useState('');
  const [kind, setKind] = useState('Vacaciones LCT');
  const [certificate,setCertificate]=useState('Pendiente');
  const [fullDay, setFullDay] = useState(true);
  const [hours, setHours] = useState('');
  const [busy, setBusy] = useState(false);
  const [selected, setSelected] = useState('');
  const [error, setError] = useState('');
  const vacation = kind === 'Vacaciones LCT';
  const period = vacation || kind === 'Licencia programada';
  const name = (v: {nombre:string;employee_id:string}) => anonymize?'Trabajador '+v.employee_id:v.nombre;
  useEffect(() => {
    let live = true;
    setData(null); setError('');
    api.getVacationCalendar(month).then(r => { if(live) setData(r); }).catch(e => { if(live) setError(e.message); });
    return () => { live = false; };
  }, [month, revision]);
  useEffect(() => { setSelected(''); }, [month]);
  useEffect(() => {
    let live = true;
    setEmp('');
    api.getEmployees(filters).then(r => { if(live) setWorkers(r.items.filter(e => e.estado_laboral !== 'Desvinculado')); }).catch(() => { if(live) setWorkers([]); });
    return () => { live = false; };
  }, [filters.razon_social, filters.local, filters.unidad]);
  const approved = (data?.aprobadas || []).filter(v => matches(v, filters));
  const pending = (data?.pendientes || []).filter(v => matches(v, filters));
  const absences = (data?.ausencias || []).filter(v => matches(v, filters));
  const conflicts = (data?.conflictos || []).filter(v => matches(v, filters));
  const offset = (new Date(month + '-01T12:00:00Z').getUTCDay()+6)%7;
  const grid = [...Array(offset).fill(''), ...(data?.dates || [])];
  const move = (delta: number) => {const d = new Date(month+'-01T12:00:00Z'); d.setUTCMonth(d.getUTCMonth()+delta); onMonthChange(d.toISOString().slice(0,7));};
  const criticalDays = [...new Set(conflicts.map(c => c.fecha))];
  const focus = selected || criticalDays[0] || '';
  const focusConflicts = conflicts.filter(c => c.fecha === focus);
  const invalid = !emp || !start || (period ? !end || end < start : !fullDay && !(Number(hours)>0 && Number(hours)<=24));
  const create = async () => {
    if (invalid) return;
    setBusy(true);
    try {
      if (period) {
        await api.createVacation({employee_id:emp,inicio:start,fin:end,tipo:vacation?kind:"Licencia",observacion:note,rol:filters.role});
        toast.success('Solicitud registrada; revisa la cobertura antes de aprobar.');
      } else {
        await api.createAbsence({employee_id:emp,fecha:start,tipo:kind,motivo:note,jornada_completa:fullDay,certificado_estado:kind==='Enfermedad'?certificate:undefined,horas:hours ? Number(hours):undefined});
        toast.success('Ausencia registrada en el planificador y el monitor.');
      }
      setNote('');setCertificate('Pendiente'); onMonthChange(start.slice(0,7)); onChanged();
    } catch(e:any) { toast.error(e.message); } finally { setBusy(false); }
  };
  return <Card className="p-4 space-y-4">
    <div className="flex flex-wrap gap-2 items-center justify-between">
      <div><h2 className="text-lg font-bold flex items-center gap-2"><CalendarDays size={19}/> Calendario mensual · disponibilidad</h2>
        <p className="text-xs text-slate-500">Vacaciones, licencias y ausencias fechadas. El riesgo muestra déficits adicionales frente al horario sin esas indisponibilidades.</p></div>
      <div className="flex gap-1"><Button size="sm" variant="outline" onClick={()=>move(-1)}><ChevronLeft size={16}/></Button><Input type="month" className="w-40" value={month} onChange={e=>e.target.value&&onMonthChange(e.target.value)}/><Button size="sm" variant="outline" onClick={()=>move(1)}><ChevronRight size={16}/></Button></div>
    </div>
    <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">{[
      [new Set(approved.map(x=>x.employee_id)).size,'Personas con vacaciones aprobadas'],
      [new Set(pending.map(x=>x.employee_id)).size,'Personas con vacaciones/licencias pendientes'],
      [new Set(absences.map(x=>x.employee_id)).size,'Personas con ausencias/licencias'],
      [criticalDays.length,'Días con riesgo adicional'],
    ].map(([n,label])=><div key={String(label)} className="border border-slate-200 dark:border-slate-700 rounded-lg p-3"><b className="text-2xl">{n}</b><div className="text-xs text-slate-500">{label}</div></div>)}</div>
    <div className="flex flex-wrap gap-2 text-xs"><Badge variant="success">Vacaciones aprobadas</Badge><Badge variant="warning">Vacaciones/licencias pendientes</Badge><Badge variant="danger">Ausencia / licencia</Badge></div>
    {data?.extras_error&&<p className="text-xs text-amber-500">{data.extras_error}</p>}
    {error ? <p className="text-xs text-rose-600">{error}</p> : !data ? <p className="text-xs text-slate-500">Cargando calendario...</p> :
      <div className="overflow-x-auto"><div className="grid grid-cols-7 gap-1 min-w-[760px]">
        {['Lun','Mar','Mié','Jue','Vie','Sáb','Dom'].map(d=><div key={d} className="font-bold text-xs p-2 text-center">{d}</div>)}
        {grid.map((d,i)=>{const a=approved.filter(s=>s.fecha===d),p=pending.filter(s=>s.fecha===d),x=absences.filter(s=>s.fecha===d),critical=criticalDays.includes(d);
          return d?<button key={d} onClick={()=>setSelected(d)} className={'min-h-24 border rounded p-2 text-left align-top '+(critical?'border-rose-500 bg-rose-500/10':'border-slate-200 dark:border-slate-700')+(selected===d?' ring-2 ring-blue-500':'')}>
            <div className="flex justify-between"><b>{Number(d.slice(-2))}</b>{critical&&<AlertTriangle size={14} className="text-rose-500"/>}</div>
            {a.slice(0,3).map(v=><div key={'v'+v.employee_id} className="mt-1 rounded bg-emerald-500/10 px-1 text-[10px]">{name(v)} · {v.local}</div>)}
            {p.slice(0,2).map(v=><div key={'p'+v.employee_id} className="mt-1 rounded bg-amber-500/15 px-1 text-[10px]">{name(v)} · Pendiente</div>)}
            {x.slice(0,3).map(v=><div key={'a'+v.employee_id} className="mt-1 rounded bg-rose-500/15 px-1 text-[10px]">{name(v)} · {v.ausencia || v.vacacion || 'Licencia'}{v.tipo==='laboral'?' (parcial)':''}</div>)}
            {(a.length>3||p.length>2||x.length>3)&&<div className="text-[10px]">+ más</div>}
          </button>:<div key={'empty'+i}/>;})}
      </div></div>}
    {focus&&<div className="space-y-2"><h3 className="text-sm font-bold">{focus} · detalle</h3>
      {[...approved,...pending,...absences].filter(v=>v.fecha===focus).map((v,i)=><div key={i} className="text-xs">{name(v)} · {v.local} · {v.area} <Badge variant={approved.includes(v)?'success':pending.includes(v)?'warning':'danger'}>{approved.includes(v)?'Vacaciones aprobadas':pending.includes(v)?(v.tipo==='licencia'?'Licencia pendiente':'Vacaciones pendientes'):(v.ausencia||v.vacacion||'Licencia')+(v.tipo==='laboral'?' · parcial':'')}</Badge></div>)}
      {focusConflicts.length>0&&<div className="overflow-auto max-h-48"><table className="text-xs w-full"><thead><tr><th className="text-left">Sucursal / área</th><th>Hora</th><th>Antes</th><th>Resultante</th><th>No disponibles</th></tr></thead><tbody>{focusConflicts.map((c,i)=><tr key={i} className="border-t border-slate-200 dark:border-slate-700"><td>{c.local} · {c.area}</td><td className="text-center">{hour(c.inicio)}–{hour(c.fin)}</td><td className="text-center">{c.antes_confirmados}/{c.minimo}</td><td className="text-center"><Badge variant="danger">{c.confirmados}/{c.minimo}</Badge></td><td>{anonymize?c.ausentes.length+' personas':c.ausentes.join(', ')}</td></tr>)}</tbody></table></div>}
    </div>}
    <div className="border-t border-slate-200 dark:border-slate-700 pt-3 space-y-2">
      <h3 className="text-sm font-bold">Registrar vacaciones o ausencia</h3>
      <div className="flex flex-wrap gap-2 items-center">
        <Select value={kind} className="w-44" onChange={e=>setKind(e.target.value)}>{['Vacaciones LCT','Licencia programada','Inasistencia','Enfermedad','ART','Licencia'].map(k=><option key={k}>{k}</option>)}</Select>
        <div className="w-56"><EmployeeSelect value={emp} onChange={setEmp} options={workers.map(e=>({id:e.id,label:anonymize?'Trabajador '+e.id:e.nombre}))}/></div>
        <label className="text-xs">Fecha inicial<Input type="date" className="w-36" value={start} onChange={e=>setStart(e.target.value)}/></label>
        {period?<label className="text-xs">Fecha final<Input type="date" className="w-36" value={end} min={start} onChange={e=>setEnd(e.target.value)}/></label>:<>
          <label className="text-xs">Duración<Select value={fullDay?'completa':'parcial'} onChange={e=>{setFullDay(e.target.value==='completa');setHours('')}}><option value="completa">Jornada completa (día)</option><option value="parcial">Ausencia parcial (horas)</option></Select></label>
          <Input type="number" min="0.25" max="24" step=".25" className="w-28" value={hours} onChange={e=>setHours(e.target.value)} placeholder={fullDay?'Horas (opc.)':'Horas'}/>
        </>}
        {kind==='Enfermedad'&&<label className="text-xs">Certificado médico<Select value={certificate} onChange={e=>setCertificate(e.target.value)}><option>Pendiente</option><option>Presentado</option><option>No presentado</option></Select></label>}
        <Input value={note} className="w-48" onChange={e=>setNote(e.target.value)} placeholder="Observación"/>
        <Button disabled={invalid||busy} onClick={create}>{period?'Registrar solicitud':'Registrar ausencia'}</Button>
      </div>
      {!period&&<p className="text-xs text-slate-500">Registro por día: la ausencia completa bloquea el turno; una parcial conserva el horario como pendiente de validar. Sin horas, se utiliza la jornada estimada existente.</p>}
      {kind==='Licencia programada'&&<p className="text-xs text-slate-500">Período planificado: una vez aprobado reserva disponibilidad, pero no crea eventos reales de ausentismo ni consume vacaciones.</p>}
    </div>
  </Card>;
}
