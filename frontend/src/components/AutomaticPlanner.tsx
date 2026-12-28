import React, {useEffect,useMemo,useState,useRef} from 'react';
import {AlertTriangle,CalendarDays,ChevronLeft,ChevronRight,Download,Play,CheckCircle2,SlidersHorizontal} from 'lucide-react';
import {toast} from 'sonner';
import {api} from '../lib/api';
import type {AutoPlannerConfig,AutoPlannerInput,AutoPlannerResult,PlanShift,DailyCoverage,DayConfig,DayMode,OfficialHoliday} from '../types/planner';
import type {GlobalFilters} from '../types/rrhh';
import {Badge,Button,Card,Drawer,Input,Select} from './ui/primitives';
import {hour,mondayISO} from './PlannerCoverage';

const DEFAULT_DAY:DayConfig={mode:'normal',desde:'07:30',hasta:'13:30',nota:''};
const dayLabel=(d:DayConfig)=>d.mode==='cerrado'?'Cerrado':d.mode==='medio_dia'?'Horario especial '+d.desde+'–'+d.hasta:d.mode==='alta_demanda'?'Alta demanda':'Horario habitual';
const eventLabel=(e:OfficialHoliday)=>e.tipo==='feriado'?'Feriado nacional':e.tipo==='turistico'?'No laborable turístico':'Día no laborable';
const validTime=(v:string)=>/^([01]\d|2[0-3]):[0-5]\d$/.test(v)||v==='24:00';
const DAYS=['Lun','Mar','Mié','Jue','Vie','Sáb','Dom'];
const hours=(n:number)=>(n/60).toLocaleString('es-AR',{maximumFractionDigits:1});
const hoursPerson=(n:number)=>hours(n)+' h-persona';
const totals=(rows:DailyCoverage[])=>{
  const required=rows.reduce((n,r)=>n+r.requerido_minutos,0);
  const deficit=rows.reduce((n,r)=>n+r.deficit_minutos,0);
  const minutes=rows.reduce((n,r)=>n+r.minutos_franja,0);
  const complete=rows.reduce((n,r)=>n+r.minutos_franja_completa,0);
  return {required,deficit,pct:minutes?100*complete/minutes:null};
};

export function AutomaticPlanner({start,onStart,filters,branches,onApplied}:{
  start:string;onStart:(v:string)=>void;filters:GlobalFilters;
  branches:Record<string,{razon_social:string}>;onApplied:()=>void;
}){
  const choices=Object.entries(branches).filter(([b,r])=>(filters.local==='Todas'||filters.local===b)&&(filters.razon_social==='Todas'||r.razon_social===filters.razon_social));
  const [local,setLocal]=useState(filters.local==='Todas'?(choices[0]?.[0]||''):filters.local);
  const [cfg,setCfg]=useState<AutoPlannerConfig|null>(null);
  const [minima,setMinima]=useState<Record<string,number[]>>({});
  const [expanded,setExpanded]=useState(false);
  const [rosterIds,setRosterIds]=useState<string[]>([]);
  const [rosterReason,setRosterReason]=useState('');
  const reviewRoster=async(action:'confirmar'|'excluir'|'restablecer')=>{
    if(!cfg||!rosterIds.length||!rosterReason.trim())return;
    setBusy(true);setError('');
    try{
      await api.reviewPlannerRoster({local,employee_ids:rosterIds,action,motivo:rosterReason.trim(),fingerprints:Object.fromEntries((cfg.roster||[]).filter(r=>rosterIds.includes(r.employee_id)).map(r=>[r.employee_id,r.fingerprint]))});
      toast.success('Padrón operativo actualizado.');setRosterIds([]);setRosterReason('');
      // Re-read the roster without discarding unsaved day/minimum edits.
      setCfg(await api.getAutoPlannerConfig(start,local));invalidate();onApplied();
    }catch(e:any){setError(e.message);}
    finally{setBusy(false);}
  };
  const [includePending,setIncludePending]=useState(true);
  const [result,setResult]=useState<AutoPlannerResult|null>(null);
  const [review,setReview]=useState(false);
  const [confirm,setConfirm]=useState(false);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');
  const [revision,setRevision]=useState(0);
  const [focus,setFocus]=useState('');
  const [dayConfigs,setDayConfigs]=useState<Record<string,DayConfig>>({});
  const [editingDay,setEditingDay]=useState<{fecha:string;index:number}|null>(null);
  const [dayDraft,setDayDraft]=useState<DayConfig>(DEFAULT_DAY);
  const generation=useRef(0);
  const openDay=(fecha:string,index:number)=>{
    const previous=dayConfigs[fecha]||DEFAULT_DAY;
    setDayDraft({...DEFAULT_DAY,...previous,desde:previous.desde||DEFAULT_DAY.desde,hasta:previous.hasta||DEFAULT_DAY.hasta});
    setEditingDay({fecha,index});
  };
  const applyDayModal=(fecha:string,idx:number,nextCfg:DayConfig)=>{
    if(!cfg||fecha<cfg.hoy)return;
    if(nextCfg.mode==='medio_dia'&&(!validTime(nextCfg.desde)||!validTime(nextCfg.hasta)||nextCfg.desde>=nextCfg.hasta)){
      toast.error('La apertura debe ser anterior al cierre.');return;
    }
    const oldMode=dayConfigs[fecha]?.mode||'normal';
    setDayConfigs(old=>({...old,[fecha]:nextCfg.mode==='medio_dia'?nextCfg:{...nextCfg,desde:'',hasta:''}}));
    invalidate();
    if(oldMode!==nextCfg.mode){
      setMinima(old=>Object.fromEntries(Object.entries(old).map(([area,vals])=>{
        const base=cfg.habituales[area]?.[idx]??vals[idx]??0;
        const next=nextCfg.mode==='cerrado'?0:nextCfg.mode==='alta_demanda'&&base>0?Math.min(100,base+1):base;
        return [area,vals.map((v,i)=>i===idx?next:v)];
      })));
    }
    setEditingDay(null);
    toast.success('Configuración del día actualizada en el borrador.');
  };
  const invalidate=()=>{generation.current++;setResult(null);setReview(false);setConfirm(false);setFocus('');};
  useEffect(()=>{
    if(filters.local!=='Todas')setLocal(filters.local);
    else if(!local||!choices.some(([b])=>b===local))setLocal(choices[0]?.[0]||'');
  },[filters.local,filters.razon_social,branches]);
  useEffect(()=>{
    invalidate();setCfg(null);setRosterIds([]);setRosterReason('');setError('');setMinima({});setDayConfigs({});setEditingDay(null);
    if(!local)return;
    let live=true;
    api.getAutoPlannerConfig(start,local).then(r=>{if(live){setCfg(r);setMinima(r.minimos);setDayConfigs(r.day_configs||{});}}).catch(e=>{if(live)setError(e.message);});
    return()=>{live=false;};
  },[start,local,revision]);
  const input:AutoPlannerInput={start,local,minimos:minima,incluir_pendientes:includePending,day_configs:dayConfigs};
  const edit=(area:string,index:number,value:string)=>{
    const n=Number(value);
    if(!Number.isInteger(n)||n<0||n>100)return;
    invalidate();
    if(!cfg)return;
    setMinima(old=>({...old,[area]:old[area].map((v,i)=>{
      const d=cfg.dates[i];if(d<cfg.hoy||dayConfigs[d]?.mode==='cerrado')return v;
      return index<0||i===index?n:v;
    })}));
  };
  const move=(delta:number)=>{const d=new Date(start+'T12:00:00Z');d.setUTCDate(d.getUTCDate()+delta);onStart(d.toISOString().slice(0,10));};
  const generate=async()=>{
    setBusy(true);setError('');invalidate();const id=generation.current;
    try{
      const p=await api.previewAutoPlanner(input);
      if(id===generation.current){setResult(p);toast.success('Propuesta generada sin guardar cambios.');}
    }catch(e:any){if(id===generation.current)setError(e.message);}
    finally{setBusy(false);}
  };
  const save=async(solo=false)=>{
    if(!result)return;
    setBusy(true);setError('');
    try{
      const r=await api.applyAutoPlanner({...input,token:result.token,confirmar:solo?false:confirm,revisar_riesgos:review,solo_configuracion:solo});
      toast.success(solo?'Días y mínimos guardados sin modificar asignaciones.':`${r.cantidad} turnos, días y mínimos guardados${confirm?' y confirmados':' como propuesta'}.`);
      setRevision(v=>v+1);onApplied();
    }catch(e:any){setError(e.message);toast.error('No se pudo aplicar la propuesta.');}
    finally{setBusy(false);}
  };
  const pdf=async()=>{
    if(!result)return;setBusy(true);
    try{await api.downloadAutoPlannerPdf({...input,token:result.token});}catch(e:any){toast.error(e.message);}
    finally{setBusy(false);}
  };
  const before=result?totals(result.antes):null, after=result?totals(result.despues):null;
  const risks=!!result&&(result.advertencias.length>0||(after?.deficit??0)>0);
  const rows=useMemo(()=>{
    const m=new Map<string,{name:string;area:string;cells:Map<string,PlanShift>}>();
    for(const s of result?.plan.shifts||[]){
      if(!m.has(s.employee_id))m.set(s.employee_id,{name:s.nombre,area:s.area,cells:new Map()});
      m.get(s.employee_id)!.cells.set(s.fecha,s);
    }
    return [...m.entries()].sort(([,a],[,b])=>a.area.localeCompare(b.area)||a.name.localeCompare(b.name));
  },[result]);
  const critical=result?.despues.filter(d=>d.deficit_minutos>0)||[];
  const focusRow=critical.find(x=>x.area+'|'+x.fecha===focus);
  const dateLabel=(d:string)=>d.slice(8,10)+'/'+d.slice(5,7);
  const areaNames=cfg?.areas.filter(a=>expanded||minima[a]?.some(v=>v>0))||[];
  return <div className="space-y-4">
    <Card className="p-4 space-y-4">
      <div><h2 className="text-lg font-bold flex items-center gap-2"><CalendarDays size={19}/> Generar planificación semanal</h2><p className="text-xs text-slate-500">Elige la sucursal y los mínimos simultáneos por día y área. La propuesta abarca toda la sucursal y no se guarda hasta que la revises.</p></div>
      <div className="flex flex-wrap gap-2 items-center">
        <Select value={local} disabled={busy} className="w-52" onChange={e=>setLocal(e.target.value)}><option value="">Seleccionar sucursal</option>{choices.map(([b,r])=><option key={b} value={b}>{b} · {r.razon_social}</option>)}</Select>
        <Button size="sm" variant="outline" disabled={busy} onClick={()=>move(-7)}><ChevronLeft size={16}/></Button><Input type="date" className="w-40" value={start} disabled={busy} onChange={e=>e.target.value&&onStart(mondayISO(e.target.value))}/><Button size="sm" variant="outline" disabled={busy} onClick={()=>move(7)}><ChevronRight size={16}/></Button>
        {cfg&&<Badge variant="outline">{cfg.personal} trabajadores habilitados · {cfg.semanal_guardado?'Mínimos semanales guardados':'Mínimos habituales'}</Badge>}
      </div>
      {error&&<p className="text-sm text-rose-600 dark:text-rose-400">{error}</p>}
      {local&&!cfg&&!error&&<p className="text-sm text-slate-500">Cargando dotación...</p>}
      {cfg&&<>
        <details className="rounded-xl border border-slate-200 dark:border-slate-700 p-3 space-y-3" open={(cfg.roster||[]).some(r=>r.estado==='pendiente'||r.estado==='bloqueado')||undefined}>
          <summary className="cursor-pointer text-sm font-bold">Padrón operativo · {cfg.personal} habilitados · {(cfg.roster||[]).filter(r=>r.estado==='pendiente').length} por confirmar · {(cfg.roster||[]).filter(r=>r.estado==='bloqueado'||r.estado==='excluido').length} fuera de propuestas</summary>
          <p className="text-xs text-slate-500">Coteja los nombres e IDs con Cristian. Confirma solo trabajadores reales de esta sucursal. Excluir no elimina el legajo ni sus datos históricos; los registros bloqueados requieren corrección en Legajos Digitales.</p>
          <div className="flex gap-2"><Button size="sm" variant="outline" disabled={busy} onClick={()=>setRosterIds((cfg.roster||[]).filter(r=>r.estado==='pendiente').map(r=>r.employee_id))}>Seleccionar por confirmar</Button><Button size="sm" variant="outline" disabled={busy} onClick={()=>setRosterIds([])}>Limpiar selección</Button></div>
          <div className="overflow-auto max-h-72"><table className="w-full text-xs"><thead className="sticky top-0 bg-white dark:bg-slate-900"><tr><th className="p-2"></th><th className="p-2 text-left">Trabajador / ID</th><th className="p-2 text-left">Área</th><th className="p-2 text-left">Estado / motivo</th></tr></thead><tbody>{(cfg.roster||[]).map(r=><tr key={r.employee_id} className="border-t dark:border-slate-800"><td className="p-2"><input type="checkbox" aria-label={'Seleccionar '+r.nombre+' '+r.employee_id} checked={rosterIds.includes(r.employee_id)} disabled={busy||r.estado==='bloqueado'} onChange={e=>setRosterIds(old=>e.target.checked?[...old,r.employee_id]:old.filter(id=>id!==r.employee_id))}/></td><td className="p-2 font-semibold">{r.nombre}<div className="font-mono text-slate-500">{r.employee_id}</div></td><td className="p-2">{r.area}</td><td className="p-2"><Badge variant={r.estado==='habilitado'?'success':r.estado==='pendiente'?'warning':'danger'}>{r.estado==='habilitado'?'Habilitado':r.estado==='pendiente'?'Por confirmar':r.estado==='excluido'?'Excluido':'Bloqueado'}</Badge><div className="mt-1 text-slate-500">{r.motivo}</div></td></tr>)}</tbody></table></div>
          <div className="flex flex-wrap items-end gap-2"><label className="text-xs flex-1 min-w-48">Motivo de revisión<Input value={rosterReason} maxLength={500} onChange={e=>setRosterReason(e.target.value)} placeholder="Ej. Padrón cotejado con Cristian" /></label><Button size="sm" disabled={busy||!rosterIds.length||!rosterReason.trim()} onClick={()=>reviewRoster('confirmar')}>Confirmar seleccionados</Button><Button size="sm" variant="outline" disabled={busy||!rosterIds.length||!rosterReason.trim()} onClick={()=>reviewRoster('excluir')}>Excluir seleccionados</Button><Button size="sm" variant="outline" disabled={busy||!rosterIds.length||!rosterReason.trim()} onClick={()=>reviewRoster('restablecer')}>Restablecer decisión</Button></div>
        </details>
        <div className="space-y-3 rounded-xl border border-slate-200/80 bg-slate-50/70 p-3.5 dark:border-slate-800 dark:bg-slate-900/50">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div><h3 className="text-sm font-bold">1. Operación por día y feriados</h3><p className="text-xs text-slate-500">Configura cada fecha de forma independiente. Un feriado oficial no cierra automáticamente la sucursal.</p></div>
            <a className="text-xs text-blue-500 underline" href={cfg.feriados_fuente||'https://www.argentina.gob.ar/feriados'} target="_blank" rel="noreferrer">Calendario oficial Argentina</a>
          </div>
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-4 lg:grid-cols-7">
            {cfg.dates.map((d,i)=>{
              const dc=dayConfigs[d]||DEFAULT_DAY,events=cfg.feriados?.[d]||[];
              const badgeCls=dc.mode==='cerrado'?'border-rose-500/40 bg-rose-500/10':dc.mode==='medio_dia'?'border-amber-500/40 bg-amber-500/10':dc.mode==='alta_demanda'?'border-orange-500/40 bg-orange-500/10':events.length?'border-violet-500/40 bg-violet-500/10':'border-slate-200 dark:border-slate-800';
              return <button key={d} type="button" disabled={busy||d<cfg.hoy} onClick={()=>openDay(d,i)} className={'rounded-xl border p-2.5 text-left min-h-[98px] disabled:opacity-60 '+badgeCls}>
                <div className="flex justify-between items-center gap-1"><span className="text-xs font-bold">{DAYS[i]} {dateLabel(d)}</span><SlidersHorizontal size={14}/></div>
                {events.map((event,j)=><div key={j} title={event.nombre} className="mt-1 text-[11px] font-semibold text-violet-600 dark:text-violet-300">{eventLabel(event)} · {event.nombre}{event.traslado_pendiente?' (traslado por verificar)':''}</div>)}
                <p className="mt-1 text-xs font-semibold">{dayLabel(dc)}</p>
                {events.length>0&&!dayConfigs[d]&&<p className="text-[10px] text-amber-600 dark:text-amber-300">Revisar apertura</p>}
                {dc.nota&&<div className="mt-0.5 text-[10px] truncate" title={dc.nota}>{dc.nota}</div>}
              </button>;
            })}
          </div>
          <p className="text-[11px] text-slate-500">Feriados nacionales y días no laborables generales según normativa revisada al {cfg.feriados_revisados_hasta||'2026-12-27'}. No se inventan futuros días puente ni cierres privados. Los cambios de este borrador se guardan con la propuesta.</p>
        </div>
        <Drawer open={Boolean(editingDay)} onClose={()=>setEditingDay(null)} title={editingDay?'Configurar '+DAYS[editingDay.index]+' '+dateLabel(editingDay.fecha):'Configurar día'} subtitle="La modalidad operativa se aplica solo a esta sucursal y fecha.">
          {editingDay&&<div className="space-y-4">
            {(cfg.feriados?.[editingDay.fecha]||[]).map((event,i)=><div key={i} className="rounded-lg p-3 bg-violet-500/10 text-sm"><b>{eventLabel(event)} · {event.nombre}</b>{event.traslado_pendiente&&<p className="text-xs">Fecha nominal: pendiente de verificar resolución de traslado.</p>}<div><a href={event.fuente} target="_blank" rel="noreferrer" className="text-xs text-blue-500 underline">Fuente normativa</a></div></div>)}
            <div className="grid gap-2 sm:grid-cols-2">
              {([['normal','Horario habitual','Abre según reglas vigentes'],['cerrado','Sucursal cerrada','Cero cobertura y sin jornada operativa'],['medio_dia','Horario especial','Apertura y cierre reducidos'],['alta_demanda','Alta demanda','Refuerzo de +1 en mínimos activos, editable']] as [DayMode,string,string][]).map(([m,title,sub])=><button key={m} type="button" onClick={()=>setDayDraft(v=>({...v,mode:m}))} className={'rounded-xl border p-3 text-left '+(dayDraft.mode===m?'border-blue-500 bg-blue-500/10':'border-slate-200 dark:border-slate-800')}><div className="text-sm font-bold">{title}</div><div className="text-xs text-slate-500">{sub}</div></button>)}
            </div>
            {dayDraft.mode==='medio_dia'&&<div className="grid grid-cols-2 gap-3"><label className="text-sm">Apertura<Input type="time" value={dayDraft.desde} onChange={e=>setDayDraft(v=>({...v,desde:e.target.value}))}/></label><label className="text-sm">Cierre<Input type="time" value={dayDraft.hasta} onChange={e=>setDayDraft(v=>({...v,hasta:e.target.value}))}/></label><p className="col-span-2 text-xs text-slate-500">Se aplica dentro del horario habitual de cada área; no extiende jornadas.</p></div>}
            <label className="text-sm">Nota / motivo<Input maxLength={500} value={dayDraft.nota} onChange={e=>setDayDraft(v=>({...v,nota:e.target.value}))} placeholder="Ej. Víspera de Año Nuevo"/></label>
            <div className="flex justify-end gap-2"><Button variant="outline" onClick={()=>setEditingDay(null)}>Cancelar</Button><Button onClick={()=>applyDayModal(editingDay.fecha,editingDay.index,dayDraft)}>Aplicar al día</Button></div>
          </div>}
        </Drawer>

        <div className="flex items-center justify-between flex-wrap gap-2"><h3 className="text-sm font-bold">2. Personal mínimo requerido por franja operativa</h3><div className="flex flex-wrap gap-2"><Button size="sm" variant="outline" disabled={busy} onClick={()=>{invalidate();setMinima(old=>Object.fromEntries(Object.entries(cfg.habituales).map(([area,vals])=>[area,vals.map((v,i)=>cfg.dates[i]<cfg.hoy?(old[area]?.[i]??v):dayConfigs[cfg.dates[i]]?.mode==='cerrado'?0:dayConfigs[cfg.dates[i]]?.mode==='alta_demanda'&&v>0?Math.min(100,v+1):v)])));}}>Usar mínimos habituales</Button><Button size="sm" variant="outline" onClick={()=>setExpanded(v=>!v)}>{expanded?'Mostrar áreas con mínimos':'Agregar / ver otras áreas'}</Button></div></div>
        <div className="overflow-x-auto"><table className="w-full text-xs min-w-[680px]">
          <thead><tr className="text-slate-500 border-b dark:border-slate-700"><th className="text-left p-2">Área / puesto</th><th className="p-2">Toda semana</th>{cfg.dates.map((d,i)=><th key={d} className="p-2">{DAYS[i]} {dateLabel(d)}</th>)}</tr></thead>
          <tbody>{areaNames.map(a=><tr key={a} className="border-b border-slate-100 dark:border-slate-800"><td className="p-2 font-medium">{a}</td><td className="p-1 text-center"><Input aria-label={a+' toda semana'} type="number" min="0" max="100" disabled={busy} className="w-16 mx-auto text-center" value={minima[a]?.every(n=>n===minima[a][0])?String(minima[a][0]):''} placeholder="Var." onChange={e=>{if(e.target.value!=='')edit(a,-1,e.target.value);}}/></td>{cfg.dates.map((d,i)=><td className="p-1 text-center" key={d}><Input aria-label={a+' '+d} type="number" min="0" max="100" disabled={busy||d<cfg.hoy||dayConfigs[d]?.mode==='cerrado'} className="w-14 mx-auto text-center" value={String(minima[a]?.[i]??0)} onChange={e=>edit(a,i,e.target.value)}/></td>)}</tr>)}</tbody>
        </table></div>
        <p className="text-xs text-slate-500">Cada persona cubre una única área o puesto. Si defines un mínimo para Cortadores y otro para Carnicería, los cortadores no se cuentan dos veces. Un cero significa que no se exige cobertura.</p>
        <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={includePending} disabled={busy} onChange={e=>{setIncludePending(e.target.checked);invalidate();}}/> Reservar disponibilidad para vacaciones y licencias pendientes</label>
        {!includePending&&<p className="text-xs text-amber-500">Escenario de simulación: no se podrán guardar turnos que crucen solicitudes pendientes.</p>}
        <div className="flex justify-end"><Button disabled={busy} onClick={generate}><Play size={16}/> {busy?'Procesando...':'Generar propuesta'}</Button></div>
      </>}
    </Card>
    {result&&before&&after&&<>
      <Card className="p-4 space-y-3">
        <div className="flex justify-between items-center flex-wrap gap-2"><h3 className="font-bold">Resultado · {result.local} · {result.start}</h3><Badge variant="warning">Propuesta, no confirmada</Badge><Button size="sm" variant="outline" disabled={busy} onClick={pdf}><Download size={15}/> PDF de propuesta</Button></div>
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">{[
          [before.pct===null?'—':before.pct.toFixed(1)+'%','Cobertura previa proyectada'],
          [after.pct===null?'—':after.pct.toFixed(1)+'%','Cobertura propuesta'],
          [hoursPerson(after.deficit),'Déficit restante'],
          [String(result.cantidad_propuestas),'Celdas propuestas'],
        ].map(([value,label])=><div className="border border-slate-200 dark:border-slate-700 rounded-xl p-3" key={label}><div className="font-mono font-bold text-xl">{value}</div><p className="text-xs text-slate-500">{label}</p></div>)}</div>
        <p className="text-xs text-slate-500">Límites de propuesta: {result.limites.diario_horas} h/día, {result.limites.semanal_horas} h/semana, {result.limites.descanso_horas} h entre turnos, máximo {result.limites.max_dias} días de trabajo. Los horarios anteriores confirmados y las fechas pasadas no se alteran. La cobertura corresponde a franjas que cumplen completamente el mínimo. El déficit se mide en horas-persona. Los mínimos se miden dentro de los horarios operativos de cada área.</p>
        {after.deficit>before.deficit&&<p className="text-xs text-amber-600"><AlertTriangle className="inline" size={14}/> La referencia anterior podía contar turnos simulados incompatibles con los límites. El resultado muestra el déficit sin forzar esos horarios.</p>}
      </Card>
      <Card className="overflow-hidden">
        <div className="p-4 flex items-center gap-2 flex-wrap"><h3 className="font-bold">Calendario por trabajador</h3><Badge variant="success">Confirmado</Badge><Badge variant="primary">Propuesto</Badge><Badge variant="warning">Vacaciones / licencia</Badge><Badge variant="danger">Ausencia / sin asignar</Badge></div>
        <div className="overflow-auto max-h-[64vh]"><table className="min-w-[1010px] w-full text-xs border-collapse">
          <thead className="sticky top-0 z-10 bg-slate-100 dark:bg-slate-900"><tr><th className="text-left p-3 sticky left-0 bg-slate-100 dark:bg-slate-900">Trabajador / área</th>{result.plan.dates.map((d,i)=><th key={d} className="p-2 border-l dark:border-slate-700">{DAYS[i]} {dateLabel(d)}{result.plan.calendario_dias?.[d]?.feriados.map((e,j)=><div key={j} className="font-normal text-violet-500 text-[10px]">{eventLabel(e)} · {e.nombre}</div>)}{result.plan.calendario_dias?.[d]?.sucursales[result.local]?.mode==='cerrado'&&<div className="text-rose-500 text-[10px]">Sucursal cerrada</div>}</th>)}<th className="p-2">Horas totales</th></tr></thead>
          <tbody>{rows.map(([id,r])=>{
            const minutes=[...r.cells.values()].filter(s=>s.tipo==='laboral'&&!s.ausencia).reduce((n,s)=>n+[...s.intervalos,...(s.intervalos_extra_aprobados||[])].reduce((t,[a,b])=>t+b-a,0),0);
            return <tr key={id} className="border-t border-slate-200 dark:border-slate-800"><td className="p-2 font-semibold min-w-[180px] sticky left-0 bg-white dark:bg-[#111623]"><div>{r.name}</div><span className="text-slate-500 font-normal">{r.area}</span></td>{result.plan.dates.map(d=>{
              const s=r.cells.get(d);
              if(!s)return <td key={d} className="p-2">—</td>;
              const color=s.conflicto_operativo?'bg-rose-500/15':s.dia_modo==='cerrado'&&s.tipo==='descanso'?'bg-violet-500/10':s.solicitud_pendiente?'bg-amber-500/15':s.ausencia||s.tipo==='ausencia'||s.tipo==='pendiente'?'bg-rose-500/10':s.tipo==='vacaciones'||s.tipo==='licencia'?'bg-amber-500/10':s.tipo==='descanso'?'bg-slate-500/10':s.confirmado?'bg-emerald-500/10':'bg-blue-500/10';
              const label=s.conflicto_operativo?'Revisar turno / apertura':s.dia_modo==='cerrado'&&s.tipo==='descanso'?'Sucursal cerrada':s.solicitud_pendiente?'Solicitud pendiente':s.ausencia?(s.ausencia+(s.tipo==='laboral'?' · parcial pendiente':'')):s.tipo==='vacaciones'||s.tipo==='licencia'?(s.vacacion||'Licencia'):s.local!==result.local?'Traslado → '+s.local:s.turno;
              return <td key={d} className="p-1.5 align-top border-l border-slate-200 dark:border-slate-800 min-w-[112px]"><div className={'rounded-md p-2 '+color}>{label}{s.intervalos_extra_aprobados?.map(([a,b])=><div key={a} className="mt-1 text-[10px] font-semibold text-emerald-500">Extra aprobada {hour(a)}–{hour(b)}</div>)}{s.conflicto_operativo&&<p className="text-[10px] text-rose-500" title={s.conflicto_operativo}>{s.turno_original}</p>}{s.feriados?.length? <div className="text-violet-500 text-[10px]">{s.feriados.map(e=>eventLabel(e)).join(" · ")}</div>:null}<div className="mt-1 text-[10px] text-slate-500">{s.conflicto_operativo?'Pendiente de revisión':s.dia_modo==='cerrado'&&s.tipo==='descanso'?'Cierre operativo':s.auto_generado&&!s.confirmado?'Propuesto':s.confirmado?'Confirmado':s.tipo==='laboral'?'Sin validar':''}</div></div></td>;
            })}<td className="p-2 text-center font-mono">{hours(minutes)}</td></tr>;
          })}</tbody>
        </table></div>
      </Card>
      <Card className="p-4 space-y-3">
        <h3 className="font-bold">Déficits por área y día</h3>
        {critical.length===0?<p className="text-sm text-emerald-600 flex gap-2"><CheckCircle2 size={17}/> Sin déficit proyectado para los mínimos indicados.</p>:<div className="overflow-x-auto"><table className="w-full text-xs"><thead><tr className="text-slate-500"><th className="p-2 text-left">Área</th>{result.plan.dates.map(d=><th key={d} className="p-2">{dateLabel(d)}</th>)}</tr></thead><tbody>{[...new Set(result.despues.map(r=>r.area))].map(a=><tr key={a} className="border-t dark:border-slate-700"><td className="p-2 font-semibold">{a}</td>{result.plan.dates.map(d=>{const row=result.despues.find(r=>r.area===a&&r.fecha===d);return <td key={d} className="p-1 text-center">{!row?'—':row.pico_deficit>0?<Button size="sm" variant="outline" className="text-rose-600" onClick={()=>setFocus(a+'|'+d)}>{row.pico_deficit} faltan</Button>:<Badge variant="success">OK</Badge>}</td>;})}</tr>)}</tbody></table></div>}
        {focusRow&&<div className="rounded-xl bg-rose-500/10 p-3 text-xs"><b>{focusRow.area} · {focusRow.fecha} · {hoursPerson(focusRow.deficit_minutos)} faltantes</b>{focusRow.franjas_criticas.map((x,i)=><p className="mt-1" key={i}>{hour(x.inicio)}–{hour(x.fin)}: faltan {x.faltan} personas simultáneamente.</p>)}</div>}
        {!!result.advertencias.length&&<details className="rounded-lg border border-amber-400/50 p-3 text-xs"><summary className="font-semibold cursor-pointer text-amber-600">{result.advertencias.length} advertencias de disponibilidad y horarios conservados</summary><ul className="list-disc pl-4 mt-2 space-y-1">{result.advertencias.map(x=><li key={x}>{x}</li>)}</ul></details>}
      </Card>
      <Card className="p-4 space-y-3">
        <h3 className="font-bold">Guardar planificación</h3>
        <p className="text-xs text-slate-500">Se guardan los días y mínimos de esta sucursal y semana, y únicamente las celdas propuestas. Las solicitudes pendientes no se aprueban ni se modifican; el calendario operativo las seguirá tratando como pendientes.</p>
        {risks&&<label className="text-xs flex gap-2 items-center"><input type="checkbox" checked={review} onChange={e=>setReview(e.target.checked)}/> Revisé los déficits y advertencias de la propuesta.</label>}
        <label className="text-xs flex gap-2 items-center"><input type="checkbox" checked={confirm} onChange={e=>setConfirm(e.target.checked)}/> Confirmo que revisé la disponibilidad y autorizo los turnos propuestos como horarios confirmados.</label>
        <div className="flex flex-wrap items-center gap-2">
          <Button disabled={busy||(risks&&!review)} onClick={()=>save()}>{confirm?'Guardar y confirmar turnos':'Guardar como propuesta'}</Button>
          <Button variant="outline" disabled={busy||(risks&&!review)} onClick={()=>save(true)}>Guardar solo días y mínimos</Button>
          {Object.values(dayConfigs).some(d=>d.mode==='alta_demanda')&&<p className="text-xs text-slate-500">Si necesitas refuerzos extraordinarios, solicita la franja exacta en Horas extra. No se crean tickets automáticos sin horario.</p>}
        </div>
      </Card>
    </>}
  </div>;
}
