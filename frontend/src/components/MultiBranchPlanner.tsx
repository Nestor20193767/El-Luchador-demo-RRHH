import {useEffect,useRef,useState} from 'react';
import {CalendarDays,ChevronLeft,ChevronRight,Play,ChevronDown} from 'lucide-react';
import {toast} from 'sonner';
import {api} from '../lib/api';
import {PlannerRiskOverview} from './PlannerRiskOverview';
import {BulkRosterEnable} from './BulkRosterEnable';
import type {AutoPlannerConfig,AutoPlannerInput,AutoBatchResult,AutoPlannerResult,DayConfig,DayMode} from '../types/planner';
import {Badge,Button,Card,Input,Select} from './ui/primitives';
import {hour,mondayISO} from './PlannerCoverage';
const days=['Lun','Mar','Mié','Jue','Vie','Sáb','Dom'];
const dateLabel=(d:string)=>d.slice(8)+'/'+d.slice(5,7);
const hr=(m:number)=>(m/60).toLocaleString('es-AR',{maximumFractionDigits:1});
const defaultDay:DayConfig={mode:'normal',desde:'',hasta:'',nota:''};
type Draft={cfg:AutoPlannerConfig;input:AutoPlannerInput};
export function MultiBranchPlanner({start,onStart,choices,onSelect,onApplied}:{start:string;onStart:(v:string)=>void;choices:[string,{razon_social:string}][];onSelect:(v:string)=>void;onApplied:()=>void}) {
  const [drafts,setDrafts]=useState<Draft[]>([]);
  const [pending,setPending]=useState(true);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');
  const [result,setResult]=useState<AutoBatchResult|null>(null);
  const [review,setReview]=useState(false);
  const [confirm,setConfirm]=useState(false);
  const [revision,setRevision]=useState(0);
  const generation=useRef(0);
  const key=choices.map(([b])=>b).join('|');
  const invalidate=()=>{generation.current++;setResult(null);setConfirm(false);setReview(false)};
  useEffect(()=>{let live=true;invalidate();setDrafts([]);setError('');setBusy(true);
    Promise.all(choices.map(([b])=>api.getAutoPlannerConfig(start,b))).then(configs=>{if(live)setDrafts(configs.map(cfg=>({cfg,input:{start:cfg.start,local:cfg.local,minimos:cfg.minimos,day_configs:cfg.day_configs,incluir_pendientes:true}})))}).catch(e=>{if(live)setError(e.message)}).finally(()=>{if(live)setBusy(false)});return()=>{live=false};
  },[start,key,revision]);
  const move=(n:number)=>{const d=new Date(start+'T12:00:00Z');d.setUTCDate(d.getUTCDate()+n);onStart(d.toISOString().slice(0,10))};
  const edit=(branch:string,area:string,i:number,raw:string)=>{
    const value=Number(raw);if(!Number.isInteger(value)||value<0||value>100)return;
    invalidate();setDrafts(all=>all.map(d=>d.cfg.local!==branch?d:{...d,input:{...d.input,minimos:{...d.input.minimos,[area]:d.input.minimos[area].map((v,idx)=>idx===i?value:v)}}}));
  };
  const changeDay=(fecha:string,idx:number,patch:Partial<DayConfig>)=>{
    invalidate();setDrafts(all=>{
      // One operating decision is applied to every selected branch, while
      // the minimum matrix remains independent and saved notes are retained.
      const current=all.map(d=>d.input.day_configs?.[fecha]??defaultDay);
      const sameHours=current.every(c=>c.mode==='medio_dia'&&c.desde===current[0]?.desde&&c.hasta===current[0]?.hasta);
      return all.map(d=>{
      const previous=d.input.day_configs?.[fecha]??defaultDay;
      const next={...previous,...patch};
      if(patch.mode==='medio_dia'){next.desde=sameHours?current[0].desde:'07:30';next.hasta=sameHours?current[0].hasta:'13:30'}
      else if(patch.mode){next.desde='';next.hasta=''}
      const minima=previous.mode!==next.mode?Object.fromEntries(Object.entries(d.input.minimos).map(([a,vals])=>{
        const base=d.cfg.habituales[a]?.[idx]??0;
        return [a,vals.map((v,i)=>i!==idx?v:next.mode==='cerrado'?0:next.mode==='alta_demanda'&&base>0?Math.min(100,base+1):base)];
      })):d.input.minimos;
      return {...d,input:{...d.input,minimos:minima,day_configs:{...d.input.day_configs,[fecha]:next}}};
    })});
  };
  const enableAll=async(payload:Parameters<typeof api.enableAllPlannerRoster>[0])=>{
    setBusy(true);setError('');
    try{
      const r=await api.enableAllPlannerRoster(payload);
      invalidate();
      setDrafts(old=>old.map(d=>({...d,cfg:{...d.cfg,...r.sucursales[d.cfg.local]}})));
      toast.success(`${r.cantidad} trabajadores habilitados para generar horarios.`);
      onApplied();
    }catch(e:any){setError(e.message)}finally{setBusy(false)}
  };
  const inputs=()=>drafts.map(d=>({...d.input,incluir_pendientes:pending}));
  const generate=async()=>{invalidate();const n=generation.current;setBusy(true);setError('');
    try{const p=await api.previewAutoBatch(inputs());if(n===generation.current){setResult(p);toast.success('Propuestas de todas las sucursales generadas, sin guardar.')}}catch(e:any){if(n===generation.current)setError(e.message)}finally{setBusy(false)}
  };
  const save=async(solo=false)=>{if(!result)return;setBusy(true);setError('');
    try{const r=await api.applyAutoBatch({items:inputs(),token:result.token,confirmar:solo?false:confirm,revisar_riesgos:review,solo_configuracion:solo});toast.success(`${r.sucursales} sucursales guardadas · ${r.cantidad} propuestas`);setRevision(v=>v+1);onApplied()}catch(e:any){setError(e.message)}finally{setBusy(false)}
  };
  const risks=!!result?.sucursales.some(r=>r.advertencias.length||r.despues.some(d=>d.deficit_minutos>0));
  return <div className="space-y-4">
    <Card className="p-4 space-y-4">
      <h2 className="flex items-center gap-2 font-bold text-lg"><CalendarDays size={19}/> Generar planificación semanal · multisucursal</h2>
      <div className="flex flex-wrap items-center gap-2"><Select value="Todas" disabled={busy} className="w-56" onChange={e=>onSelect(e.target.value)}><option value="Todas">Todas las sucursales</option>{choices.map(([b,r])=><option value={b} key={b}>{b} · {r.razon_social}</option>)}</Select><Button size="sm" variant="outline" disabled={busy} onClick={()=>move(-7)}><ChevronLeft size={16}/></Button><Input type="date" className="w-40" value={start} disabled={busy} onChange={e=>e.target.value&&onStart(mondayISO(e.target.value))}/><Button size="sm" variant="outline" disabled={busy} onClick={()=>move(7)}><ChevronRight size={16}/></Button><Badge variant="outline">{choices.length} sucursales · {drafts.reduce((n,d)=>n+d.cfg.personal,0)} habilitados</Badge></div>
      <p className="text-xs text-slate-500">Configurá el calendario una sola vez para las sucursales seleccionadas. Los mínimos por área y los horarios de cada trabajador permanecen independientes.</p>
      {drafts.length>0&&<div className="rounded-xl border border-slate-200 dark:border-slate-800 p-3 space-y-2">
        <div className="flex flex-wrap justify-between items-center gap-2"><h3 className="font-semibold text-sm">Calendario operativo común</h3><Badge variant="outline">{drafts.length} sucursales</Badge></div>
        <div className="grid grid-cols-2 md:grid-cols-4 xl:grid-cols-7 gap-2">{drafts[0].cfg.dates.map((d,i)=>{
          const all=drafts.map(x=>x.input.day_configs?.[d]??defaultDay);
          const c=all[0];
          const mixed=all.some(x=>x.mode!==c.mode||x.desde!==c.desde||x.hasta!==c.hasta);
          const locked=busy||d<drafts[0].cfg.hoy;
          return <div key={d} className={'rounded-lg border p-2 text-xs '+(mixed?'border-amber-500/40':c.mode==='cerrado'?'border-rose-500/40':'dark:border-slate-700')}>
            <b>{days[i]} {dateLabel(d)}</b>{drafts[0].cfg.feriados[d]?.map(f=><div key={f.nombre} className="text-violet-500">{f.nombre}</div>)}
            <Select aria-label={'Calendario común '+d} value={mixed?'':c.mode} disabled={locked} className="mt-1 w-full text-xs" onChange={e=>changeDay(d,i,{mode:e.target.value as DayMode})}>
              {mixed&&<option value="" disabled>Distinto por sucursal</option>}<option value="normal">Habitual</option><option value="medio_dia">Especial</option><option value="alta_demanda">Alta demanda</option><option value="cerrado">Cerrado</option>
            </Select>
            {!mixed&&c.mode==='medio_dia'&&<div className="mt-2 grid gap-1"><Input aria-label={'Apertura '+d} type="time" disabled={locked} value={c.desde} onChange={e=>changeDay(d,i,{desde:e.target.value})}/><Input aria-label={'Cierre '+d} type="time" disabled={locked} value={c.hasta} onChange={e=>changeDay(d,i,{hasta:e.target.value})}/></div>}
            {mixed&&<p className="mt-1 text-amber-500">{locked?'Configuración histórica distinta.':'Elegí un modo para unificar.'}</p>}
          </div>
        })}</div>
        <p className="text-xs text-slate-500">Los cambios se aplican a todas las sucursales de esta lista. Los días pasados y los horarios confirmados se conservan.</p>
      </div>}
      <BulkRosterEnable configs={drafts.map(d=>d.cfg)} busy={busy} onEnable={enableAll}/>
      {error&&<p className="text-sm text-rose-500">{error}</p>}
      {!drafts.length&&busy&&<p className="text-xs text-slate-500">Cargando mínimos y padrón…</p>}
      {drafts.map(({cfg,input})=><details open key={cfg.local} className="rounded-xl border border-slate-200 dark:border-slate-800">
        <summary className="flex flex-wrap gap-2 items-center cursor-pointer list-none p-3"><ChevronDown size={16}/><b>{cfg.local}</b><Badge variant="outline">{cfg.razon_social}</Badge><span className="text-xs text-slate-500">{cfg.personal} habilitados · {cfg.areas.length} áreas · {cfg.roster?.filter(r=>r.estado!=='habilitado').length??0} no habilitados</span></summary>
        <div className="p-3 border-t dark:border-slate-800 space-y-3">
          <div className="overflow-x-auto"><table className="w-full min-w-[650px] text-xs"><thead><tr className="text-slate-500"><th className="text-left p-2">Área / mínimo habitual</th>{cfg.dates.map((d,i)=><th key={d}>{days[i]} {dateLabel(d)}{input.day_configs?.[d]?.mode==='cerrado'&&<div className="text-rose-500">Cerrado</div>}</th>)}</tr></thead><tbody>{cfg.areas.map(a=><tr key={a} className="border-t dark:border-slate-800"><td className="p-2 font-medium">{a} <span className="text-slate-500">· {cfg.habituales[a]?.[0]??0}</span></td>{cfg.dates.map((d,i)=><td className="p-1 text-center" key={d}><Input aria-label={cfg.local+' '+a+' '+d} type="number" min="0" max="100" className="w-14 mx-auto text-center" disabled={busy||d<cfg.hoy||input.day_configs?.[d]?.mode==='cerrado'} value={String(input.minimos[a]?.[i]??0)} onChange={e=>edit(cfg.local,a,i,e.target.value)}/></td>)}</tr>)}</tbody></table></div>
          <details className="text-xs"><summary className="cursor-pointer text-slate-500">Revisar padrón y áreas (para corregir, seleccioná esta sucursal)</summary>{cfg.roster?.map(r=><div key={r.employee_id} className="flex justify-between gap-2 py-1"><span>{r.nombre} · {r.area}</span><Badge variant={r.estado==='habilitado'?'success':'warning'}>{r.estado}</Badge><span className="text-slate-500">{r.motivo}</span></div>)}</details>
        </div>
      </details>)}
      <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={pending} disabled={busy} onChange={e=>{setPending(e.target.checked);invalidate()}}/> Reservar disponibilidad para vacaciones y licencias pendientes</label>
      <Button disabled={busy||drafts.length!==choices.length} onClick={generate}><Play size={16}/> {busy?'Procesando…':'Generar todas las propuestas'}</Button>
    </Card>
    {result&&<><Card className="p-4"><h3 className="font-bold">Propuesta multisucursal · {result.start}</h3><p className="text-sm text-slate-500">{result.cantidad_propuestas} celdas propuestas · {result.sucursales.length} sucursales · sin guardar</p></Card>
      {result.sucursales.map(r=><BranchResult key={r.local} result={r}/>)}
      <Card className="p-4 space-y-3"><h3 className="font-bold">Guardar todas las sucursales</h3><p className="text-xs text-slate-500">Se guarda toda la propuesta en una sola operación. Si cambia la disponibilidad, se debe volver a generar.</p>{risks&&<label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={review} onChange={e=>setReview(e.target.checked)}/> Revisé los déficits y advertencias de todas las sucursales.</label>}<label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={confirm} onChange={e=>setConfirm(e.target.checked)}/> Confirmo las asignaciones propuestas.</label><div className="flex flex-wrap gap-2"><Button disabled={busy||risks&&!review} onClick={()=>save()}>{confirm?'Guardar y confirmar':'Guardar como propuesta'}</Button><Button variant="outline" disabled={busy||risks&&!review} onClick={()=>save(true)}>Guardar solo días y mínimos</Button></div></Card>
    </>}
  </div>;
}
function BranchResult({result:r}:{result:AutoPlannerResult}) {
  const ids=[...new Set(r.plan.shifts.map(s=>s.employee_id))];
  return <Card className="p-4 space-y-3"><h3 className="font-bold">{r.local} · {r.cantidad_propuestas} propuestas</h3><div className="flex flex-wrap gap-2"><Badge variant="warning">{hr(r.despues.reduce((n,x)=>n+x.deficit_minutos,0))} h-persona de déficit</Badge><Badge variant="outline">{r.advertencias.length} advertencias</Badge></div>
    <details><summary className="cursor-pointer font-semibold text-blue-500">Ver calendario por trabajador</summary><div className="mt-2 overflow-x-auto"><table className="w-full min-w-[850px] text-xs"><thead><tr><th className="text-left">Trabajador</th>{r.plan.dates.map(d=><th key={d}>{dateLabel(d)}</th>)}</tr></thead><tbody>{ids.map(id=>{const shifts=r.plan.shifts.filter(s=>s.employee_id===id);return <tr key={id} className="border-t dark:border-slate-800"><td className="p-2"><b>{shifts[0]?.nombre}</b><div className="text-slate-500">{shifts[0]?.area}</div></td>{r.plan.dates.map(d=>{const s=shifts.find(x=>x.fecha===d);return <td className="p-2" key={d}><div className={'rounded p-2 '+(s?.confirmado?'bg-emerald-500/10':s?.tipo==='laboral'?'bg-blue-500/10':'bg-slate-500/10')}>{s?s.local!==r.local?'Traslado → '+s.local:s.turno:'—'}{s?.solicitud_pendiente&&<div className="text-amber-500">Solicitud pendiente</div>}{s?.intervalos_extra_aprobados?.map(([a,b])=><div key={a} className="text-emerald-500">Extra aprobada {hour(a)}–{hour(b)}</div>)}</div></td>})}</tr>})}</tbody></table></div></details>
    <PlannerRiskOverview result={r}/>
  </Card>;
}
