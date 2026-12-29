import React,{useEffect,useState} from 'react';
import {motion,useReducedMotion} from 'framer-motion';
import {Users,Wallet,PiggyBank,CalendarCheck2,ChevronRight,type LucideIcon} from 'lucide-react';
import {SPRING_TAB} from '../lib/motion';
import {Bar,BarChart,CartesianGrid,ResponsiveContainer,Tooltip,XAxis,YAxis} from 'recharts';
import {api} from '../lib/api';
import {formatARS,formatMillions} from '../lib/utils';
import type {GlobalFilters,KpiResponse,ModuleId} from '../types/rrhh';
import type {PlannerWeek} from '../types/planner';
import {Badge,Button,Card,InfoTip,Select,Skeleton} from '../components/ui/primitives';
import {mondayISO,matches} from '../components/PlannerCoverage';
import {groupCoverage,percent,summarizeCoverage} from '../lib/coverageMetrics';
import {DashboardProvisionCards} from '../components/BranchProvisionCards';
import {DashboardLaborBreakdown,BranchSalaryDistribution} from '../components/DashboardFinancialSummary';
import {BirthdayCardSettings} from '../components/BirthdayCardSettings';
import {BranchMultiSelect,BRANCHES} from '../components/BranchMultiSelect';
import {LegajoQualityPanel,useLegajoQuality} from '../components/LegajoQualityPanel';

const todayISO=()=>{const p=new Intl.DateTimeFormat('en',{timeZone:'America/Argentina/Buenos_Aires',year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(new Date());return ['year','month','day'].map(k=>p.find(x=>x.type===k)?.value).join('-')};
const fmt=(n:number)=>n.toLocaleString('es-AR',{maximumFractionDigits:1});
const pct=(n:number|null)=>n===null?'—':fmt(n)+'%';
const cash=(n:number|null|undefined)=>n==null?'—':formatMillions(n);
const shortDate=(d?:string)=>d?d.split('-').reverse().join('/'):'Sin definir';
type ExtendedKpis=KpiResponse&{
  por_registracion?:{situacion:string;headcount:number;masa_mensual:number}[];
  cumpleanos_mes?:unknown[];sin_fecha_nacimiento?:number;
};
function Metric({label,value,caption,tip,cta,icon:Icon,accent,index,onClick}:{
 label:string;value:string|number;caption:string;tip:string;cta:string;icon:LucideIcon;accent:string;index:number;onClick:()=>void;
}){
  const reduced=useReducedMotion();
  return <motion.div className="min-w-0 h-full" initial={reduced?false:{opacity:0,y:8}} animate={{opacity:1,y:0}} transition={reduced?{duration:0}:{delay:index*.04,duration:.18}}>
    <Card className="group relative h-full p-4 min-w-0 transition-all duration-150 hover:-translate-y-0.5 hover:border-blue-500/50 hover:shadow-lg motion-reduce:transform-none">
      <div className="relative z-10 flex justify-between items-start gap-2 pointer-events-none">
        <div className="flex items-center gap-1 text-xs font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">
          {label}<span className="pointer-events-auto"><InfoTip title={label} text={tip} position="bottom" align={index===3?'right':'left'}/></span>
        </div>
        <div className={'flex h-9 w-9 items-center justify-center shrink-0 rounded-xl transition-transform group-hover:scale-105 motion-reduce:transform-none '+accent}><Icon className="h-5 w-5"/></div>
      </div>
      <p className="mt-2 text-2xl font-extrabold tabular-nums break-words">{value}</p>
      <div className="mt-1 flex flex-wrap items-center justify-between gap-1 text-xs text-slate-500"><span>{caption}</span><span className="inline-flex items-center gap-0.5 font-semibold text-blue-600 dark:text-blue-400">{cta}<ChevronRight size={12}/></span></div>
      <button type="button" aria-label={label+' · '+cta} onClick={onClick} className="absolute inset-0 rounded-2xl cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-500"/>
    </Card>
  </motion.div>;
}
function CoverageExecutive({plan,error,filters,onNavigate}:{plan:PlannerWeek|null;error:boolean;filters:GlobalFilters;onNavigate:()=>void}){
  const [week,setWeek]=useState(false);
  const reduced=useReducedMotion();
  const today=todayISO();
  const slots=plan?.coverage.filter(c=>matches(c,filters)&&(week||c.fecha===today))||[];
  const total=summarizeCoverage(slots),groups=groupCoverage(slots);
  const conf=percent(total.confirmedMinutes,total.minutes);
  const proj=percent(total.projectedMinutes,total.minutes);
  const green=conf??0,amber=Math.max(0,(proj??0)-green),red=Math.max(0,100-green-amber);
  const pending=plan?new Set(plan.pending.filter(p=>matches(p,filters)&&(week||p.fecha===today)).map(p=>p.employee_id)).size:0;
  const excluded=plan?.roster?.filter(r=>matches(r,filters)&&r.estado!=='habilitado').length||0;
  return <Card className="space-y-3 p-5">
    <div className="flex flex-wrap items-start justify-between gap-2"><div><h2 className="text-base font-bold flex items-center gap-1">Cobertura operativa <InfoTip title="Cobertura operativa" text="Porcentaje del tiempo operativo que alcanza los mínimos simultáneos por área. Cuenta los turnos válidos y refuerzos aprobados. No representa asistencia fichada." position="bottom"/></h2><p className="text-xs text-slate-500">Mínimos simultáneos · planificación, no asistencia real</p></div><Button size="sm" variant="outline" onClick={onNavigate}>Abrir planificación →</Button></div>
    <div className="inline-flex flex-wrap gap-1 rounded-xl border border-slate-200 bg-slate-100/80 p-1 dark:border-slate-800 dark:bg-slate-900/70">
      {([{week:false,label:'Hoy '+shortDate(today)},{week:true,label:'Semana '+shortDate(mondayISO(today)).slice(0,5)}]).map(tab=>{
        const active=week===tab.week;
        return <button key={String(tab.week)} type="button" aria-pressed={active} onClick={()=>setWeek(tab.week)} className={'relative rounded-lg px-3 py-1.5 text-xs font-semibold cursor-pointer '+(active?'text-white':'text-slate-600 dark:text-slate-300')}>
          {active&&<motion.span layoutId="executive-coverage-pill" transition={reduced?{duration:0}:SPRING_TAB} className="absolute inset-0 rounded-lg bg-blue-600 shadow-sm"/>}<span className="relative z-10">{tab.label}</span>
        </button>;
      })}
    </div>
    {!plan?<p className="text-sm text-slate-500">{error?'No se pudo consultar la planificación.':'Consultando planificación…'}</p>:<>
      {plan.extras_error&&<p className="text-xs text-amber-600 dark:text-amber-300">Cobertura parcial: no se pudieron verificar todos los refuerzos aprobados.</p>}
      {excluded>0&&<p className="text-xs text-amber-600 dark:text-amber-300">{excluded} registros no habilitados en el padrón de planificación.</p>}
      {!total.minutes?<p className="text-sm text-slate-500">Sin mínimos operativos para este período y selección; no se calcula un porcentaje.</p>:<>
        <div className="grid grid-cols-2 gap-3"><div><p className="text-xs text-slate-500">Mínimo confirmado</p><b className="text-2xl text-emerald-600 dark:text-emerald-400">{pct(conf)}</b></div><div><p className="text-xs text-slate-500">Mínimo proyectado</p><b className="text-2xl text-blue-600 dark:text-blue-400">{pct(proj)}</b></div></div>
        <div className="flex h-3 overflow-hidden rounded-full bg-slate-200 dark:bg-slate-800" aria-label="Distribución de cobertura"><div style={{width:green+'%'}} className="bg-emerald-500"/><div style={{width:amber+'%'}} className="bg-amber-400"/><div style={{width:red+'%'}} className="bg-rose-500"/></div>
        <div className="flex flex-wrap gap-x-3 gap-y-1 text-xs"><span className="text-emerald-600 dark:text-emerald-400">{pct(green)} confirmado</span><span className="text-amber-600 dark:text-amber-400">{pct(amber)} por validar</span><span className="text-rose-600 dark:text-rose-400">{pct(red)} déficit previsto</span></div>
        <div className="grid grid-cols-2 gap-2 text-sm"><div><b>{fmt(total.missingProjectedHours)} h-persona</b><p className="text-xs text-slate-500">Faltantes previstas</p></div><div><b>{groups.filter(g=>g.peakProjected>0).length}/{groups.length}</b><p className="text-xs text-slate-500">Áreas en déficit previsto</p></div></div>
        {filters.local==='Todas'&&<div className="grid gap-2 sm:grid-cols-2">{[...new Set(slots.map(c=>c.local))].sort().map(local=>{const sub=summarizeCoverage(slots.filter(c=>c.local===local));const c=percent(sub.confirmedMinutes,sub.minutes)??0;const p=percent(sub.projectedMinutes,sub.minutes)??0;return <div key={local} className="rounded-lg border border-slate-200 p-2 dark:border-slate-800"><div className="flex justify-between gap-2 text-xs"><b>{local}</b><span>{pct(c)} confirmado</span></div><div className="mt-1.5 flex h-1.5 overflow-hidden rounded-full bg-slate-200 dark:bg-slate-800"><div className="bg-emerald-500" style={{width:c+'%'}}/><div className="bg-amber-400" style={{width:Math.max(0,p-c)+'%'}}/><div className="bg-rose-500" style={{width:Math.max(0,100-p)+'%'}}/></div></div>})}</div>}
        <p className="text-xs text-slate-500">{pending} trabajadores con turnos pendientes. Incluye vacaciones, ausencias y extras aprobadas válidas; el detalle se consulta en planificación.</p>
      </>}
    </>}
  </Card>;
}

export function DashboardPage({filters,onNavigate,onOpenEmployee,anonymize=false}:{
 filters:GlobalFilters;onNavigate:(m:ModuleId)=>void;onOpenEmployee:(id:string)=>void;anonymize?:boolean;
}){
 const [dotBranches,setDotBranches]=useState<string[]|null>(null);
 const [staff,setStaff]=useState<{headcount:number;por_unidad:{unidad:string;headcount:number;personas:{id:string;nombre:string;local:string}[]}[]}|null>(null);
 const [staffError,setStaffError]=useState(false);
 const [data,setData]=useState<ExtendedKpis|null>(null);
 const [prod,setProd]=useState<any>(null);
 const [plan,setPlan]=useState<PlannerWeek|null>(null);
 const [sacDates,setSacDates]=useState<any>(null);
 const [error,setError]=useState({kpis:false,plan:false,prod:false});
 const [regFilter,setRegFilter]=useState('Todas');
 const [financial,setFinancial]=useState<ExtendedKpis|null>(null);
 const [financialError,setFinancialError]=useState(false);
 const [revision,setRevision]=useState(0);
 const quality=useLegajoQuality(filters,revision);
 const scope=JSON.stringify([filters.razon_social,filters.local,filters.unidad]);
 useEffect(()=>{setDotBranches(null)},[filters.razon_social,filters.local,filters.unidad]);
 useEffect(()=>{
   let active=true;setStaff(null);setStaffError(false);
   api.getStaffByUnit(filters,dotBranches).then(r=>{if(active)setStaff(r)}).catch(()=>{if(active)setStaffError(true)});
   return()=>{active=false};
 },[scope,revision,dotBranches]);
 const staffBranches=BRANCHES.filter(b=>(filters.local==='Todas'||b===filters.local)&&(filters.razon_social==='Todas'||(['Entrada','Savio'].includes(b)?'Misión':'Il Comendatori')===filters.razon_social));
 useEffect(()=>{
   let active=true;setData(null);setProd(null);setPlan(null);setSacDates(null);setError({kpis:false,plan:false,prod:false});
   api.getKpis(filters).then(r=>{if(active)setData(r)}).catch(()=>{if(active)setError(e=>({...e,kpis:true}))});
   api.getPlannerWeek(mondayISO()).then(r=>{if(active)setPlan(r)}).catch(()=>{if(active)setError(e=>({...e,plan:true}))});
   api.getProductivitySummary(filters,true).then(r=>{if(active)setProd(r)}).catch(()=>{if(active)setError(e=>({...e,prod:true}))});
   api.getSacDates().then(r=>{if(active)setSacDates(r)}).catch(()=>{});
   return()=>{active=false};
 },[scope,revision]);
 useEffect(()=>{
   let active=true;setFinancial(null);setFinancialError(false);
   if(regFilter!=='Todas')api.getKpis({...filters,situacion_registral:regFilter}).then(r=>{if(active)setFinancial(r)}).catch(()=>{if(active)setFinancialError(true)});
   return()=>{active=false};
 },[scope,regFilter,revision]);
 const canSeeRegistral=filters.role!=='Supervisor de Área';
 const fin=regFilter==='Todas'||!canSeeRegistral?data:financial;
 return <div className="space-y-5">
   <div className="flex flex-wrap justify-between gap-3 items-end"><div><h1 className="text-2xl font-extrabold tracking-tight">Resumen Ejecutivo</h1><p className="text-sm text-slate-500">RRHH · {shortDate(todayISO())} · {filters.razon_social==='Todas'?'Todas las razones sociales':filters.razon_social} · {filters.local==='Todas'?'Todas las sucursales':filters.local}{filters.unidad==='Todas'?'':' · '+filters.unidad}</p></div><div className="flex gap-2"><Button size="sm" variant="outline" onClick={()=>setRevision(n=>n+1)}>Actualizar</Button><Button size="sm" variant="outline" onClick={()=>onNavigate('alerts')}>Ver alertas →</Button></div></div>
   {error.kpis?<Card className="p-4 text-sm text-amber-600">No se pudieron consultar los indicadores generales. Pulsá Actualizar para reintentar.</Card>:data?<div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
     <Metric label="Dotación activa" tip="Cantidad de trabajadores activos incluidos en nómina según los filtros seleccionados." cta="Ver legajos" icon={Users} accent="bg-blue-100 text-blue-600 dark:bg-blue-500/15 dark:text-blue-400" index={0} value={data.headcount} caption="Personal incluido en nómina y KPIs" onClick={()=>onNavigate('employees')}/>
     <Metric label="Masa salarial mensual" tip="Suma del sueldo previsto del personal activo, calculada con el calendario de pagos del mes. No incluye cargas ni reservas." cta="Ver salarios" icon={Wallet} accent="bg-emerald-100 text-emerald-600 dark:bg-emerald-500/15 dark:text-emerald-400" index={1} value={data.por_sucursal.some(r=>(r.sueldos_con_base??0)>0)?cash(data.masa_salarial_mensual):'—'} caption={data.mes_proyeccion_nomina||'Proyección del mes'} onClick={()=>onNavigate('payroll')}/>
     <Metric label="Costo laboral mensual" tip="Costo estimado de sueldo, SAC, contribuciones aplicables, ART informada y plus vacacional. La reserva de liquidez de vacaciones se muestra separada." cta="Ver provisiones" icon={PiggyBank} accent="bg-amber-100 text-amber-600 dark:bg-amber-500/15 dark:text-amber-400" index={2} value={cash(data.costos_y_provisiones?data.costos_y_provisiones.costos.costo_total_mensual:data.costo_laboral_mensual)} caption="Sueldo, SAC, cargas, ART informada y plus" onClick={()=>onNavigate('payroll')}/>
     <Metric label="Vacaciones pendientes" tip="Solicitudes de vacaciones pendientes de resolución. El módulo de vacaciones muestra el detalle y el calendario." cta="Ver vacaciones" icon={CalendarCheck2} accent="bg-violet-100 text-violet-600 dark:bg-violet-500/15 dark:text-violet-400" index={3} value={data.vacaciones_pendientes} caption="Solicitudes pendientes de resolución" onClick={()=>onNavigate('vacations')}/>
   </div>:<div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">{[0,1,2,3].map(i=><Skeleton key={i} className="h-28 w-full"/>)}</div>}
   <div className="grid gap-4 xl:grid-cols-2">
     <LegajoQualityPanel data={quality.data} error={quality.error} retry={quality.retry} compact onNavigate={()=>onNavigate('employees')}/>
     <CoverageExecutive plan={plan} error={error.plan} filters={filters} onNavigate={()=>onNavigate('schedule')}/>
   </div>
   <Card className="p-4"><div className="flex flex-wrap items-center justify-between gap-2"><h3 className="text-sm font-bold">Dotación por unidad de negocio</h3><div className="flex flex-wrap gap-2"><BranchMultiSelect options={staffBranches} value={dotBranches} onChange={setDotBranches}/><Button size="sm" variant="outline" onClick={()=>onNavigate('employees')}>Ver personal →</Button></div></div>
   <p className="mt-1 text-xs text-slate-500">Sucursal principal · selección independiente dentro de los filtros generales.</p>
   {staff?<div className="mt-3 grid gap-x-5 gap-y-2 sm:grid-cols-2 xl:grid-cols-3">{[...staff.por_unidad].sort((a,b)=>b.headcount-a.headcount).map(r=><details key={r.unidad} className="rounded-md p-1"><summary className="cursor-pointer text-xs"><span>{r.unidad}</span><b className="float-right">{r.headcount}</b><div className="mt-1 h-1.5 rounded-full overflow-hidden bg-slate-100 dark:bg-slate-800"><div className="h-full rounded-full bg-blue-500" style={{width:(staff.headcount?100*r.headcount/staff.headcount:0)+'%'}}/></div></summary><div className="mt-2 space-y-1">{r.personas.map(e=><button type="button" key={e.id} className="block w-full text-left text-xs text-blue-500 rounded p-1 hover:bg-blue-500/10" onClick={()=>onOpenEmployee(e.id)}>{anonymize?'Trabajador '+e.id:e.nombre} · {e.local} →</button>)}</div></details>)}</div>:<p className="mt-2 text-xs text-slate-500">{staffError?'No se pudo consultar la dotación. Pulsá Actualizar.':'Consultando dotación…'}</p>}
   {staff?.headcount===0&&<p className="text-xs text-slate-500 mt-2">Sin trabajadores en la selección.</p>}</Card>
   {/* Widget Cumpleaños del Mes (con emoji 🎂) */}
   {data&&(()=>{
     const birthdays:any[]=(data.cumpleanos_mes||[]) as any[];
     const sinFn:number=data.sin_fecha_nacimiento||0;
     const mesActual=new Intl.DateTimeFormat('es-AR',{month:'long'}).format(new Date());
     const mesLabel=mesActual.charAt(0).toUpperCase()+mesActual.slice(1);
     return (
       <Card className="p-4 sm:p-5 border-violet-500/25 bg-gradient-to-r from-violet-500/[0.04] via-transparent to-pink-500/[0.04]">
         <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
           <div className="flex items-center gap-2.5">
             <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-violet-500/15 text-lg">
               🎂
             </div>
             <div>
               <h3 className="flex items-center gap-1.5 text-sm font-bold text-slate-900 dark:text-white">
                 <span>🎂 Cumpleaños de {mesLabel} ({birthdays.length})</span>
                 <InfoTip
                   title="Agenda de Cumpleaños del Mes"
                   text="Muestra automáticamente a los trabajadores activos que cumplen años este mes según su fecha de nacimiento cargada en Legajos Digitales."
                   align="left"
                   position="bottom"
                 />
               </h3>
               <p className="text-xs text-slate-500">
                 Para no olvidarte de saludar a nadie del equipo
                 {sinFn>0?` · ${sinFn} trabajador${sinFn===1?'':'es'} sin fecha cargada`:''}
                 {` · Anticipos en circulación: ${formatARS(data.anticipos_en_circulacion)}`}
               </p>
             </div>
           </div>
           <div className="flex flex-wrap gap-2">
             <Button size="sm" variant="outline" onClick={()=>onNavigate('employees')}>Completar fechas →</Button>
             <Button size="sm" variant="outline" onClick={()=>onNavigate('monitor')}>Documentación →</Button>
             <Button size="sm" variant="outline" onClick={()=>onNavigate('requests')}>Solicitudes →</Button>
           </div>
         </div>

         <BirthdayCardSettings/>
         {birthdays.length===0?(
           <div className="rounded-xl border border-dashed border-slate-200 px-4 py-3 text-xs text-slate-500 dark:border-slate-800">
             No hay cumpleaños registrados para {mesActual} en los filtros seleccionados.
             {sinFn>0&&' Carga las fechas de nacimiento en Legajos Digitales → Personales para que aparezcan aquí.'}
           </div>
         ):(
           <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-4">
             {birthdays.map((b)=>{
               const proximo=!b.es_hoy&&b.dias_faltantes>0&&b.dias_faltantes<=7;
               return (
                 <button
                   key={b.id}
                   type="button"
                   onClick={()=>onOpenEmployee(b.id)}
                   className={`w-full text-left rounded-xl border p-3 text-xs transition-all duration-150 hover:-translate-y-0.5 hover:shadow-md cursor-pointer ${
                     b.es_hoy
                       ?'border-pink-500/50 bg-pink-500/10'
                       :proximo
                       ?'border-violet-500/40 bg-violet-500/[0.06]'
                       :'border-slate-200 bg-white/80 dark:border-slate-800 dark:bg-slate-900/60'
                   }`}
                 >
                   <div className="flex items-center justify-between gap-2">
                     <span className="font-mono text-sm font-extrabold text-violet-600 dark:text-violet-400">
                       🎂 {String(b.dia).padStart(2,'0')}/{String(b.mes).padStart(2,'0')}
                     </span>
                     {b.es_hoy?(
                       <Badge variant="danger" className="animate-pulse">🎉 ¡HOY!</Badge>
                     ):proximo?(
                       <Badge variant="primary">En {b.dias_faltantes}d</Badge>
                     ):b.dias_faltantes<0?(
                       <Badge variant="outline">Pasó</Badge>
                     ):(
                       <Badge variant="outline">En {b.dias_faltantes}d</Badge>
                     )}
                   </div>
                   <div className="mt-1.5 font-bold text-slate-900 dark:text-white">
                     {anonymize?`Trabajador ${b.id}`:b.nombre}
                     {!anonymize&&b.apodo?` (“${b.apodo}”)`:''}
                   </div>
                   <div className="mt-0.5 text-[11px] text-slate-500">
                     {b.local} · {b.razon_social}{b.edad_que_cumple?` · Cumple ${b.edad_que_cumple}`:''}
                   </div>
                 </button>
               );
             })}
           </div>
         )}
       </Card>
     );
   })()}
   <div className="space-y-3">
     <div className="flex flex-wrap justify-between items-end gap-2"><div><h2 className="text-lg font-bold">Indicadores financieros</h2><p className="text-xs text-slate-500">La selección registral afecta únicamente esta sección.</p></div><div className="flex flex-wrap gap-2">{canSeeRegistral&&<Select value={regFilter} onChange={e=>setRegFilter(e.target.value)}>
       <option value="Todas">Todas las situaciones registrales</option><option value="Formal (En blanco)">En blanco registrado</option><option value="Blanco (provisional Excel)">Blanco (Excel)</option><option value="Informal (En negro)">En negro registrado</option><option value="Negro (provisional Excel)">Negro (Excel)</option><option value="Mixto (Recibo + Adicional)">Mixto</option><option value="Pendiente de confirmar">Pendiente</option>
     </Select>}<Button size="sm" variant="outline" onClick={()=>onNavigate('payroll')}>Ir a Salarios →</Button></div></div>
     {fin?<><DashboardLaborBreakdown data={fin}/><BranchSalaryDistribution data={fin}/></>:<p className="text-sm text-slate-500">{financialError||error.kpis?'Finanzas sin datos disponibles.':'Consultando finanzas…'}</p>}
     {canSeeRegistral&&fin&&<Card className="space-y-3 p-4"><div className="flex flex-wrap justify-between gap-2"><div><h3 className="text-sm font-bold">Ahorro previsto por sucursal</h3><p className="text-xs text-slate-500">SAC, cargas patronales y reserva vacacional; importes de referencia, no saldos ahorrados.</p></div><Button size="sm" variant="outline" onClick={()=>onNavigate('payroll')}>Gestionar ahorro →</Button></div>
       {sacDates&&<p className="text-xs text-slate-500">Calendario SAC {sacDates.year}: junio {shortDate(sacDates.current?.junio)} · diciembre {shortDate(sacDates.current?.diciembre)}{sacDates.pendiente_enero?' · fechas por confirmar':''}</p>}
       <DashboardProvisionCards filters={filters} month={fin.mes_proyeccion_nomina} regFilter={regFilter} anonymize={anonymize}/>
     </Card>}
     {canSeeRegistral&&data?.por_registracion&&<Card className="p-4"><h3 className="text-sm font-bold">Situación registral · dotación total</h3><div className="mt-3 grid gap-2 sm:grid-cols-2 xl:grid-cols-3">{data.por_registracion.map(r=><div key={r.situacion} className="rounded-lg border border-slate-200 p-3 dark:border-slate-800"><p className="text-xs text-slate-500">{r.situacion}</p><b className="text-lg tabular-nums">{r.headcount}</b><div className="mt-2 h-1.5 rounded-full bg-slate-100 dark:bg-slate-800"><div className="h-full rounded-full bg-blue-500" style={{width:(data.headcount?100*r.headcount/data.headcount:0)+'%'}}/></div></div>)}</div></Card>}
   </div>
   <Card className="p-4 space-y-3"><div className="flex flex-wrap items-start justify-between gap-2"><div><h2 className="text-base font-bold">Productividad y ausentismo</h2><p className="text-xs text-slate-500">Historial de registros reales de Productividad (no solicitudes planificadas).</p></div><Button size="sm" variant="outline" onClick={()=>onNavigate('productivity')}>Ver productividad →</Button></div>
     {!prod?<p className="text-sm text-slate-500">{error.prod?'No se pudo consultar productividad.':'Consultando productividad…'}</p>:<>
       <div className="grid grid-cols-2 gap-3 text-sm"><div><p className="text-xs text-slate-500">Horas extra aprobadas · historial</p><b>{prod.registros_horas_extra?fmt(prod.macro.horas_extra_aprobadas)+' h':'Sin registros'}</b><p className="text-xs text-slate-500">{prod.registros_horas_extra?formatARS(prod.macro.costo_horas_extra_total_ars):'—'}</p></div><div><p className="text-xs text-slate-500">Ausentismo · historial</p><b>{prod.registros_ausentismo?fmt(prod.macro.horas_ausentismo_total)+' h':'Sin registros'}</b><p className="text-xs text-slate-500">{prod.registros_ausentismo?formatARS(prod.macro.costo_ausentismo_total_ars):'—'}</p></div></div>
       {!!prod.tendencia_mensual?.length&&<div className="h-56"><ResponsiveContainer width="100%" height="100%"><BarChart data={prod.tendencia_mensual}><CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,.15)"/><XAxis dataKey="mes" tick={{fontSize:11}}/><YAxis tick={{fontSize:11}} tickFormatter={v=>'$'+Math.round(Number(v)/1000)+'k'}/><Tooltip formatter={v=>formatARS(Number(v))}/><Bar dataKey="costo_horas_extra_ars" name="Horas extra" fill="#2563eb" radius={[4,4,0,0]}/><Bar dataKey="costo_ausentismo_ars" name="Ausentismo" fill="#f43f5e" radius={[4,4,0,0]}/></BarChart></ResponsiveContainer></div>}
     </>}
   </Card>
 </div>;
}
