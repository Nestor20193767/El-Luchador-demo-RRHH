import React, {useEffect,useMemo,useState,useRef} from 'react';
import {AlertTriangle,CalendarDays,ChevronLeft,ChevronRight,Download,Play,CheckCircle2,Flame,Sparkles,Clock,SlidersHorizontal} from 'lucide-react';
import {toast} from 'sonner';
import {api} from '../lib/api';
import type {AutoPlannerConfig,AutoPlannerInput,AutoPlannerResult,PlanShift,DailyCoverage} from '../types/planner';
import type {GlobalFilters} from '../types/rrhh';
import {Badge,Button,Card,Drawer,Input,Select} from './ui/primitives';
import {hour,mondayISO} from './PlannerCoverage';

type DayMode = 'normal' | 'cerrado' | 'medio_dia' | 'alta_demanda';
type DayConfig = { mode: DayMode; desde: string; hasta: string; nota: string; generarTickets: boolean };
const DEFAULT_DAY: DayConfig = { mode: 'normal', desde: '07:30', hasta: '20:30', nota: '', generarTickets: false };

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
  const [includePending,setIncludePending]=useState(true);
  const [result,setResult]=useState<AutoPlannerResult|null>(null);
  const [review,setReview]=useState(false);
  const [confirm,setConfirm]=useState(false);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');
  const [revision,setRevision]=useState(0);
  const [focus,setFocus]=useState('');
  const [weekType,setWeekType]=useState<'normal'|'feriado'|'alta_demanda'>('normal');
  const [dayConfigs,setDayConfigs]=useState<Record<string,DayConfig>>({});
  const [editingDay,setEditingDay]=useState<{fecha:string;index:number}|null>(null);
  const [creatingTickets,setCreatingTickets]=useState(false);
  const generation=useRef(0);

  const applyWeekPreset=(preset:'normal'|'feriado'|'alta_demanda')=>{
    if(!cfg)return;
    setWeekType(preset);
    invalidate();
    if(preset==='normal'){
      setMinima(cfg.habituales);
      setDayConfigs({});
      toast.info('Semana configurada como Normal (mínimos habituales).');
    }else if(preset==='alta_demanda'){
      const boosted:Record<string,number[]>={};
      for(const [a,vals] of Object.entries(cfg.habituales)){
        boosted[a]=vals.map((v)=>v>0?Math.min(100,v+1):0);
      }
      setMinima(boosted);
      toast.info('Preset Alta Demanda aplicado (+1 persona en áreas activas). Haz clic en cualquier día para ajustar.');
    }else{
      toast.info('Modo Semana con Feriado: haz clic en el día feriado para marcarlo Cerrado o Medio día.');
    }
  };

  const applyDayModal=(fecha:string,idx:number,nextCfg:DayConfig)=>{
    setDayConfigs(old=>({...old,[fecha]:nextCfg}));
    invalidate();
    if(cfg){
      setMinima(old=>{
        const copy:Record<string,number[]>={};
        for(const [a,vals] of Object.entries(old)){
          const base=cfg.habituales[a]?.[idx]??vals[idx]??0;
          const nextVal=nextCfg.mode==='cerrado'?0:nextCfg.mode==='alta_demanda'?(base>0?base+1:0):base;
          copy[a]=vals.map((v,i)=>i===idx?nextVal:v);
        }
        return copy;
      });
    }
    setEditingDay(null);
    toast.success(`Día ${fecha} actualizado (${nextCfg.mode.replace('_',' ')}).`);
  };
  const invalidate=()=>{generation.current++;setResult(null);setReview(false);setConfirm(false);setFocus('');};
  useEffect(()=>{
    if(filters.local!=='Todas')setLocal(filters.local);
    else if(!local||!choices.some(([b])=>b===local))setLocal(choices[0]?.[0]||'');
  },[filters.local,filters.razon_social,branches]);
  useEffect(()=>{
    invalidate();setCfg(null);setError('');setMinima({});
    if(!local)return;
    let live=true;
    api.getAutoPlannerConfig(start,local).then(r=>{if(live){setCfg(r);setMinima(r.minimos);}}).catch(e=>{if(live)setError(e.message);});
    return()=>{live=false;};
  },[start,local,revision]);
  const input:AutoPlannerInput={start,local,minimos:minima,incluir_pendientes:includePending};
  const edit=(area:string,index:number,value:string)=>{
    const n=Number(value);
    if(!Number.isInteger(n)||n<0||n>100)return;
    invalidate();
    setMinima(old=>({...old,[area]:index<0?Array(7).fill(n):old[area].map((v,i)=>i===index?n:v)}));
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
  const save=async()=>{
    if(!result)return;
    setBusy(true);setError('');
    try{
      const r=await api.applyAutoPlanner({...input,token:result.token,confirmar:confirm,revisar_riesgos:review});
      toast.success(`${r.cantidad} turnos y mínimos guardados${confirm?' y confirmados':' como propuesta'}.`);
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
        {cfg&&<Badge variant="outline">{cfg.personal} registros de personal · {cfg.semanal_guardado?'Mínimos semanales guardados':'Mínimos habituales'}</Badge>}
      </div>
      {error&&<p className="text-sm text-rose-600 dark:text-rose-400">{error}</p>}
      {local&&!cfg&&!error&&<p className="text-sm text-slate-500">Cargando dotación...</p>}
      {cfg&&<>
        {/* Tipificación visual de la semana (Normal / Con Feriado / Alta Demanda) */}
        <div className="space-y-2.5 rounded-xl border border-slate-200/80 bg-slate-50/70 p-3.5 dark:border-slate-800 dark:bg-slate-900/50">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <div className="text-xs font-bold text-slate-900 dark:text-white flex items-center gap-1.5">
                <Sparkles className="h-3.5 w-3.5 text-blue-500"/> 1. Tipificación de la Semana y Feriados
              </div>
              <div className="text-[11px] text-slate-500">
                Elige el tipo de semana o haz clic en cualquier día para abrir su ventana emergente (Cerrado, Medio día o Alta demanda).
              </div>
            </div>
            <div className="flex flex-wrap gap-1.5">
              {([
                ['normal','Normal'],
                ['feriado','Con Feriado'],
                ['alta_demanda','Alta Demanda'],
              ] as const).map(([id,lbl])=>(
                <button
                  key={id}
                  type="button"
                  disabled={busy}
                  onClick={()=>applyWeekPreset(id)}
                  className={`rounded-xl px-3 py-1.5 text-xs font-semibold transition-colors cursor-pointer ${
                    weekType===id
                      ?'bg-blue-600 text-white shadow-xs'
                      :'border border-slate-200 bg-white text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300'
                  }`}
                >
                  {lbl}
                </button>
              ))}
            </div>
          </div>

          {/* Tira interactiva de 7 días (clic abre ventana emergente del día) */}
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-4 lg:grid-cols-7">
            {cfg.dates.map((d,i)=>{
              const dc=dayConfigs[d]||DEFAULT_DAY;
              const badgeCls=dc.mode==='cerrado'
                ?'border-rose-500/40 bg-rose-500/10 text-rose-700 dark:text-rose-300'
                :dc.mode==='medio_dia'
                ?'border-amber-500/40 bg-amber-500/10 text-amber-700 dark:text-amber-300'
                :dc.mode==='alta_demanda'
                ?'border-orange-500/40 bg-orange-500/10 text-orange-700 dark:text-orange-300'
                :'border-slate-200 bg-white text-slate-700 hover:border-blue-400 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-200';
              return (
                <button
                  key={d}
                  type="button"
                  disabled={busy}
                  onClick={()=>setEditingDay({fecha:d,index:i})}
                  className={`rounded-xl border p-2.5 text-left transition-all cursor-pointer ${badgeCls}`}
                >
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-bold">{DAYS[i]} {dateLabel(d)}</span>
                    <SlidersHorizontal className="h-3 w-3 opacity-60"/>
                  </div>
                  <div className="mt-1 text-[10px] font-semibold uppercase">
                    {dc.mode==='cerrado'?'Cerrado':dc.mode==='medio_dia'?`Medio día (${dc.desde}-${dc.hasta})`:dc.mode==='alta_demanda'?'Alta demanda':'Normal'}
                  </div>
                  {dc.nota&&<div className="mt-0.5 truncate text-[10px] opacity-80">{dc.nota}</div>}
                </button>
              );
            })}
          </div>
        </div>

        {/* Ventana emergente para configurar un día específico (Feriado / Cerrado / Medio día / Alta demanda) */}
        <Drawer
          open={Boolean(editingDay)}
          onClose={()=>setEditingDay(null)}
          title={editingDay?`Configurar ${DAYS[editingDay.index]} ${dateLabel(editingDay.fecha)}`:'Configurar día'}
          subtitle="Define si este día es normal, feriado cerrado, medio día o de alta demanda para ajustar la planificación"
        >
          {editingDay&&(()=>{
            const cur=dayConfigs[editingDay.fecha]||DEFAULT_DAY;
            return (
              <div className="space-y-4">
                <div className="grid gap-2 sm:grid-cols-2">
                  {([
                    ['normal','Día Normal','Mínimos habituales de la sucursal'],
                    ['cerrado','Cerrado (Feriado)','Mínimos en 0 · sin apertura'],
                    ['medio_dia','Medio Día / Especial','Define horario reducido (ej. 07:30 a 13:00)'],
                    ['alta_demanda','Alta Demanda / Evento','Refuerza dotación (+1 por área) y habilita tickets HE'],
                  ] as const).map(([m,t,sub])=>(
                    <button
                      key={m}
                      type="button"
                      onClick={()=>setDayConfigs(old=>({...old,[editingDay.fecha]:{...cur,mode:m}}))}
                      className={`rounded-xl border p-3 text-left transition-all cursor-pointer ${
                        cur.mode===m?'border-blue-500 bg-blue-500/10':'border-slate-200 dark:border-slate-800'
                      }`}
                    >
                      <div className="text-xs font-bold">{t}</div>
                      <div className="text-[11px] text-slate-500">{sub}</div>
                    </button>
                  ))}
                </div>
                {cur.mode==='medio_dia'&&(
                  <div className="grid gap-3 sm:grid-cols-2">
                    <div>
                      <label className="mb-1 block text-xs font-medium text-slate-500">Apertura</label>
                      <Input type="time" value={cur.desde} onChange={e=>setDayConfigs(old=>({...old,[editingDay.fecha]:{...cur,desde:e.target.value}}))}/>
                    </div>
                    <div>
                      <label className="mb-1 block text-xs font-medium text-slate-500">Cierre</label>
                      <Input type="time" value={cur.hasta} onChange={e=>setDayConfigs(old=>({...old,[editingDay.fecha]:{...cur,hasta:e.target.value}}))}/>
                    </div>
                  </div>
                )}
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-500">Nota / Motivo (opcional)</label>
                  <Input
                    value={cur.nota}
                    onChange={e=>setDayConfigs(old=>({...old,[editingDay.fecha]:{...cur,nota:e.target.value}}))}
                    placeholder="Ej. Feriado nacional, víspera de Navidad, pedidos especiales..."
                  />
                </div>
                <label className="flex items-center gap-2 text-xs cursor-pointer">
                  <input
                    type="checkbox"
                    checked={cur.generarTickets}
                    onChange={e=>setDayConfigs(old=>({...old,[editingDay.fecha]:{...cur,generarTickets:e.target.checked}}))}
                  />
                  Habilitar generación de tickets de Horas Extra para cubrir refuerzos en este día
                </label>
                <div className="flex justify-end gap-2 pt-2">
                  <Button variant="outline" onClick={()=>setEditingDay(null)}>Cancelar</Button>
                  <Button onClick={()=>applyDayModal(editingDay.fecha,editingDay.index,cur)}>Aplicar al día</Button>
                </div>
              </div>
            );
          })()}
        </Drawer>

        <div className="flex items-center justify-between flex-wrap gap-2"><h3 className="text-sm font-bold">2. Personal mínimo requerido por franja operativa</h3><div className="flex flex-wrap gap-2"><Button size="sm" variant="outline" disabled={busy} onClick={()=>{invalidate();setMinima(cfg.habituales);}}>Usar mínimos habituales</Button><Button size="sm" variant="outline" onClick={()=>setExpanded(v=>!v)}>{expanded?'Mostrar áreas con mínimos':'Agregar / ver otras áreas'}</Button></div></div>
        <div className="overflow-x-auto"><table className="w-full text-xs min-w-[680px]">
          <thead><tr className="text-slate-500 border-b dark:border-slate-700"><th className="text-left p-2">Área / puesto</th><th className="p-2">Toda semana</th>{cfg.dates.map((d,i)=><th key={d} className="p-2">{DAYS[i]} {dateLabel(d)}</th>)}</tr></thead>
          <tbody>{areaNames.map(a=><tr key={a} className="border-b border-slate-100 dark:border-slate-800"><td className="p-2 font-medium">{a}</td><td className="p-1 text-center"><Input aria-label={a+' toda semana'} type="number" min="0" max="100" disabled={busy} className="w-16 mx-auto text-center" value={minima[a]?.every(n=>n===minima[a][0])?String(minima[a][0]):''} placeholder="Var." onChange={e=>{if(e.target.value!=='')edit(a,-1,e.target.value);}}/></td>{cfg.dates.map((d,i)=><td className="p-1 text-center" key={d}><Input aria-label={a+' '+d} type="number" min="0" max="100" disabled={busy} className="w-14 mx-auto text-center" value={String(minima[a]?.[i]??0)} onChange={e=>edit(a,i,e.target.value)}/></td>)}</tr>)}</tbody>
        </table></div>
        <p className="text-xs text-slate-500">Cada persona cubre una única área o puesto. Si defines un mínimo para Cortadores y otro para Carnicería, los cortadores no se cuentan dos veces. Un cero significa que no se exige cobertura.</p>
        <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={includePending} disabled={busy} onChange={e=>{setIncludePending(e.target.checked);invalidate();}}/> Reservar disponibilidad para vacaciones y licencias pendientes</label>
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
          <thead className="sticky top-0 z-10 bg-slate-100 dark:bg-slate-900"><tr><th className="text-left p-3 sticky left-0 bg-slate-100 dark:bg-slate-900">Trabajador / área</th>{result.plan.dates.map((d,i)=><th key={d} className="p-2 border-l dark:border-slate-700">{DAYS[i]} {dateLabel(d)}</th>)}<th className="p-2">Horas</th></tr></thead>
          <tbody>{rows.map(([id,r])=>{
            const minutes=[...r.cells.values()].filter(s=>s.tipo==='laboral'&&!s.ausencia).reduce((n,s)=>n+s.intervalos.reduce((t,[a,b])=>t+b-a,0),0);
            return <tr key={id} className="border-t border-slate-200 dark:border-slate-800"><td className="p-2 font-semibold min-w-[180px] sticky left-0 bg-white dark:bg-[#111623]"><div>{r.name}</div><span className="text-slate-500 font-normal">{r.area}</span></td>{result.plan.dates.map(d=>{
              const s=r.cells.get(d);
              if(!s)return <td key={d} className="p-2">—</td>;
              const color=s.solicitud_pendiente?'bg-amber-500/15':s.ausencia||s.tipo==='ausencia'||s.tipo==='pendiente'?'bg-rose-500/10':s.tipo==='vacaciones'||s.tipo==='licencia'?'bg-amber-500/10':s.tipo==='descanso'?'bg-slate-500/10':s.confirmado?'bg-emerald-500/10':'bg-blue-500/10';
              const label=s.solicitud_pendiente?'Solicitud pendiente':s.ausencia?(s.ausencia+(s.tipo==='laboral'?' · parcial pendiente':'')):s.tipo==='vacaciones'||s.tipo==='licencia'?(s.vacacion||'Licencia'):s.local!==result.local?'Traslado → '+s.local:s.turno;
              return <td key={d} className="p-1.5 align-top border-l border-slate-200 dark:border-slate-800 min-w-[112px]"><div className={'rounded-md p-2 '+color}>{label}<div className="mt-1 text-[10px] text-slate-500">{s.auto_generado&&!s.confirmado?'Propuesto':s.confirmado?'Confirmado':s.tipo==='laboral'?'Sin validar':''}</div></div></td>;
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
        <p className="text-xs text-slate-500">Se guardan los mínimos de esta semana y únicamente las celdas propuestas. Las solicitudes pendientes no se aprueban ni se modifican; el calendario operativo las seguirá tratando como pendientes.</p>
        {risks&&<label className="text-xs flex gap-2 items-center"><input type="checkbox" checked={review} onChange={e=>setReview(e.target.checked)}/> Revisé los déficits y advertencias de la propuesta.</label>}
        <label className="text-xs flex gap-2 items-center"><input type="checkbox" checked={confirm} onChange={e=>setConfirm(e.target.checked)}/> Confirmo que revisé la disponibilidad y autorizo los turnos propuestos como horarios confirmados.</label>
        <div className="flex flex-wrap items-center gap-2">
          <Button disabled={busy||(risks&&!review)} onClick={save}>{confirm?'Guardar y confirmar turnos':'Guardar como propuesta'}</Button>
          {Object.values(dayConfigs).some(d=>d.mode==='alta_demanda'||d.generarTickets)&&(
            <Button
              type="button"
              variant="outline"
              disabled={creatingTickets||!result}
              onClick={async()=>{
                if(!result)return;
                const extraDays=Object.entries(dayConfigs).filter(([,v])=>v.mode==='alta_demanda'||v.generarTickets).map(([f])=>f);
                const candidates=result.plan.shifts.filter(s=>extraDays.includes(s.fecha)&&s.tipo==='laboral'&&s.identificado).slice(0,12);
                if(candidates.length===0){toast.info('No hay turnos activos en los días marcados para generar tickets.');return;}
                setCreatingTickets(true);
                try{
                  const res=await api.createPlannerOvertimeTickets({
                    items:candidates.map(s=>({
                      employee_id:s.employee_id,
                      fecha:s.fecha,
                      horas:2,
                      recargo_pct:dayConfigs[s.fecha]?.mode==='alta_demanda'?50:100,
                      justificacion:`Ticket generado desde planificación (${dayConfigs[s.fecha]?.nota||dayConfigs[s.fecha]?.mode||'Refuerzo'})`,
                    })),
                  });
                  toast.success(`${res.created_count} tickets de Horas Extra creados en estado Pendiente.`);
                }catch(e:any){toast.error(e.message||'No se pudieron generar los tickets');}
                finally{setCreatingTickets(false);}
              }}
            >
              <Flame className="h-4 w-4 text-orange-500"/> {creatingTickets?'Generando tickets...':'Generar Tickets de Horas Extra'}
            </Button>
          )}
        </div>
      </Card>
    </>}
  </div>;
}
