import { useEffect, useRef, useState } from 'react';
import { AlertTriangle, CalendarDays, CheckCircle2, Download, Sparkles } from 'lucide-react';
import { api } from '../lib/api';
import { formatDateAR } from '../lib/utils';
import type { GlobalFilters } from '../types/rrhh';
import type { VacationPlanInput, VacationPlanResult } from '../types/vacationPlan';
import { Badge, Button, Card, Input, Select } from './ui/primitives';

const branches=['Entrada','Ruta 26','Colectora','Savio'];
const entities:Record<string,string>={Entrada:'Misión',Savio:'Misión','Ruta 26':'Il Comendatori',Colectora:'Il Comendatori'};
const argentinaToday=()=>new Intl.DateTimeFormat('sv-SE',{timeZone:'America/Argentina/Buenos_Aires',year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date());
function addDays(iso:string,n:number){const d=new Date(iso+'T12:00:00Z');d.setUTCDate(d.getUTCDate()+n);return d.toISOString().slice(0,10)}
const maxDate=(a:string,b:string)=>a>b?a:b;
function defaultYear(today:string){const first=addDays(today,30);const y=Number(first.slice(0,4));return first<=`${y}-04-30`?y-1:y;}
const dateRange=(year:number,today:string)=>({inicio:maxDate(`${year}-10-01`,addDays(today,30)),fin:`${year+1}-04-30`});
const hours=(n:number)=>(n/60).toLocaleString('es-AR',{maximumFractionDigits:1});
function errText(e:unknown){
  const msg=e instanceof Error?e.message:String(e);
  try{const p=JSON.parse(msg);if(typeof p.detail==='string')return p.detail;}catch{}
  return msg;
}

function Timeline({result,selected,anonymize}: {result:VacationPlanResult;selected:Set<string>;anonymize:boolean}) {
  const [month,setMonth]=useState(result.inicio.slice(0,7));
  const options:string[]=[];
  const first=new Date(result.inicio.slice(0,7)+'-01T12:00:00Z');
  while(first.toISOString().slice(0,7)<=result.fin.slice(0,7)){
    options.push(first.toISOString().slice(0,7));first.setUTCMonth(first.getUTCMonth()+1);
  }
  const shown=options.includes(month)?month:options[0];
  const [y,m]=shown.split('-').map(Number);
  const n=new Date(Date.UTC(y,m,0)).getUTCDate();
  const dates=Array.from({length:n},(_,i)=>`${shown}-${String(i+1).padStart(2,'0')}`);
  const roster=Array.from(new Map(result.propuestas.map(r=>[r.employee_id,r])).values());
  const active=roster.filter(r=>result.propuestas.some(p=>p.employee_id===r.employee_id&&p.inicio.slice(0,7)<=shown&&p.fin.slice(0,7)>=shown));
  return <Card className="p-4 space-y-3">
    <div className="flex flex-wrap gap-2 items-center justify-between">
      <h3 className="text-sm font-bold flex items-center gap-2"><CalendarDays size={16}/> Calendario de la propuesta</h3>
      <Select value={shown} onChange={e=>setMonth(e.target.value)} aria-label="Mes de propuesta">{options.map(v=><option key={v}>{v}</option>)}</Select>
    </div>
    <div className="flex flex-wrap gap-2 text-xs"><Badge variant="primary">Propuesta seleccionada</Badge><Badge variant="outline">No seleccionada</Badge><span className="text-slate-500">No representa vacaciones aprobadas. Las licencias existentes ya se consideraron en el cálculo.</span></div>
    {!active.length?<p className="text-xs text-slate-500">Sin propuestas en este mes.</p>:<div className="overflow-x-auto">
      <table className="w-full text-xs border-collapse"><thead><tr><th className="text-left sticky left-0 bg-white dark:bg-[#111623] px-2 py-2 min-w-40">Trabajador</th>{dates.map(d=><th key={d} className="px-1 text-slate-500 min-w-[24px]">{Number(d.slice(-2))}</th>)}</tr></thead>
        <tbody>{active.map(r=><tr key={r.employee_id} className="border-t border-slate-200 dark:border-slate-800">
          <td className="sticky left-0 bg-white dark:bg-[#111623] px-2 py-2 min-w-40"><b>{anonymize?'Trabajador '+r.employee_id:r.nombre}</b><div className="text-[10px] text-slate-500">{r.local} · {r.area}</div></td>
          {dates.map(d=>{const p=result.propuestas.some(x=>x.employee_id===r.employee_id&&x.inicio<=d&&x.fin>=d);return <td key={d} className="px-0.5" title={p?`${d} · Propuesto`:d}><div className={`h-5 rounded-sm ${p?(selected.has(r.employee_id)?'bg-blue-500':'bg-slate-300 dark:bg-slate-600'):'bg-slate-100 dark:bg-slate-800/60'}`}/></td>})}
        </tr>)}</tbody>
      </table>
    </div>}
  </Card>
}

export function AutomaticVacationPlanner({filters,anonymize,onSaved,today:serverToday}:{
  filters:GlobalFilters;anonymize:boolean;onSaved:(month:string)=>void;today:string;
}){
  const today=serverToday||argentinaToday();
  const [year,setYear]=useState(()=>defaultYear(today));
  const [range,setRange]=useState(()=>dateRange(defaultYear(today),today));
  const [local,setLocal]=useState(filters.local||'Todas');
  const [coverage,setCoverage]=useState<VacationPlanInput['cobertura']>('proyectada');
  const [complete,setComplete]=useState(true);
  const [split,setSplit]=useState(false);
  const [outside,setOutside]=useState(false);
  const [result,setResult]=useState<VacationPlanResult|null>(null);
  const [generated,setGenerated]=useState<VacationPlanInput|null>(null);
  const [selected,setSelected]=useState<Set<string>>(new Set());
  const [review,setReview]=useState(false);
  const [busy,setBusy]=useState('');
  const [error,setError]=useState('');
  const call=useRef(0);
  const availableBranches=branches.filter(b=>(filters.razon_social==='Todas'||entities[b]===filters.razon_social));
  const actualLocal=availableBranches.includes(local)?local:'Todas';
  const config:VacationPlanInput={periodo_vacacional:year,...range,local:actualLocal,razon_social:filters.razon_social,
    unidad:filters.unidad,cobertura:coverage,completa:complete,acuerdo_fraccionamiento:split,acuerdo_fuera_periodo:outside};
  const key=JSON.stringify(config);
  useEffect(()=>{call.current++;setResult(null);setGenerated(null);setReview(false);setSelected(new Set());setError('');setBusy('');},[key]);
  useEffect(()=>setLocal(filters.local||'Todas'),[filters.local]);
  const minDate=addDays(today,30);
  const outsidePeriod=range.inicio<`${year}-10-01`||range.fin>`${year+1}-04-30`;
  const invalid=!range.inicio||!range.fin||range.inicio>range.fin||range.inicio<minDate||(!outside&&outsidePeriod);
  const generate=async()=>{
    const n=++call.current;
    setBusy('preview');setError('');setResult(null);setGenerated(null);setReview(false);
    try{
      const r=await api.previewVacationPlan(config);
      if(n===call.current){setResult(r);setGenerated(config);setSelected(new Set(r.propuestas.map(p=>p.employee_id)));}
    }catch(e){if(n===call.current)setError(errText(e));}
    finally{if(n===call.current)setBusy('');}
  };
  const chosen=result?.propuestas.filter(p=>selected.has(p.employee_id))||[];
  const save=async()=>{
    if(!result||!generated||!selected.size||!review||anonymize||busy)return;
    if(!window.confirm(`¿Guardar ${chosen.length} tramos para ${selected.size} trabajadores como solicitudes pendientes? No se aprobarán ni se enviarán avisos.`))return;
    const n=++call.current;setBusy('save');setError('');
    try{
      const r=await api.applyVacationPlan({...generated,token:result.token,employee_ids:[...selected],revisar:review,rol:filters.role});
      if(n===call.current&&r.ok)onSaved(chosen[0].inicio.slice(0,7));
    }catch(e){if(n===call.current)setError(errText(e));}
    finally{if(n===call.current)setBusy('');}
  };
  const pdf=async()=>{
    if(!generated||!result||busy)return;
    setBusy('pdf');setError('');
    try{await api.exportVacationPlanPdf({...generated,token:result.token,anonymize});}
    catch(e){setError(errText(e));}finally{setBusy('');}
  };
  const name=(r:{nombre:string;employee_id:string})=>anonymize?'Trabajador '+r.employee_id:r.nombre;
  const toggled=(id:string)=>{setReview(false);setSelected(prev=>{const next=new Set(prev);if(next.has(id))next.delete(id);else next.add(id);return next;});};
  return <div className="space-y-5">
    <Card className="p-5 space-y-4">
      <div className="flex items-start justify-between gap-3"><div><h2 className="font-bold text-lg flex gap-2 items-center"><Sparkles size={19} className="text-blue-500"/> Distribución automática de vacaciones</h2>
        <p className="mt-1 text-xs text-slate-500">Planifica los saldos de cada trabajador utilizando los mínimos semanales por área, horarios existentes y todas las indisponibilidades. No modifica turnos ni vacaciones guardadas.</p></div><Badge variant="outline">Vista previa local</Badge></div>
      <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-3">
        <label className="text-xs space-y-1 font-medium"><span>Año de derecho</span><Select className="w-full" value={String(year)} disabled={!!busy} onChange={e=>{const y=Number(e.target.value);setYear(y);setRange(dateRange(y,today));setOutside(false);}}>
          {Array.from(new Set([year,...Array.from({length:6},(_,i)=>Number(today.slice(0,4))-2+i)])).sort((a,b)=>a-b).map(y=><option key={y}>{y}</option>)}
        </Select></label>
        <label className="text-xs space-y-1 font-medium"><span>Sucursal</span><Select className="w-full" value={actualLocal} disabled={!!busy} onChange={e=>setLocal(e.target.value)}><option value="Todas">Todas las visibles</option>{availableBranches.map(b=><option key={b}>{b}</option>)}</Select></label>
        <label className="text-xs space-y-1 font-medium"><span>Desde (preaviso mínimo)</span><Input type="date" min={minDate} value={range.inicio} disabled={!!busy} onChange={e=>setRange({...range,inicio:e.target.value})}/></label>
        <label className="text-xs space-y-1 font-medium"><span>Hasta</span><Input type="date" min={range.inicio} value={range.fin} disabled={!!busy} onChange={e=>setRange({...range,fin:e.target.value})}/></label>
      </div>
      <div className="grid sm:grid-cols-2 gap-3">
        <label className="text-xs space-y-1 font-medium"><span>Base de cobertura</span><Select className="w-full" value={coverage} disabled={!!busy} onChange={e=>setCoverage(e.target.value as VacationPlanInput['cobertura'])}><option value="proyectada">Proyectada (horarios conocidos, incluidos pendientes)</option><option value="confirmada">Solo horarios confirmados</option></Select></label>
        <label className="text-xs space-y-1 font-medium"><span>Política de mínimos</span><Select className="w-full" value={complete?'complete':'safe'} disabled={!!busy} onChange={e=>setComplete(e.target.value==='complete')}><option value="complete">Cobertura completa de todas las áreas de la sucursal</option><option value="safe">No aumentar déficits ya existentes</option></Select></label>
      </div>
      <div className="space-y-2 rounded-xl border border-slate-200 dark:border-slate-800 p-3">
        <label className="flex gap-2 items-start text-xs"><input type="checkbox" checked={split} disabled={!!busy} onChange={e=>setSplit(e.target.checked)}/><span>Permitir fraccionamiento: RRHH verificó el acuerdo de los trabajadores incluidos (cada tramo de al menos 7 días).</span></label>
        <label className="flex gap-2 items-start text-xs"><input type="checkbox" checked={outside} disabled={!!busy} onChange={e=>setOutside(e.target.checked)}/><span>Permitir fechas fuera de octubre–abril: existe acuerdo mutuo o autorización aplicable para los trabajadores incluidos.</span></label>
        <p className="text-xs text-slate-500">Ventana ordinaria del derecho {year}: 01/10/{year} a 30/04/{year+1}. Se priorizan meses de verano si no consta disfrute estival reciente. Validar historial, convenio y notificación; no se envían avisos.</p>
      </div>
      {invalid&&<p className="text-xs flex items-center gap-2 text-amber-600"><AlertTriangle size={15}/> Revisa el intervalo: inicio a partir del {formatDateAR(minDate)} y dentro de la ventana permitida.</p>}
      {!complete&&<p className="text-xs text-amber-600">Esta política no garantiza cubrir todos los mínimos: solo permite propuestas que no incrementen la brecha seleccionada.</p>}
      <div className="flex flex-wrap gap-2 items-center justify-between"><span className="text-xs text-slate-500">Usa filtros globales de razón social y área. Incluye personal de otras áreas al evaluar cobertura.</span><Button onClick={generate} disabled={invalid||!!busy}><Sparkles size={16}/>{busy==='preview'?'Calculando disponibilidad…':'Generar propuesta'}</Button></div>
      {error&&<p role="alert" className="text-sm text-rose-500">{error}</p>}
    </Card>
    {result&&generated&&<>
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        {[[new Set(result.propuestas.map(p=>p.employee_id)).size,'Trabajadores propuestos','text-blue-500'],[result.dias_propuestos,'Días distribuidos','text-emerald-500'],[result.sin_programar.length,'Requieren revisión','text-amber-500'],[result.saldos.filter(r=>r.saldo===0&&r.motivo==='Sin saldo adicional por programar.').length,'Sin saldo adicional','text-slate-500']].map(([n,label,style])=><Card key={String(label)} className="p-4"><p className="text-xs font-medium text-slate-500">{label}</p><p className={`text-2xl font-mono font-bold mt-1 ${style}`}>{n}</p></Card>)}
      </div>
      {result.propuestas.length===0&&<Card className="p-4 border-amber-300 dark:border-amber-500/30"><p className="text-sm font-semibold">No se encontró una distribución compatible con las condiciones actuales.</p><p className="mt-1 text-xs text-slate-500">Revisa los saldos, confirma horarios y concilia los períodos existentes. No se reducirán los mínimos ni se crearán turnos para forzar una propuesta.</p></Card>}
      {result.propuestas.length>0&&<>
        <Card className="overflow-hidden">
          <div className="px-4 py-3 flex flex-wrap gap-2 items-center justify-between border-b border-slate-200 dark:border-slate-800"><div><h3 className="text-sm font-bold">Períodos propuestos</h3><p className="text-xs text-slate-500">Selecciona trabajadores completos: si tienen varios tramos se guardan juntos.</p></div><Button variant="outline" size="sm" disabled={!!busy} onClick={()=>{setSelected(new Set(result.propuestas.map(p=>p.employee_id)));setReview(false)}}>Seleccionar todos</Button><Button variant="ghost" size="sm" disabled={!!busy} onClick={()=>{setSelected(new Set());setReview(false)}}>Quitar selección</Button></div>
          <div className="overflow-x-auto"><table className="w-full text-xs text-left"><thead className="bg-slate-50 dark:bg-slate-900/60"><tr>{['','Trabajador','Sucursal / área','Inicio','Fin','Días corridos','Saldo previo','Estado'].map((h,i)=><th key={i} className="px-3 py-3 whitespace-nowrap">{h}</th>)}</tr></thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">{result.propuestas.map(p=><tr key={p.employee_id+p.inicio}><td className="px-3 py-3"><input type="checkbox" aria-label={'Seleccionar '+name(p)} checked={selected.has(p.employee_id)} disabled={!!busy||anonymize} onChange={()=>toggled(p.employee_id)}/></td><td className="px-3 py-3 font-semibold">{name(p)}<div className="text-[10px] font-normal text-slate-400">{p.employee_id}</div></td><td className="px-3 py-3">{p.local}<div className="text-slate-500">{p.area}</div></td><td className="px-3 py-3 font-mono whitespace-nowrap">{formatDateAR(p.inicio)}</td><td className="px-3 py-3 font-mono whitespace-nowrap">{formatDateAR(p.fin)}</td><td className="px-3 py-3 font-bold">{p.dias}</td><td className="px-3 py-3">{p.saldo_previo} de {p.derecho}</td><td className="px-3 py-3"><Badge variant="primary">Propuesta</Badge>{p.fraccionado&&<div className="text-xs text-amber-500">Fraccionado</div>}</td></tr>)}</tbody></table></div>
        </Card>
        <Timeline result={result} selected={selected} anonymize={anonymize}/>
      </>}
      <Card className="overflow-hidden">
        <div className="px-4 py-3 border-b border-slate-200 dark:border-slate-800"><h3 className="font-bold text-sm">Cobertura antes y después · propuesta completa</h3><p className="text-xs text-slate-500">Horas-persona faltantes acumuladas durante el intervalo. Los mínimos semanales guardados prevalecen sobre los habituales. Desmarcar propuestas solo puede liberar más cobertura.</p></div>
        <div className="overflow-x-auto"><table className="w-full text-left text-xs"><thead className="bg-slate-50 dark:bg-slate-900/60"><tr>{['Sucursal','Área','Déficit confirmado antes → después','Déficit proyectado antes → después','Días con brecha proyectada'].map(h=><th key={h} className="px-3 py-3">{h}</th>)}</tr></thead><tbody className="divide-y divide-slate-200 dark:divide-slate-800">{result.cobertura_areas.map(r=><tr key={r.local+'|'+r.area}>
          <td className="px-3 py-2">{r.local}</td><td className="px-3 py-2">{r.area}</td><td className="px-3 py-2 font-mono">{hours(r.deficit_confirmado_antes)} → {hours(r.deficit_confirmado_despues)} h</td><td className="px-3 py-2 font-mono">{hours(r.deficit_proyectado_antes)} → {hours(r.deficit_proyectado_despues)} h</td><td className="px-3 py-2"><Badge variant={r.dias_con_brecha?'warning':'success'}>{r.dias_con_brecha} d</Badge></td></tr>)}</tbody></table></div>
        {!result.cobertura_areas.length&&<p className="p-3 text-xs text-amber-600">No hay mínimos positivos configurados para esta selección.</p>}
      </Card>
      {result.sin_programar.length>0&&<Card className="overflow-hidden"><div className="px-4 py-3 border-b border-slate-200 dark:border-slate-800"><h3 className="font-bold text-sm">Sin programar · {result.sin_programar.length}</h3><p className="text-xs text-slate-500">No se descartan derechos de vacaciones. Corrige los datos o planifica individualmente los casos que requieren revisión.</p></div><div className="overflow-x-auto"><table className="w-full text-left text-xs"><thead><tr>{['Trabajador','Sucursal','Derecho','Aprobados / pendientes imputados','Saldo estimado','Motivo'].map(h=><th key={h} className="px-3 py-3">{h}</th>)}</tr></thead><tbody className="divide-y divide-slate-200 dark:divide-slate-800">{result.sin_programar.map(r=><tr key={r.employee_id}><td className="px-3 py-2 font-semibold">{name(r)}</td><td className="px-3 py-2">{r.local}</td><td className="px-3 py-2">{r.derecho??'—'}</td><td className="px-3 py-2">{r.aprobados} / {r.pendientes}</td><td className="px-3 py-2">{r.saldo??'Por conciliar'}</td><td className="px-3 py-2 text-amber-600">{r.motivo}</td></tr>)}</tbody></table></div></Card>}
      <Card className="p-4 space-y-3">
        <div className="flex flex-wrap justify-between gap-2 items-center"><h3 className="font-bold text-sm">Revisión y registro</h3><Button size="sm" variant="outline" disabled={!!busy} onClick={pdf}><Download size={15}/>{busy==='pdf'?'Generando…':'PDF de la propuesta completa'}</Button></div>
        <p className="text-xs text-slate-500">{selected.size} trabajadores seleccionados · {chosen.length} tramos · {chosen.reduce((n,p)=>n+p.dias,0)} días corridos. Las solicitudes se guardarán como pendientes, no como aprobadas. La aprobación posterior exige volver a verificar cobertura confirmada.</p>
        {!anonymize&&<label className="flex gap-2 items-start text-xs"><input type="checkbox" checked={review} disabled={!!busy} onChange={e=>setReview(e.target.checked)}/><span>Revisé los derechos, imputación, sucursales, cobertura, acuerdos y criterios de inicio; autorizo guardar solo las propuestas seleccionadas.</span></label>}
        <Button disabled={!selected.size||!review||!!busy||anonymize} onClick={save}><CheckCircle2 size={16}/>{busy==='save'?'Guardando…':'Guardar como pendientes'}</Button>
      </Card>
    </>}
  </div>
}
