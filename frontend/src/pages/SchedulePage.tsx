import React,{useEffect,useMemo,useState} from 'react';
import {CalendarDays,ChevronLeft,ChevronRight,Download,Plus,Eye,EyeOff,ArrowRightLeft,Clock,AlertTriangle} from 'lucide-react';
import {toast} from 'sonner';
import {api} from '../lib/api';
import type {GlobalFilters,Employee} from '../types/rrhh';
import type {PlanShift,PlannerWeek,TransferPreview} from '../types/planner';
import {Badge,Button,Card,Input,RichTooltip,Select} from '../components/ui/primitives';
import {CleaningPlanner} from '../components/CleaningPlanner';
import {AutomaticPlanner} from '../components/AutomaticPlanner';
import {AbsencesPanel} from '../components/ScheduleProductivityPanels';
import {PlannedOvertimePanel,OvertimeWeekSummary,type OvertimeSeed} from '../components/PlannedOvertimePanel';
import {PlannerCoverage,coverageStatus,hour,matches,mondayISO} from '../components/PlannerCoverage';

const DAYS=['Lunes','Martes','Miércoles','Jueves','Viernes','Sábado','Domingo'];
const colors=['bg-blue-500/10 border-blue-500/30','bg-emerald-500/10 border-emerald-500/30','bg-violet-500/10 border-violet-500/30','bg-orange-500/10 border-orange-500/30','bg-cyan-500/10 border-cyan-500/30','bg-pink-500/10 border-pink-500/30'];
const areaLabel=(area:string)=>!area?.trim()||/pendiente|sin registrar|sin asignar|sin definir|sin especificar/i.test(area)?'Área por confirmar':area;
export function SchedulePage({filters,employees,onDataChanged}:{filters:GlobalFilters;employees:Employee[];onDataChanged?:()=>void}){
  const [start,setStart]=useState(mondayISO());
  const [tab,setTab]=useState<'turnos'|'automatico'|'ausentismo'|'horas_extra'|'limpieza'>('turnos');
  const [extraSeed,setExtraSeed]=useState<OvertimeSeed|null>(null);
  const [data,setData]=useState<PlannerWeek|null>(null);
  const [loading,setLoading]=useState(true);
  const [error,setError]=useState('');
  const [showVac,setShowVac]=useState(true);
  const [fullDay,setFullDay]=useState(false);
  const [areas,setAreas]=useState<string[]|null>(null);
  const [pdfEmp,setPdfEmp]=useState('');
  const [selected,setSelected]=useState<PlanShift|null>(null);
  const [edit,setEdit]=useState('');
  const [confirm,setConfirm]=useState(true);
  const [transferEmp,setTransferEmp]=useState('');
  const [transferDate,setTransferDate]=useState(start);
  const [dest,setDest]=useState('');
  const [preview,setPreview]=useState<TransferPreview|null>(null);
  const [insurance,setInsurance]=useState(false);
  const [risk,setRisk]=useState(false);
  const [busy,setBusy]=useState(false);
  const load=()=>{setLoading(true);setError('');api.getPlannerWeek(start).then(setData).catch(e=>{setError(e.message||'No se pudo cargar');setData(null)}).finally(()=>setLoading(false))};
  useEffect(()=>{let active=true;setLoading(true);setError('');api.getPlannerWeek(start).then(v=>{if(active)setData(v)}).catch(e=>{if(active){setData(null);setError(e.message)}}).finally(()=>{if(active)setLoading(false)});setTransferDate(start);return()=>{active=false}},[start,tab]);
  useEffect(()=>{setAreas(null);setPdfEmp('');setSelected(null)},[filters.razon_social,filters.local,filters.unidad]);
  useEffect(()=>{setPreview(null);setInsurance(false);setRisk(false)},[transferEmp,transferDate,dest]);
  const filtered=useMemo(()=>data?.shifts.filter(s=>matches(s,filters))||[],[data,filters.razon_social,filters.local,filters.unidad]);
  const availableAreas=useMemo(()=>[...new Set(filtered.map(s=>s.area).filter(Boolean))].sort(),[filtered]);
  const visible=useMemo(()=>filtered.filter(s=>areas===null||areas.includes(s.area)),[filtered,areas]);
  const activeAreas=areas===null?availableAreas:areas;
  const allAreasSelected=availableAreas.length>0&&availableAreas.every(a=>activeAreas.includes(a));
  const workers=useMemo(()=>[...new Map(filtered.map(x=>[x.employee_id,x])).values()].sort((a,b)=>a.nombre.localeCompare(b.nombre)),[filtered]);
  const shiftWorkers=useMemo(()=>[...new Map(visible.map(x=>[x.employee_id,x])).values()].sort((a,b)=>a.nombre.localeCompare(b.nombre)),[visible]);
  useEffect(()=>{if(pdfEmp&&!shiftWorkers.some(w=>w.employee_id===pdfEmp))setPdfEmp('');if(selected&&!visible.some(w=>w.employee_id===selected.employee_id&&w.fecha===selected.fecha))setSelected(null)},[visible,shiftWorkers,pdfEmp,selected]);
  const transferWorkers=useMemo(()=>workers.map(w=>data?.shifts.find(s=>s.employee_id===w.employee_id&&s.fecha===transferDate)||{...w,local:w.origen||w.local}),[workers,data,transferDate]);
  const transferGroups=useMemo(()=>{
    const groups=new Map<string,PlanShift[]>();
    for(const w of transferWorkers){const area=areaLabel(w.area);if(!groups.has(area))groups.set(area,[]);groups.get(area)!.push(w)}
    return Array.from(groups.entries()).sort(([a],[b])=>a==='Área por confirmar'?1:b==='Área por confirmar'?-1:a.localeCompare(b,'es'));
  },[transferWorkers]);
  const eligible=transferWorkers.find(x=>x.employee_id===transferEmp);
  const destinations=Object.keys(data?.rules||{}).filter(b=>data?.rules[b].razon_social===eligible?.razon_social&&b!==eligible?.local);
  const dates=data?.dates||[];
  const bounds=visible.filter(s=>s.tipo==='laboral').flatMap(s=>[...s.intervalos,...(s.intervalos_extra_aprobados||[])].flat());
  const startHour=fullDay?0:bounds.length?Math.floor(Math.min(...bounds)/60)*60:360;
  const endHour=fullDay?1440:bounds.length?Math.ceil(Math.max(...bounds)/60)*60:1320;
  const slots=(data?.slots||[]).filter(([a,b])=>a>=startHour&&b<=endHour);
  const viewCoverage=(data?.coverage||[]).filter(c=>matches(c,filters)&&(areas===null||areas.includes(c.area)));
  const cellMap=useMemo(()=>{const m=new Map<string,PlanShift[]>();for(const s of visible){if(s.tipo!=='laboral')continue;for(const [a,b] of data?.slots||[]){if([...s.intervalos,...(s.intervalos_extra_aprobados||[])].some(([x,y])=>x<b&&y>a)){const k=s.fecha+'|'+a;if(!m.has(k))m.set(k,[]);m.get(k)!.push(s)}}}return m},[visible,data]);
  const navigate=(delta:number)=>{const d=new Date(start+'T12:00:00Z');d.setUTCDate(d.getUTCDate()+delta);setStart(d.toISOString().slice(0,10))};
  const choose=(s:PlanShift)=>{setSelected(s);setEdit(s.conflicto_operativo?(s.turno_original||s.turno):s.dia_modo==='cerrado'&&s.tipo==='descanso'?'Descanso':s.turno);setConfirm(s.confirmado);};
  const save=async()=>{if(!selected)return;setBusy(true);try{await api.savePlannerAssignment({employee_id:selected.employee_id,fecha:selected.fecha,turno:edit,confirmado:confirm});setSelected(null);load();onDataChanged?.();toast.success('Horario guardado')}catch(e:any){toast.error(e.message)}finally{setBusy(false)}};
  const simulate=async()=>{setBusy(true);try{setPreview(await api.previewTransfer({employee_id:transferEmp,fecha:transferDate,destino:dest}))}catch(e:any){toast.error(e.message)}finally{setBusy(false)}};
  const apply=async()=>{setBusy(true);try{await api.saveTransfer({employee_id:transferEmp,fecha:transferDate,destino:dest,seguro_revisado:insurance,riesgo_revisado:risk});setPreview(null);load();onDataChanged?.();toast.success('Traslado registrado')}catch(e:any){toast.error(e.message)}finally{setBusy(false)}};
  const pdf=async()=>{try{await api.downloadPlannerPdf({start,razon_social:filters.razon_social,local:filters.local,areas:activeAreas.join('|'),employee_id:pdfEmp||undefined,incluir_vacaciones:String(showVac)})}catch(e:any){toast.error(e.message)}};

  return <div className="space-y-5">
    <div className="flex flex-wrap items-end justify-between gap-3"><div><h1 className="text-2xl font-extrabold text-slate-900 dark:text-white">Planificación horaria</h1><p className="text-sm text-slate-500">Jornada habitual, horas extra, diseñador de semanas, cobertura y traslados.</p></div><div className="flex gap-1 flex-wrap">{([['turnos','Jornada habitual'],['automatico','Diseñador Semana & Feriados'],['ausentismo','Ausentismo'],['horas_extra','Horas extra'],['limpieza','Limpieza']] as const).map(([id,label])=><Button key={id} size="sm" variant={tab===id?'primary':'outline'} onClick={()=>{if(id==='horas_extra')setExtraSeed(null);setTab(id)}}>{label}</Button>)}</div></div>
    {filters.local==='Todas'&&(
      <div className="flex flex-wrap items-center gap-2.5 rounded-2xl border border-amber-500/35 bg-amber-500/[0.08] px-4 py-2.5 text-xs text-amber-800 dark:text-amber-200">
        <AlertTriangle className="h-4 w-4 shrink-0 text-amber-500"/>
        <span>
          <strong>Estás viendo “Todas las Sucursales”:</strong> como cada sucursal tiene áreas y puestos distintos (ej. Fiambrería en Entrada o Producción en Colectora), para planificar horarios semanales sin cruces te recomendamos elegir una sucursal específica en el filtro superior o lateral.
        </span>
      </div>
    )}
    {tab==='automatico'?<AutomaticPlanner start={start} onStart={setStart} filters={filters} branches={data?.rules||{}} onApplied={()=>{load();onDataChanged?.();}}/>:tab==='ausentismo'?<AbsencesPanel filters={filters} employees={employees}/>:tab==='horas_extra'?<PlannedOvertimePanel filters={filters} employees={employees} start={start} onStart={setStart} initial={extraSeed}/>:tab==='limpieza'?<><Card className='p-3 flex items-center gap-2'><Button size='sm' variant='outline' onClick={()=>navigate(-7)}><ChevronLeft size={16}/></Button><Input type='date' className='w-36' value={start} onChange={e=>e.target.value&&setStart(mondayISO(e.target.value))}/><Button size='sm' variant='outline' onClick={()=>navigate(7)}><ChevronRight size={16}/></Button></Card><CleaningPlanner start={start} filters={filters}/></>:<>
      <Card className="p-4 space-y-3">
        <div className="flex flex-wrap items-center gap-2">
          <Button size="sm" variant="outline" onClick={()=>navigate(-7)} aria-label="Semana anterior"><ChevronLeft size={16}/></Button>
          <Button size="sm" variant="outline" onClick={()=>setStart(mondayISO())}>Semana actual</Button>
          <Button size="sm" variant="outline" onClick={()=>navigate(7)} aria-label="Semana siguiente"><ChevronRight size={16}/></Button>
          <Input type="date" className="w-36" value={start} onChange={e=>{if(e.target.value)setStart(mondayISO(e.target.value))}}/>
          <Button size="sm" variant={showVac?'primary':'outline'} onClick={()=>setShowVac(v=>!v)}>{showVac?<Eye size={15}/>:<EyeOff size={15}/>} Vacaciones</Button>
          <Button size="sm" variant={fullDay?'primary':'outline'} onClick={()=>setFullDay(v=>!v)}><Clock size={15}/>{fullDay?'24 horas':'Horario laboral'}</Button>
          <div className="flex-1"/>
          <Select value={pdfEmp} onChange={e=>setPdfEmp(e.target.value)} className="w-full sm:w-48"><option value="">PDF por áreas visibles</option>{shiftWorkers.map(s=><option key={s.employee_id} value={s.employee_id}>{s.nombre}</option>)}</Select>
          <Button onClick={pdf} size="sm" disabled={!data||loading||activeAreas.length===0}><Download size={15}/> PDF semanal</Button>
        </div>
        <div className="flex flex-wrap gap-2 items-center"><span className="text-xs font-semibold"><Plus size={14} className="inline"/> Áreas visibles:</span><Button size="sm" variant={allAreasSelected?'primary':'outline'} aria-pressed={allAreasSelected} title={allAreasSelected?'Deseleccionar todas las áreas':'Seleccionar todas las áreas'} disabled={availableAreas.length===0} onClick={()=>setAreas(allAreasSelected?[]:null)}>Todas</Button>{availableAreas.map(a=><Button key={a} size="sm" variant={activeAreas.includes(a)?'secondary':'outline'} aria-pressed={activeAreas.includes(a)} onClick={()=>setAreas(old=>{const list=old===null?availableAreas:old;return list.includes(a)?list.filter(x=>x!==a):[...list,a]})}>{activeAreas.includes(a)?'✓ ':''}{a}</Button>)}</div>
      </Card>
      <Card className="overflow-hidden">
        {loading?<p className="p-8 text-center text-slate-500">Cargando calendario...</p>:error?<p className="p-6 text-rose-600">{error}</p>:areas!==null&&activeAreas.length===0?<p className="p-8 text-center text-slate-500">Selecciona un área para visualizar sus horarios.</p>:<div className="overflow-auto max-h-[75vh]">
          <table className="w-full min-w-[1000px] border-collapse text-xs">
            <thead className="sticky top-0 z-20 bg-slate-100 dark:bg-[#151b2b]">
              <tr><th className="sticky left-0 z-30 bg-slate-100 dark:bg-[#151b2b] p-3 w-24 text-left">Hora</th>{dates.map((d,i)=><th key={d} className="min-w-[145px] py-3 px-2 border-l border-slate-200 dark:border-slate-700 text-left align-top"><div className="text-sm font-bold">{DAYS[i]} <span className="text-slate-500 font-normal">{d.slice(5)}</span></div>{data?.calendario_dias?.[d]?.feriados.map((e,j)=><div key={j} title={e.nombre} className="mt-1 rounded bg-violet-500/15 px-1 py-0.5 text-[10px] font-semibold text-violet-600 dark:text-violet-300">{e.tipo==='feriado'?'Feriado':e.tipo==='turistico'?'No laborable turístico':'No laborable'} · {e.nombre}{e.traslado_pendiente?' (revisar traslado)':''}</div>)}{Object.entries(data?.calendario_dias?.[d]?.sucursales||{}).filter(([b,dc])=>dc.mode!=='normal'&&(filters.local==='Todas'||filters.local===b)&&(filters.razon_social==='Todas'||data?.rules[b]?.razon_social===filters.razon_social)).map(([b,dc])=><div key={b} className="text-[10px] text-slate-500 mt-1">{b} · {dc.mode==='cerrado'?'Cerrada':dc.mode==='medio_dia'?dc.desde+'–'+dc.hasta:'Alta demanda'}</div>)}{showVac&&visible.filter(s=>s.fecha===d&&(s.tipo==='vacaciones'||s.tipo==='licencia'||s.tipo==='ausencia')).map(s=><div key={s.employee_id} className="text-[11px] font-normal rounded bg-amber-500/15 text-amber-700 dark:text-amber-300 my-1 p-1">{s.nombre} · {s.vacacion||s.ausencia||'Licencia'}{s.solicitud_pendiente?' (pendiente)':''}</div>)}</th>)}</tr>
            </thead><tbody>
              {slots.map(([a,b])=><tr key={a} className="border-t border-slate-200 dark:border-slate-800">
                <td className="sticky left-0 z-10 bg-white dark:bg-[#111623] align-top p-2 font-mono font-semibold">{hour(a)}<div className="text-[10px] text-slate-400">{hour(b)}</div></td>
                {dates.map(d=>{
                  const ss=cellMap.get(d+'|'+a)||[];
                  const cc=viewCoverage.filter(c=>c.fecha===d&&c.inicio===a);
                  const status=cc.some(c=>c.deficit_proyectado)?'danger':cc.some(c=>c.deficit_confirmado)?'warning':'success';
                  const deficitAreas=cc.filter(c=>c.deficit_confirmado>0);
                  return <td key={d} className="p-1.5 align-top border-l border-slate-200 dark:border-slate-800">
                    {cc.length>0&&<div className="mb-1 flex flex-wrap gap-1">{deficitAreas.length>0?<RichTooltip content={<div className="space-y-1.5"><div className="font-bold text-amber-300">Áreas a revisar ({d.slice(8,10)}/{d.slice(5,7)} · {hour(a)}–{hour(b)})</div>{deficitAreas.map((c,idx)=><div key={idx} className="flex items-center justify-between gap-3 text-[11px]"><span><b>{c.local}</b> · {c.area}</span><span className="font-mono text-rose-300">{c.confirmados}/{c.minimo} conf.</span></div>)}<div className="pt-1 text-[10px] text-slate-400 border-t border-slate-700/70">Confirma turnos simulados o asigna refuerzo</div></div>}><button type="button" className="cursor-help"><Badge variant={status}>{deficitAreas.length} área{deficitAreas.length>1?'s':''} a revisar</Badge></button></RichTooltip>:<Badge variant={status}>Cobertura OK</Badge>}</div>}
                    <div className="space-y-1">{ss.map(s=><button key={s.employee_id} onClick={()=>choose(s)} className={'w-full text-left rounded-md border p-1.5 hover:brightness-110 '+colors[availableAreas.indexOf(s.area)%colors.length]+(!s.confirmado?' border-dashed':'')} title={s.turno}><div className="font-semibold leading-tight">{s.nombre}</div><div className="text-[10px] opacity-80">{s.intervalos_extra_aprobados?.some(([x,y])=>x<=a&&y>=b)?'Extra aprobada':s.clase} · {s.local}</div><div className="text-[10px] text-slate-500">{s.area}{s.traslado?' · Traslado':''}</div>{!s.confirmado&&<span className="text-[10px] text-amber-600 dark:text-amber-400 font-bold">Simulado</span>}</button>)}</div>
                  </td>})}
              </tr>)}
            </tbody></table>
        </div>}
      </Card>
      <OvertimeWeekSummary start={start} filters={filters} areas={areas}/>
      {data?.extras_error&&<p className="text-sm text-amber-500">{data.extras_error}</p>}
      {!!data?.extras_conflictos?.filter(r=>matches(r,filters)&&(areas===null||areas.includes(r.area))).length&&<Card className="p-4"><details><summary className="cursor-pointer font-semibold text-amber-500">Extras aprobadas no incluidas en cobertura · revisar conflictos</summary><ul className="mt-2 space-y-1 text-xs">{data.extras_conflictos.filter(r=>matches(r,filters)&&(areas===null||areas.includes(r.area))).map((r,i)=><li key={i}>{r.nombre} · {r.fecha} · {r.local} · {r.motivo}</li>)}</ul></details></Card>}
      {(areas===null||activeAreas.length>0)&&<PlannerCoverage data={data} filters={filters} areas={areas??undefined} onSuggestExtra={(s,a,b)=>{setExtraSeed({employee_id:s.employee_id,fecha:s.fecha,inicio:hour(a),fin:hour(b)});setTab('horas_extra');window.scrollTo(0,0)}}/>}
      <Card className="p-4 space-y-3"><h2 className="font-bold flex items-center gap-2"><Plus size={16}/> Asignar o editar horario</h2><div className="flex gap-2 flex-wrap">
        <Select className="w-full sm:w-60" value={selected?.employee_id||''} onChange={e=>{const s=visible.find(x=>x.employee_id===e.target.value&&x.fecha===(selected?.fecha||start));if(s)choose(s);else setSelected(null)}}><option value="">Seleccionar trabajador</option>{shiftWorkers.map(w=><option key={w.employee_id} value={w.employee_id}>{w.nombre}</option>)}</Select>
        <Select className="w-full sm:w-36" value={selected?.fecha||start} onChange={e=>{const s=visible.find(x=>x.employee_id===selected?.employee_id&&x.fecha===e.target.value);if(s)choose(s)}}>{dates.map(d=><option key={d}>{d}</option>)}</Select>
        <Input className="w-full sm:w-72" value={edit} onChange={e=>setEdit(e.target.value)} placeholder="Completo (07:30-15:30)"/>
        <label className="text-xs flex items-center gap-1"><input type="checkbox" checked={confirm} onChange={e=>setConfirm(e.target.checked)}/> Confirmado</label>
        <Button disabled={!selected||!selected.identificado||selected.tipo==='vacaciones'||selected.tipo==='licencia'||selected.tipo==='ausencia'||busy} onClick={save}>Guardar turno</Button>
        <Button variant="outline" disabled={!selected||selected.tipo!=='laboral'||!selected.intervalos.length||busy} onClick={()=>{if(selected){setExtraSeed({employee_id:selected.employee_id,fecha:selected.fecha,inicio:hour(Math.max(...selected.intervalos.map(v=>v[1])))});setTab('horas_extra')}}}>Solicitar horas extra</Button>
      </div>{selected&&<><p className="text-xs text-slate-500">{selected.nombre} · {selected.local} · {selected.fecha}{selected.feriados?.length?' · '+selected.feriados.map(e=>e.nombre).join(' / '):''}</p>{selected.conflicto_operativo&&<p className="text-xs text-rose-500">{selected.conflicto_operativo} Original: {selected.turno_original}</p>}</>}</Card>
      <Card className="p-4 space-y-3"><h2 className="font-bold flex items-center gap-2"><ArrowRightLeft size={17}/> Simular traslado</h2><p className="text-xs text-slate-500">La simulación no cambia ningún horario. Solo sucursales de la misma razón social.</p>
        <div className="flex flex-wrap gap-2">
          <Select aria-label="Trabajador por área" className="w-full min-w-0 sm:w-[28rem] max-w-full" value={transferEmp} onChange={e=>{setTransferEmp(e.target.value);setDest('')}}><option value="">Seleccionar trabajador por área</option>{transferGroups.map(([area,group])=><optgroup key={area} label={area}>{group.map(w=><option key={w.employee_id} value={w.employee_id}>{w.nombre} · {area} · {w.local}</option>)}</optgroup>)}</Select>
          <Input type="date" className="w-36" value={transferDate} onChange={e=>{setTransferDate(e.target.value);setDest('')}}/>
          <Select className="w-40" value={dest} onChange={e=>setDest(e.target.value)}><option value="">Destino</option>{destinations.map(b=><option key={b}>{b}</option>)}</Select>
          <Button disabled={!eligible||!dest||!destinations.includes(dest)||busy} onClick={simulate}>Simular impacto</Button>
        </div>
        {eligible&&<div className="flex flex-wrap items-center gap-2 rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs dark:border-slate-700 dark:bg-slate-800/50"><span className="font-semibold">{eligible.nombre}</span><Badge variant={areaLabel(eligible.area)==='Área por confirmar'?'warning':'primary'}>{areaLabel(eligible.area)}</Badge><span className="text-slate-500 dark:text-slate-300">Sucursal: {eligible.local} · {eligible.razon_social}</span></div>}
        {preview&&<div className="space-y-3"><div className="flex flex-wrap items-center gap-2 text-sm font-bold">{preview.employee.nombre} · {preview.origen} → {preview.destino} · {preview.employee.fecha}<Badge variant={areaLabel(preview.employee.area)==='Área por confirmar'?'warning':'primary'}>{areaLabel(preview.employee.area)}</Badge></div>
          {!preview.employee.confirmado&&<Badge variant="warning">Turno simulado: confirmar antes de registrar</Badge>}
          <Badge variant={preview.empeora?'danger':'success'}>{preview.empeora?'Genera o agrava déficit':'No agrava déficit'}</Badge>
          <div className="overflow-auto max-h-56"><table className="w-full text-xs"><thead><tr><th className="text-left">Sucursal / área</th><th>Hora</th><th>Antes (conf./mín.)</th><th>Después (conf./mín.)</th><th>Proyectados</th></tr></thead><tbody>{preview.impacto.map((c,i)=><tr className="border-t border-slate-200 dark:border-slate-700" key={i}><td className="py-1">{c.local} · {c.area}</td><td className="text-center">{hour(c.inicio)}–{hour(c.fin)}</td><td className="text-center">{c.antes_confirmados}/{c.minimo}</td><td className="text-center"><Badge variant={coverageStatus(c)}>{c.confirmados}/{c.minimo}</Badge></td><td className="text-center">{c.antes_proyectados} → {c.proyectados}</td></tr>)}</tbody></table></div>
          <div className="rounded-lg bg-amber-500/10 p-3 text-xs"><AlertTriangle size={14} className="inline text-amber-600"/> {preview.seguro}</div>
          <label className="flex gap-2 text-xs"><input type="checkbox" checked={insurance} onChange={e=>setInsurance(e.target.checked)}/> Confirmo revisión administrativa de la cobertura del seguro.</label>
          {preview.empeora&&<label className="flex gap-2 text-xs"><input type="checkbox" checked={risk} onChange={e=>setRisk(e.target.checked)}/> Revisé el déficit generado y autorizo registrar el traslado.</label>}
          <Button disabled={!preview.employee.confirmado||!insurance||(preview.empeora&&!risk)||busy} onClick={apply}>Registrar traslado</Button>
        </div>}
        {data?.transfers.filter(t=>matches(t,filters)||matches({...t,local:t.origen},filters)).map(t=><div key={t.employee_id+t.fecha} className="flex text-xs items-center gap-2"><span className="flex-1">{t.nombre} · {t.fecha} · {t.origen} → {t.local}</span><Button size="sm" variant="outline" onClick={async()=>{if(!window.confirm('¿Retirar traslado?'))return;try{await api.removeTransfer(t.employee_id,t.fecha);load()}catch(e:any){toast.error(e.message)}}}>Retirar</Button></div>)}
      </Card>
    </>}
  </div>
}
