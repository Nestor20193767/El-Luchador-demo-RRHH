import {useState} from 'react';
import {AlertTriangle,CheckCircle2,Clock,CalendarDays,ShieldAlert,Users,ChevronDown} from 'lucide-react';
import {Card} from './ui/primitives';
import {hour} from './PlannerCoverage';
import type {AutoPlannerResult,OvertimeEstimate} from '../types/planner';
const day=(d:string)=>d.slice(8,10)+'/'+d.slice(5,7);
const hrs=(m:number)=>(m/60).toLocaleString('es-AR',{maximumFractionDigits:2})+' h-persona';
const money=(n:number|null)=>n===null?'Pendiente':n.toLocaleString('es-AR',{style:'currency',currency:'ARS'});
const groups=[
  {title:'Descanso y jornada',icon:Clock,match:/descanso|franco|límite|jornada declarada/i},
  {title:'Ausencias y disponibilidad',icon:CalendarDays,match:/ausencia|licencia|disponibilidad|horario ordinario viable/i},
  {title:'Padrón y área',icon:Users,match:/padrón|identidad|puesto|duplicado|identificar|área\/puesto/i},
  {title:'Calendario y apertura',icon:CalendarDays,match:/fecha oficial|cerrad|horario especial|apertura/i},
  {title:'Horas extra registradas',icon:Clock,match:/extra aprobada|horas extra/i},
  {title:'Otras revisiones',icon:ShieldAlert,match:/.*/},
];
function category(s:string){return groups.find(g=>g.match.test(s))!.title}
export function PlannerRiskOverview({result:r}:{result:AutoPlannerResult}){
  const [focus,setFocus]=useState('');
  const [query,setQuery]=useState('');
  const row=r.despues.find(d=>d.area+'|'+d.fecha===focus);
  const areas=[...new Set([...Object.keys(r.minimos),...r.despues.map(x=>x.area)])];
  const critical=r.despues.filter(d=>d.deficit_minutos>0);
  const warnings=r.advertencias;
  return <div className="space-y-4">
    <Card className="p-4 space-y-4">
      <h3 className="font-bold flex items-center gap-2"><ShieldAlert size={18}/> Cobertura y alertas</h3>
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
        <div className="rounded-xl border border-rose-500/25 bg-rose-500/10 p-3"><div className="text-xs text-rose-500">Déficit de cobertura</div><b className="text-lg">{hrs(critical.reduce((n,x)=>n+x.deficit_minutos,0))}</b></div>
        <div className="rounded-xl border border-amber-500/25 bg-amber-500/10 p-3"><div className="text-xs text-amber-500">Advertencias a revisar</div><b className="text-lg">{warnings.length}</b></div>
        <div className="rounded-xl border border-emerald-500/25 bg-emerald-500/10 p-3"><div className="text-xs text-emerald-500">Días/áreas con mínimo cubierto</div><b className="text-lg">{r.despues.filter(x=>x.deficit_minutos===0).length}</b></div>
      </div>
      <div className="flex flex-wrap gap-3 text-xs"><span className="text-rose-500">● Falta personal (seleccionar)</span><span className="text-emerald-500">● Cubierto</span><span className="text-slate-500">— Sin mínimo / cerrado</span></div>
      <div className="overflow-x-auto"><table className="w-full min-w-[590px] text-xs"><thead><tr className="text-slate-500"><th className="p-2 text-left">Área</th>{r.plan.dates.map(d=><th key={d}>{day(d)}</th>)}</tr></thead><tbody>
        {areas.map(a=><tr className="border-t border-slate-500/20" key={a}><td className="py-2 pr-3 font-semibold">{a}</td>{r.plan.dates.map(d=>{
          const c=r.despues.find(x=>x.area===a&&x.fecha===d),n=c?.pico_deficit||0;
          return <td key={d} className="p-1 text-center">{!c?<span className="text-slate-500">—</span>:n>0?<button aria-pressed={focus===a+'|'+d} className={'w-full rounded-lg p-2 font-semibold bg-rose-500/15 text-rose-500 hover:bg-rose-500/25 '+(focus===a+'|'+d?'ring-2 ring-rose-500':'')} onClick={()=>setFocus(focus===a+'|'+d?'':a+'|'+d)}>{n} {n===1?'falta':'faltan'}</button>:<div className="rounded-lg bg-emerald-500/10 p-2 text-emerald-600">OK</div>}</td>;
        })}</tr>)}
      </tbody></table></div>
      {row&&<div className="rounded-xl bg-rose-500/10 p-3 text-sm"><b>{row.area} · {day(row.fecha)} · {hrs(row.deficit_minutos)} faltantes</b><div className="mt-2 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2">{row.franjas_criticas.map((f,i)=><div className="rounded-lg border border-rose-500/20 p-2" key={i}>{hour(f.inicio)}–{hour(f.fin)} <b className="text-rose-500">· {f.faltan} {f.faltan===1?'persona':'personas'}</b></div>)}</div></div>}
      {warnings.length>0?<><div className="flex flex-wrap items-center justify-between gap-2"><h4 className="font-semibold flex items-center gap-2"><AlertTriangle className="text-amber-500" size={16}/> Advertencias agrupadas</h4><input aria-label="Buscar advertencias" placeholder="Buscar trabajador o advertencia" value={query} onChange={e=>setQuery(e.target.value)} className="rounded-lg border border-slate-500/25 bg-transparent p-2 text-xs w-full sm:w-60"/></div>
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-2 items-start">{groups.map(g=>{
        const all=warnings.filter(w=>category(w)===g.title), found=all.filter(w=>w.toLocaleLowerCase().includes(query.toLocaleLowerCase()));if(!found.length)return null;const Icon=g.icon;
        return <details key={g.title} className="rounded-xl border border-amber-500/25 bg-amber-500/5 p-3"><summary className="cursor-pointer list-none flex items-center gap-2"><Icon size={17} className="text-amber-500"/><b className="text-sm flex-1">{g.title}</b><span className="rounded-full bg-amber-500/15 text-amber-600 font-bold px-2 py-0.5 text-xs">{found.length}</span><ChevronDown size={15}/></summary><div className="mt-3 space-y-2">{found.map(w=>{const m=w.match(/^(.*?) · (\d{4}-\d{2}-\d{2}):\s*(.*)$/);return <div key={w} className="border-t border-slate-500/15 pt-2 text-xs">{m?<><div className="font-semibold">{m[1]} <span className="text-slate-500">· {day(m[2])}</span></div><p className="mt-0.5">{m[3]}</p></>:w}</div>})}</div></details>
      })}</div>{query&&!warnings.some(w=>w.toLocaleLowerCase().includes(query.toLocaleLowerCase()))&&<p className="text-xs text-slate-500">Sin coincidencias.</p>}</>:<p className="text-sm flex gap-2 text-emerald-600"><CheckCircle2 size={17}/> Sin advertencias de planificación.</p>}
    </Card>
    {r.horas_extra_estimadas&&<Reinforcement estimate={r.horas_extra_estimadas}/>}
  </div>
}
function Reinforcement({estimate:e}:{estimate:OvertimeEstimate}){
  const people=[...new Set(e.propuestas.map(p=>p.employee_id))];
  return <Card className="p-4 space-y-3">
    <h3 className="font-bold flex gap-2 items-center"><Clock size={18}/> Refuerzo y costo estimado de horas extra</h3>
    <p className="text-xs text-slate-500">Solo para déficit proyectado. Simulación de bloques contiguos al turno de personal identificado de la misma sucursal y área; no crea solicitudes ni aprueba horas extra.</p>
    {e.estado==='no_verificado'?<p className="rounded-lg p-3 bg-amber-500/10 text-amber-600 text-sm">No se pudo validar el registro de horas extra. No se estiman refuerzos hasta verificarlo.</p>:<>
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
        <div className="rounded-xl bg-blue-500/10 p-3"><div className="text-xs text-blue-500">Costo de extras conocido</div><b className="text-lg">{money(e.total_conocido_ars)}</b>{e.costos_pendientes>0&&<p className="text-xs text-amber-500">{e.costos_pendientes} bloques sin costo validado</p>}</div>
        <div className="rounded-xl bg-emerald-500/10 p-3"><div className="text-xs text-emerald-500">Refuerzo potencial</div><b className="text-lg">{hrs(e.minutos_cubiertos_estimados)}</b></div>
        <div className="rounded-xl bg-rose-500/10 p-3"><div className="text-xs text-rose-500">Déficit aún pendiente</div><b className="text-lg">{hrs(e.faltante_minutos_restante)}</b></div>
      </div>
      {!people.length?<p className="text-sm text-amber-600">No se encontró un bloque de refuerzo compatible con los datos disponibles. Revisar cobertura o necesidad de más personal.</p>:people.map(id=>{const ps=e.propuestas.filter(p=>p.employee_id===id),unknown=ps.some(p=>p.costo_ars===null);return <details key={id} className="rounded-xl border border-slate-500/20 p-3"><summary className="cursor-pointer font-semibold flex flex-wrap gap-2 items-center"><span className="flex-1">{ps[0].nombre}</span><span>{hrs(ps.reduce((n,p)=>n+p.horas*60,0)).replace('h-persona','h')}</span><span className="text-blue-500">{money(ps.reduce((n,p)=>n+(p.costo_ars||0),0))}{unknown?' + pendiente':''}</span></summary><div className="mt-3 overflow-x-auto"><table className="w-full min-w-[610px] text-xs"><thead className="text-slate-500"><tr><th className="text-left p-2">Fecha / área</th><th>Franja</th><th>Hora base</th><th>Recargo</th><th>Hora extra</th><th>Costo</th></tr></thead><tbody>{ps.map(p=><tr key={p.fecha+'|'+p.inicio} className="border-t border-slate-500/20"><td className="p-2">{day(p.fecha)} · {p.area}{p.alertas.length>0&&<div className="mt-1 text-amber-600" title={p.alertas.join('\n')}>{p.alertas.length} advertencias · revisar</div>}</td><td>{hour(p.inicio)}–{hour(p.fin)}</td><td>{money(p.valor_hora_base)}</td><td className="text-center">+{p.recargo_pct}%</td><td>{money(p.valor_hora_extra)}</td><td className="font-semibold">{money(p.costo_ars)}</td></tr>)}</tbody></table></div><p className="text-xs text-slate-500 mt-2">Sueldo mensual de referencia: {money(ps[0].sueldo_mensual_ars)} ÷ {e.horas_base_mes} h.</p>{ps.flatMap(p=>p.alertas.map(a=>day(p.fecha)+': '+a)).map((a,i)=><p className="text-xs text-amber-600" key={i}>{a}</p>)}</details>})}
      <p className="text-xs text-slate-500">Costo salarial directo de referencia, sin cargas adicionales. Máximo de simulación: {e.tope_simulacion_dia_horas} h por persona y día. Revisar descansos, régimen aplicable y aprobar por separado en Horas extra; no es garantía de cobertura.</p>
    </>}
  </Card>
}
