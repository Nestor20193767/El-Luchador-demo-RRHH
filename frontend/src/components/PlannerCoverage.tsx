import React,{useEffect,useMemo,useState} from 'react';
import {motion} from 'framer-motion';
import {AlertTriangle,ArrowRight,CalendarDays,ChartNoAxesColumn,ChevronRight,Users} from 'lucide-react';
import {api} from '../lib/api';
import {SPRING_TAB} from '../lib/motion';
import type {GlobalFilters} from '../types/rrhh';
import {BranchMultiSelect} from './BranchMultiSelect';
import type {CoverageSlot,PlannerWeek,PlanShift} from '../types/planner';
import {Badge,Button,Card,ElevatedPopover,InfoTip,RichTooltip} from './ui/primitives';
import {clipCoverage,groupCoverage,mergeCoverage,percent,summarizeCoverage,type AreaCoverage,type CoverageLevel,type CoverageSummary} from '../lib/coverageMetrics';

export const hour=(m:number)=>`${String(Math.floor(m/60)).padStart(2,'0')}:${String(m%60).padStart(2,'0')}`;
const todayISO=()=>{const parts=new Intl.DateTimeFormat('en',{timeZone:'America/Argentina/Buenos_Aires',year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(new Date());return ['year','month','day'].map(k=>parts.find(p=>p.type===k)?.value).join('-')};
export const mondayISO=(v?:string)=>{
  const day=new Date((v||todayISO())+'T12:00:00Z');
  const d=Number.isNaN(day.valueOf())?new Date():day;
  d.setUTCDate(d.getUTCDate()-((d.getUTCDay()+6)%7)); return d.toISOString().slice(0,10);
};
export const matches=(x:{razon_social:string;local:string;area?:string},f:GlobalFilters)=>(f.razon_social==='Todas'||x.razon_social===f.razon_social)&&(f.local==='Todas'||x.local===f.local)&&(f.unidad==='Todas'||!x.area||x.area===f.unidad);
export function coverageStatus(c:CoverageSlot):'danger'|'warning'|'success' {
  return c.deficit_proyectado?'danger':c.deficit_confirmado?'warning':'success';
}
const fmt=(n:number)=>n.toLocaleString('es-AR',{maximumFractionDigits:1});
const dateShort=(d:string)=>d.slice(8,10)+'/'+d.slice(5,7);
const days=['Lun','Mar','Mié','Jue','Vie','Sáb','Dom'];
const levelClasses:Record<CoverageLevel,string>={
  danger:'bg-rose-100 text-rose-800 border-rose-200 dark:bg-rose-500/20 dark:text-rose-200 dark:border-rose-500/30',
  warning:'bg-amber-100 text-amber-800 border-amber-200 dark:bg-amber-500/20 dark:text-amber-200 dark:border-amber-500/30',
  success:'bg-emerald-100 text-emerald-800 border-emerald-200 dark:bg-emerald-500/20 dark:text-emerald-200 dark:border-emerald-500/30',
  closed:'bg-slate-50 text-slate-400 border-slate-100 dark:bg-slate-800/40 dark:text-slate-500 dark:border-slate-800',
};
const levelLabels:Record<CoverageLevel,string>={danger:'Déficit previsto',warning:'Depende de confirmación',success:'Mínimo confirmado',closed:'Fuera de horario / sin mínimo'};
const cellValue=(s:CoverageSummary)=>s.level==='danger'?'−'+s.peakProjected:s.level==='warning'?'−'+s.peakConfirmed:s.level==='success'?'✓':'—';
const slotDescription=(s:CoverageSlot)=>`${s.local} · ${s.area}\n${dateShort(s.fecha)} ${hour(s.inicio)}–${hour(s.fin)} · mínimo ${s.minimo}, confirmados ${s.confirmados}, previstos ${s.proyectados}\nFaltan ${s.deficit_proyectado} previstos / ${s.deficit_confirmado} confirmados\nConfirmados: ${s.nombres.join(', ')||'ninguno'}\nExtra aprobada: ${(s.nombres_extra||[]).join(', ')||'ninguna'}\nSimulados: ${s.simulados.join(', ')||'ninguno'}\nNo disponibles: ${s.ausentes.join(', ')||'ninguno registrado'}`;
function Metric({label,value,sub,accent,tip,align='left',groups,onChoose}:{label:string;value:string;sub:string;accent:string;tip:string;align?:'left'|'right';groups:AreaCoverage[];onChoose:(g:AreaCoverage)=>void}){
  const [open,setOpen]=useState(false);
  const [tipOpen,setTipOpen]=useState(false);
  return <div
    className="relative min-w-0"
    onMouseEnter={()=>{if(!tipOpen)setOpen(true)}}
    onMouseLeave={()=>setOpen(false)}
    onBlur={e=>{if(!e.currentTarget.contains(e.relatedTarget as Node))setOpen(false)}}
  >
    <div
      role="button"
      tabIndex={0}
      aria-expanded={open}
      onClick={()=>setOpen(v=>!v)}
      onKeyDown={e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();setOpen(v=>!v);}}}
      className="group h-full w-full text-left rounded-xl border border-slate-200 bg-white/80 p-3.5 transition-all duration-150 hover:-translate-y-0.5 hover:border-blue-400/70 hover:shadow-md focus:outline-none focus:ring-2 focus:ring-blue-500/40 dark:border-slate-700/80 dark:bg-[#111623] dark:hover:border-blue-500/60 cursor-pointer"
    >
      <div className="flex items-center justify-between gap-2 text-xs font-semibold text-slate-600 dark:text-slate-300">
        <span>{label}</span>
        <InfoTip
          title={label}
          text={tip}
          align={align}
          position="bottom"
          onOpenChange={(isTip)=>{setTipOpen(isTip);if(isTip)setOpen(false);}}
        />
      </div>
      <div className={'mt-1.5 text-2xl font-extrabold tabular-nums '+accent}>{value}</div>
      <div className="mt-1 flex items-center justify-between gap-2 text-xs text-slate-500 dark:text-slate-400">
        <span>{sub}</span>
        <ChevronRight size={14} className="shrink-0 text-slate-400 transition-transform duration-150 group-hover:translate-x-0.5 group-hover:text-blue-400"/>
      </div>
    </div>
    <ElevatedPopover
      open={open && !tipOpen}
      onClose={()=>setOpen(false)}
      title="Áreas prioritarias"
      subtitle="Pulsa cualquier área para ver el detalle por franja horaria"
      align={align}
      widthClass="sm:w-80"
    >
      <div className="space-y-1.5 text-xs">
        {groups.length===0?<p className="py-1 text-slate-500 dark:text-slate-400">Sin faltantes registrados para este período.</p>:groups.slice(0,5).map(g=><RichTooltip key={g.key} content={<div className="space-y-1.5"><div className="flex items-center justify-between gap-2"><span className="font-bold text-white">{g.local} · {g.area}</span><Badge variant={g.peakProjected>0?'danger':'warning'}>{g.peakProjected>0?'Déficit previsto':'Por confirmar'}</Badge></div><div className="text-[11px] text-blue-300">{fmt(g.missingProjectedHours)} h-persona previstas · {fmt(g.missingConfirmedHours)} h sin confirmar</div>{g.worst&&<div className="space-y-0.5 text-[11px] text-slate-300"><div><b>Franja crítica:</b> {dateShort(g.worst.fecha)} {hour(g.worst.inicio)}–{hour(g.worst.fin)} ({g.worst.confirmados}/{g.worst.minimo} confirmados)</div><div><b>Confirmados:</b> {g.worst.nombres.join(', ')||'ninguno'}</div>{g.worst.simulados.length>0&&<div className="text-amber-300"><b>Por confirmar:</b> {g.worst.simulados.join(', ')}</div>}{g.worst.ausentes.length>0&&<div className="text-rose-300"><b>Ausentes/Vacaciones:</b> {g.worst.ausentes.join(', ')}</div>}</div>}<div className="pt-1 text-[10px] text-slate-400 border-t border-slate-700/70">Pulsa esta opción para abrir el detalle completo abajo</div></div>}><button type="button" onClick={()=>{onChoose(g);setOpen(false)}} className="group/item w-full text-left rounded-xl border border-slate-200/80 bg-slate-50/90 p-2.5 transition-all duration-150 hover:translate-x-0.5 hover:border-blue-400/60 hover:bg-blue-50/60 dark:border-slate-700/70 dark:bg-slate-800/80 dark:hover:border-blue-500/50 dark:hover:bg-slate-800 cursor-pointer"><div className="flex items-center justify-between gap-2 font-semibold text-slate-900 dark:text-white"><span>{g.local} · {g.area}</span><ChevronRight size={13} className="text-slate-400 transition-transform group-hover/item:translate-x-0.5 group-hover/item:text-blue-400"/></div><div className="mt-0.5 text-slate-600 dark:text-slate-300">{fmt(g.missingProjectedHours)} h-persona previstas · pico {g.peakProjected} faltantes</div>{g.worst&&<div className="text-[11px] text-slate-500 dark:text-slate-400">{dateShort(g.worst.fecha)} {hour(g.worst.inicio)}–{hour(g.worst.fin)} · {g.worst.confirmados}/{g.worst.minimo} confirmados</div>}</button></RichTooltip>)}
        {groups.length>5&&<p className="pt-1 text-center text-[11px] text-slate-500 dark:text-slate-400">+ {groups.length-5} áreas adicionales en el ranking inferior</p>}
      </div>
    </ElevatedPopover>
  </div>
}
export function PlannerCoverage({data,filters,onNavigate,areas,onSuggestExtra}:{data?:PlannerWeek|null;filters:GlobalFilters;onNavigate?:()=>void;areas?:string[];onSuggestExtra?:(s:PlanShift,inicio:number,fin:number)=>void}){
  const [branchSelection,setBranchSelection]=useState<string[]|null>(null);
  const [remote,setRemote]=useState<PlannerWeek|null>(null);
  const [error,setError]=useState('');
  const [expanded,setExpanded]=useState(false);
  const [period,setPeriod]=useState(onNavigate?todayISO():'');
  const [detail,setDetail]=useState<{key:string;day?:string;start?:number;end?:number}|null>(null);
  useEffect(()=>{if(data!==undefined)return;let active=true;api.getPlannerWeek(mondayISO()).then(v=>{if(active)setRemote(v)}).catch(()=>{if(active)setError('No se pudo consultar la cobertura.')});return()=>{active=false}},[data]);
  const plan=data??remote;
  const branchOptions=[...new Set((plan?.coverage||[]).filter(c=>matches(c,filters)).map(c=>c.local))].sort();
  const inBranch=(local:string)=>branchSelection===null||branchSelection.includes(local);
  useEffect(()=>{setBranchSelection(null)},[filters.razon_social,filters.local]);
  const activeDay=period&&plan?.dates.includes(period)?period:'';
  const slots=useMemo(()=>plan?.coverage.filter(c=>matches(c,filters)&&inBranch(c.local)&&(areas===undefined||areas.includes(c.area))&&(!activeDay||c.fecha===activeDay))||[],[plan,filters.razon_social,filters.local,filters.unidad,areas,activeDay,branchSelection]);
  const pending=useMemo(()=>{
    const m=new Map<string,{nombre:string;local:string;area:string;motivos:Set<string>;dias:Set<string>}>();
    for(const x of plan?.pending||[])if(matches(x,filters)&&inBranch(x.local)&&(areas===undefined||areas.includes(x.area))&&(!activeDay||x.fecha===activeDay)){
      if(!m.has(x.employee_id))m.set(x.employee_id,{nombre:x.nombre,local:x.local,area:x.area,motivos:new Set(),dias:new Set()});
      const p=m.get(x.employee_id)!;p.motivos.add(x.motivo);p.dias.add(x.fecha);
    }
    return [...m.entries()];
  },[plan,filters.razon_social,filters.local,filters.unidad,areas,activeDay,branchSelection]);
  const groups=useMemo(()=>groupCoverage(slots),[slots]);
  const risk=useMemo(()=>groups.filter(g=>g.peakConfirmed>0).sort((a,b)=>b.missingProjectedHours-a.missingProjectedHours||b.missingConfirmedHours-a.missingConfirmedHours),[groups]);
  const projectedRisk=risk.filter(g=>g.peakProjected>0);
  const totals=summarizeCoverage(slots);
  const confirmedPct=percent(totals.confirmedMinutes,totals.minutes);
  const projectedPct=percent(totals.projectedMinutes,totals.minutes);
  const transfers=(plan?.transfers||[]).filter(t=>(matches(t,filters)||matches({...t,local:t.origen},filters))&&(inBranch(t.local)||inBranch(t.origen))&&(areas===undefined||areas.includes(t.area))&&(!activeDay||t.fecha===activeDay));
  const branches=useMemo(()=>[...new Set(groups.map(g=>g.local))].sort(),[groups]);
  const columnStart=slots.length?Math.floor(Math.min(...slots.map(c=>c.inicio))/60)*60:0;
  const columnEnd=slots.length?Math.ceil(Math.max(...slots.map(c=>c.fin))/60)*60:0;
  const columns=activeDay?Array.from({length:(columnEnd-columnStart)/60},(_,i)=>({label:hour(columnStart+i*60),day:activeDay,start:columnStart+i*60,end:columnStart+(i+1)*60})): (plan?.dates||[]).map((day,i)=>({label:days[i]+' '+dateShort(day),day,start:0,end:1440}));
  const selected=detail&&groups.find(g=>g.key===detail.key);
  const selectedRows=selected&&detail?clipCoverage(selected.rows.filter(c=>!detail.day||c.fecha===detail.day),detail.start??0,detail.end??1440):[];
  const selectedSummary=summarizeCoverage(selectedRows);
  const selectGroup=(g:AreaCoverage)=>setDetail({key:g.key});
  const openPeriod=(day:string)=>{setPeriod(day);setDetail(null)};
  useEffect(()=>{setDetail(null)},[filters.razon_social,filters.local,filters.unidad,areas,branchSelection,plan?.dates[0]]);
  const maxHours=Math.max(1,...risk.map(g=>g.missingConfirmedHours));
  return <Card className="p-4 sm:p-5 space-y-4">
    <div className="flex flex-wrap justify-between items-start gap-3"><div><h2 className="font-bold text-lg text-slate-900 dark:text-white flex items-center gap-2"><CalendarDays size={18}/> Cobertura operativa {activeDay?'del día':'semanal'}</h2><p className="text-xs text-slate-500">Mínimos simultáneos por área; incluye refuerzos aprobados con horario válido. Planificación, no fichaje real de asistencia.</p></div>{!onNavigate&&<BranchMultiSelect options={branchOptions} value={branchSelection} onChange={setBranchSelection}/>}{onNavigate&&<Button size="sm" onClick={onNavigate}>Abrir planificador <ArrowRight size={15}/></Button>}</div>
    {!plan?<p className="text-sm text-slate-500">{error||'Consultando horarios...'}</p>:<>
      {!!plan.roster?.filter(r=>matches(r,filters)&&r.estado!=='habilitado').length&&<p className="text-xs text-amber-600 dark:text-amber-400">{plan.roster.filter(r=>matches(r,filters)&&r.estado!=='habilitado').length} registros del padrón no cuentan en cobertura. Revisa Diseñador Semana &amp; Feriados.</p>}
      {plan.extras_error&&<p className="text-xs text-amber-500">{plan.extras_error}</p>}
      <div className="flex items-center gap-1.5 flex-wrap">
        {[{id:'',label:'Semana'},...plan.dates.map((d,i)=>({id:d,label:`${d===todayISO()?'Hoy':days[i]} ${dateShort(d)}`}))].map((tab)=>{
          const isActive = (!activeDay && tab.id==='') || activeDay===tab.id;
          return (
            <button
              key={tab.id||'week'}
              type="button"
              onClick={()=>openPeriod(tab.id)}
              className={`relative rounded-lg px-3 py-1.5 text-xs font-semibold transition-colors cursor-pointer ${
                isActive
                  ? 'text-white'
                  : 'border border-slate-200 bg-white text-slate-600 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900/60 dark:text-slate-300 dark:hover:bg-slate-800'
              }`}
            >
              {isActive && (
                <motion.span
                  layoutId="coverage-day-pill"
                  transition={SPRING_TAB}
                  className="absolute inset-0 rounded-lg bg-blue-600 shadow-sm shadow-blue-600/30"
                />
              )}
              <span className="relative z-10">{tab.label}</span>
            </button>
          );
        })}
      </div>
      {slots.length===0?<p className="rounded-xl border border-dashed border-slate-300 dark:border-slate-700 p-5 text-center text-sm text-slate-500">No hay mínimos operativos configurados para la selección. No se puede calcular cobertura.</p>:<>
      <div className="grid gap-3 sm:grid-cols-3">
        <Metric label="Tiempo con mínimo confirmado" value={confirmedPct===null?'—':fmt(confirmedPct)+'%'} sub={`${fmt(projectedPct??0)}% previsto (incluye simulados)`} accent="text-blue-600 dark:text-blue-400" tip="Porcentaje del tiempo operativo donde el personal confirmado alcanza el mínimo requerido por área. Pasa el cursor sobre la tarjeta (o tócala) para ver las áreas prioritarias." align="left" groups={risk} onChoose={selectGroup}/>
        <Metric label="Horas-persona faltantes" value={fmt(totals.missingProjectedHours)+' h'} sub={`${fmt(totals.missingConfirmedHours)} h sin cobertura confirmada`} accent="text-rose-600 dark:text-rose-400" tip="Total de horas-persona que faltan cubrir respecto al mínimo simultáneo configurado. Incluye turnos previstos; debajo figura el faltante sin confirmar." align="left" groups={projectedRisk} onChoose={selectGroup}/>
        <Metric label="Áreas con déficit previsto" value={`${projectedRisk.length} / ${groups.length}`} sub={`${risk.length-projectedRisk.length} áreas adicionales pendientes de confirmar`} accent="text-amber-600 dark:text-amber-400" tip="Cantidad de áreas × sucursal que presentan al menos una franja horaria por debajo del mínimo configurado en el período seleccionado." align="right" groups={[...projectedRisk,...risk.filter(g=>!g.peakProjected)]} onChoose={selectGroup}/>
      </div>
      <div className="rounded-xl border border-slate-200 dark:border-slate-700 p-3.5 space-y-3">
        <h3 className="font-bold text-sm">Semáforo por sucursal</h3>
        <div className="grid gap-3 sm:grid-cols-2">{branches.map(b=>{const rows=groups.filter(g=>g.local===b);const v=summarizeCoverage(rows.flatMap(g=>g.rows));const green=percent(v.confirmedMinutes,v.minutes)??0;const amber=Math.max(0,(percent(v.projectedMinutes,v.minutes)??0)-green);const red=Math.max(0,100-green-amber);const prioritized=[...rows].sort((a,z)=>z.missingProjectedHours-a.missingProjectedHours||z.missingConfirmedHours-a.missingConfirmedHours);const problems=rows.filter(g=>g.peakProjected>0);return <button type="button" key={b} className="w-full text-left rounded-xl border border-slate-200 dark:border-slate-700 p-3 transition-all duration-150 hover:-translate-y-0.5 hover:border-blue-400 hover:shadow-md focus:ring-2 focus:ring-blue-500/40 focus:outline-none cursor-pointer" title={`${b} · ${fmt(green)}% confirmado, ${fmt(amber)}% depende de validar, ${fmt(red)}% no alcanza mínimo previsto`} onClick={()=>prioritized[0]&&selectGroup(prioritized[0])}><div className="flex justify-between gap-2 text-xs"><b>{b}</b><span className="text-slate-500">{problems.length}/{rows.length} áreas en déficit previsto</span></div><div className="mt-2 flex h-3 rounded-full overflow-hidden bg-slate-100 dark:bg-slate-800"><div className="bg-emerald-500 transition-all duration-500 ease-out" style={{width:`${green}%`}}/><div className="bg-amber-400 transition-all duration-500 ease-out" style={{width:`${amber}%`}}/><div className="bg-rose-500 transition-all duration-500 ease-out" style={{width:`${red}%`}}/></div><div className="mt-1 flex gap-2 flex-wrap text-[10px] tabular-nums"><span className="text-emerald-700 dark:text-emerald-400">{fmt(green)}% confirmado</span><span className="text-amber-700 dark:text-amber-400">{fmt(amber)}% por validar</span><span className="text-rose-700 dark:text-rose-400">{fmt(red)}% déficit previsto</span></div></button>})}</div>
        <p className="text-[11px] text-slate-500">Porcentaje del tiempo operativo de cada área, ponderado por duración de los intervalos.</p>
      </div>
      <div className="rounded-xl border border-slate-200 dark:border-slate-700 p-3.5 space-y-3">
        <div className="flex flex-wrap justify-between gap-2"><div><h3 className="font-bold text-sm flex items-center gap-2"><ChartNoAxesColumn size={16}/> Áreas que más refuerzo necesitan</h3><p className="text-xs text-slate-500">Horas-persona faltantes, ordenadas por déficit previsto. Selecciona una barra.</p></div><div className="flex items-center flex-wrap gap-3 text-[10px] text-slate-500"><span><i className="inline-block w-2 h-2 rounded-sm bg-rose-500 mr-1"/> Faltante previsto</span><span><i className="inline-block w-2 h-2 rounded-sm bg-amber-400 mr-1"/> Depende de confirmar</span></div></div>
        {risk.length===0?<p className="text-sm text-emerald-600 dark:text-emerald-400 p-2">Todos los mínimos del período están cubiertos por horarios confirmados.</p>:risk.slice(0,7).map(g=><button type="button" key={g.key} onClick={()=>selectGroup(g)} className="w-full text-left rounded-md px-1 py-1 hover:bg-slate-50 dark:hover:bg-slate-800/50 focus:outline-none focus:ring-2 focus:ring-blue-500/40" title={`${g.local} · ${g.area}\nFaltan ${fmt(g.missingProjectedHours)} h-persona previstas; ${fmt(g.missingConfirmedHours)} h sin confirmar\nPico: ${g.peakProjected} faltantes previstos`}><div className="flex flex-wrap justify-between gap-1 text-xs"><span className="font-semibold">{g.local} · {g.area}</span><span className="text-slate-500 tabular-nums">{fmt(g.missingProjectedHours)} h · pico {g.peakProjected}</span></div><div className="mt-1.5 h-3 flex overflow-hidden rounded-full bg-slate-100 dark:bg-slate-800"><div className="h-full bg-rose-500" style={{width:`${100*g.missingProjectedHours/maxHours}%`}}/><div className="h-full bg-amber-400" style={{width:`${100*g.conditionalHours/maxHours}%`}}/></div></button>)}
      </div>
      {!onNavigate&&<div className="space-y-2"><div className="flex items-center flex-wrap justify-between gap-2"><h3 className="font-bold text-sm">Mapa de calor · {activeDay?'por hora':'por día'}</h3><div className="flex gap-2 flex-wrap text-[10px]">{(['danger','warning','success','closed'] as CoverageLevel[]).map(l=><span key={l} className={'rounded-md px-1.5 py-0.5 border '+levelClasses[l]}>{levelLabels[l]}</span>)}</div></div><p className="text-xs text-slate-500">El número es el mayor faltante simultáneo del intervalo; no se suman trabajadores a lo largo de la jornada. Pasa el cursor o pulsa una celda.</p>
        <p className="text-[11px] text-blue-500 sm:hidden">← Deslizá horizontalmente para ver todos los días →</p>
        <div className="overflow-auto rounded-xl border border-slate-200 dark:border-slate-700 max-h-[520px]"><table className="w-full border-separate border-spacing-0 text-xs"><thead className="sticky top-0 z-20"><tr><th className="sticky left-0 z-30 min-w-[170px] bg-slate-100 dark:bg-[#151b2b] p-2 text-left">Sucursal / área</th>{columns.map(c=><th key={c.label} className="min-w-[62px] text-center p-2 bg-slate-100 dark:bg-[#151b2b] whitespace-nowrap">{c.label}</th>)}</tr></thead><tbody>{branches.map(b=><React.Fragment key={b}><tr><th colSpan={columns.length+1} className="text-left p-2 text-xs bg-slate-100 dark:bg-slate-800/80 font-bold">{b} <span className="font-normal text-slate-500">· {groups.find(g=>g.local===b)?.razon_social}</span></th></tr>{groups.filter(g=>g.local===b).sort((a,z)=>a.area.localeCompare(z.area,'es')).map(g=><tr key={g.key}><th className="sticky left-0 z-10 bg-white dark:bg-[#111623] text-left font-medium p-2 border-t border-slate-100 dark:border-slate-800">{g.area}</th>{columns.map(c=>{const daySlots=clipCoverage(g.rows.filter(r=>r.fecha===c.day),c.start,c.end);const v=summarizeCoverage(daySlots);const w=v.worst;const richTip=<div className="space-y-1.5"><div className="flex items-center justify-between gap-2"><span className="font-bold text-white">{g.local} · {g.area}</span><Badge variant={v.level==='danger'?'danger':v.level==='warning'?'warning':v.level==='success'?'success':'outline'}>{levelLabels[v.level]}</Badge></div>{w?<>
          <div className="text-[11px] text-blue-300 font-semibold">{dateShort(w.fecha)} · {hour(w.inicio)}–{hour(w.fin)} · {fmt(v.missingProjectedHours)} h-persona faltantes</div>
          <div className="grid grid-cols-3 gap-1 rounded-lg bg-slate-900/80 p-1.5 text-center text-[10px]">
            <div><div className="text-slate-400">Mínimo</div><div className="font-bold text-white">{w.minimo}</div></div>
            <div><div className="text-slate-400">Confirm.</div><div className="font-bold text-emerald-400">{w.confirmados}</div></div>
            <div><div className="text-slate-400">Previstos</div><div className="font-bold text-amber-300">{w.proyectados}</div></div>
          </div>
          <div className="text-[11px] text-slate-300"><b>Confirmados:</b> {w.nombres.join(', ')||'ninguno'}</div>
          {w.simulados.length>0&&<div className="text-[11px] text-amber-300"><b>Simulados:</b> {w.simulados.join(', ')}</div>}
          <div className="pt-1 text-[10px] text-slate-400 border-t border-slate-700/70">Pulsa la celda para abrir el detalle completo</div>
        </>:<div className="text-[11px] text-slate-400">Fuera de horario operativo / sin mínimo requerido.</div>}</div>;return <td key={c.label} className="p-1"><RichTooltip content={richTip}><button type="button" disabled={!v.minutes} className={'w-full min-w-[44px] rounded-md border py-2 text-center font-semibold tabular-nums transition-transform duration-150 hover:scale-[1.04] focus:outline-none focus:ring-2 focus:ring-blue-500 cursor-pointer '+levelClasses[v.level]} aria-label={`${g.local} ${g.area} ${c.label}: ${levelLabels[v.level]}`} onClick={()=>setDetail({key:g.key,day:c.day,start:c.start,end:c.end})}>{cellValue(v)}</button></RichTooltip></td>})}</tr>)}</React.Fragment>)}</tbody></table></div></div>}
      {selected&&detail&&<div className="rounded-xl border border-blue-300 dark:border-blue-500/40 p-3.5 space-y-3" aria-live="polite"><div className="flex justify-between items-center gap-2"><div><h3 className="font-bold text-sm">{selected.local} · {selected.area}</h3><p className="text-xs text-slate-500">{detail.day?dateShort(detail.day):activeDay?dateShort(activeDay):'Semana completa'} {detail.start!==undefined&&detail.end!==undefined&&detail.end-detail.start<1440?`· ${hour(detail.start)}–${hour(detail.end)}`:''} · {fmt(selectedSummary.missingProjectedHours)} h-persona faltantes previstas</p></div><Button size="sm" variant="outline" onClick={()=>setDetail(null)}>Cerrar</Button></div>
      <div className="max-h-80 overflow-auto"><table className="w-full text-xs text-left"><thead className="sticky top-0 bg-slate-100 dark:bg-[#151b2b]"><tr><th className="p-2">Día / hora</th><th className="p-2">Mínimo</th><th className="p-2">Confirmados / previstos</th><th className="p-2">Faltan previstos</th><th className="p-2">Personal / acción</th></tr></thead><tbody>{mergeCoverage(selectedRows).map((r,i)=><tr key={i} className="border-t border-slate-100 dark:border-slate-800 align-top"><td className="p-2 whitespace-nowrap">{dateShort(r.fecha)} · {hour(r.inicio)}–{hour(r.fin)}</td><td className="p-2">{r.minimo}</td><td className="p-2"><Badge variant={coverageStatus(r)}>{r.confirmados} / {r.proyectados}</Badge></td><td className="p-2 font-semibold">{r.deficit_proyectado}</td><td className="p-2 min-w-[180px]"><div>{r.nombres.length?'Confirmados: '+r.nombres.join(', '):'Sin personal confirmado'}</div>{!!r.nombres_extra?.length&&<div className="text-emerald-600 dark:text-emerald-400">Extras aprobadas: {r.nombres_extra.join(', ')}</div>}{r.simulados.length>0&&<div className="text-amber-600 dark:text-amber-400">Por confirmar: {r.simulados.join(', ')}</div>}{r.ausentes.length>0&&<div className="text-slate-500">No disponibles ese día: {r.ausentes.join(', ')}</div>}{r.deficit_proyectado>0&&<div className="text-rose-600 dark:text-rose-400">Revisar refuerzo de {r.deficit_proyectado} en {r.area}.</div>}
        {r.deficit_proyectado>0&&onSuggestExtra&&<div className="mt-1 space-y-1">{(()=>{
          const candidates=(plan.shifts||[]).filter(s=>s.fecha===r.fecha&&s.local===r.local&&s.area===r.area&&s.tipo==='laboral'&&s.confirmado&&s.identificado&&!s.ausencia&&!s.conflicto_operativo&&s.intervalos.length>0&&![...s.intervalos,...(s.intervalos_extra_aprobados||[])].some(([a,b])=>a<r.fin&&b>r.inicio));
          return candidates.length?<><p className="text-slate-500">Candidatos para validar (no aprobados):</p>{candidates.map(s=><button type="button" key={s.employee_id} className="block text-left text-blue-500 underline" onClick={()=>onSuggestExtra(s,r.inicio,r.fin)}>{s.nombre} · {hour(r.inicio)}–{hour(r.fin)} · revisar extra</button>)}</>:<p className="text-slate-500">Sin candidatos confirmados libres en esta área y franja.</p>
        })()}</div>}{r.deficit_proyectado===0&&r.deficit_confirmado>0&&<div className="text-amber-600 dark:text-amber-400">Confirmar turnos antes de contar cobertura.</div>}</td></tr>)}</tbody></table></div>{onNavigate&&<Button size="sm" variant="outline" onClick={onNavigate}>Revisar en planificador <ArrowRight size={14}/></Button>}</div>}
      </>}
      {pending.length>0&&<div><button className="text-sm text-blue-600 dark:text-blue-400 font-semibold flex items-center gap-1" onClick={()=>setExpanded(!expanded)}><Users size={16}/> {expanded?'Ocultar':'Ver'} datos por validar ({pending.length} personas / puestos)</button>{expanded&&<div className="mt-2 max-h-64 overflow-auto space-y-1">{pending.map(([id,x])=><div key={id} className="text-xs flex flex-wrap gap-2 items-center bg-slate-50 dark:bg-slate-800 rounded p-2"><b>{x.nombre}</b><span>{x.local} · {x.area}</span><Badge variant="warning">{[...x.motivos].join(' · ')} ({x.dias.size} días)</Badge></div>)}</div>}</div>}
      {transfers.length>0&&<div><h3 className="font-bold text-sm flex items-center gap-1"><AlertTriangle size={16} className="text-amber-500"/> Traslados registrados</h3>{transfers.map(t=><p className="text-xs py-1" key={t.employee_id+t.fecha}><b>{t.nombre}</b> · {t.fecha} · {t.origen} → {t.local} · {t.area}</p>)}</div>}
    </>}
  </Card>
}
