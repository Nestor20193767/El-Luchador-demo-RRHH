import React,{useEffect,useState} from 'react';
import {Cell,Pie,PieChart,ResponsiveContainer,Tooltip} from 'recharts';
import {api} from '../lib/api';
import type {GlobalFilters} from '../types/rrhh';
import type {LegajoQuality,LegajoQualityRow} from '../types/legajoQuality';
import {Badge,Button,Card,InfoTip,RichTooltip} from './ui/primitives';

export type LegajoFilter = string;
const colors=['#2563eb','#f59e0b','#10b981','#f43f5e','#8b5cf6','#06b6d4','#f97316','#64748b','#ec4899','#84cc16','#6366f1','#14b8a6','#a855f7'];
const percent=(n:number,d:number)=>d?new Intl.NumberFormat('es-AR',{maximumFractionDigits:1}).format(100*n/d)+'%':'—';
export function useLegajoQuality(filters:GlobalFilters,revision=0){
  const [state,setState]=useState<{key:string;data:LegajoQuality|null;error:boolean}>({key:'',data:null,error:false});
  const [retry,setRetry]=useState(0);
  const key=JSON.stringify([filters.razon_social,filters.local,filters.unidad,revision,retry]);
  useEffect(()=>{
    let alive=true;
    api.getLegajoQuality(filters).then(data=>{if(alive)setState({key,data,error:false})})
      .catch(()=>{if(alive)setState({key,data:null,error:true})});
    return()=>{alive=false};
  },[key]);
  return {data:state.key===key?state.data:null,error:state.key===key&&state.error,retry:()=>setRetry(n=>n+1)};
}
export function LegajoStatus({row,excluded,available}:{row?:LegajoQualityRow;excluded?:boolean;available:boolean}){
  if(!available)return <span className="text-xs text-slate-500">Sin verificar</span>;
  if(excluded)return <Badge variant="warning">Revisar padrón</Badge>;
  if(!row)return <span className="text-xs text-slate-500">Fuera del alcance</span>;
  return <span className="inline-flex flex-wrap items-center gap-1.5">
    <Badge variant={row.estado==='completo'?'success':'warning'}>{row.estado==='completo'?'Completo':row.estado==='sin_verificar'?'Sin verificar':row.pendientes.length+' pendientes'}</Badge>
    {!!row.alertas.length&&<Badge variant="warning">Por vencer</Badge>}
    {row.estado==='pendiente'&&row.sin_verificar_documentos&&<Badge variant="outline">Docs. sin verificar</Badge>}
  </span>;
}
export function matchesLegajoFilter(row:LegajoQualityRow|undefined,excluded:boolean,filter:LegajoFilter){
  if(filter==='Todos')return true;
  if(filter==='excluidos')return excluded;
  if(!row)return false;
  if(filter==='por_vencer')return row.alertas.length>0;
  if(filter==='vencidos')return row.documentos_vencidos>0;
  if(filter==='sin_verificar')return row.estado==='sin_verificar';
  if(filter==='completo'||filter==='pendiente')return row.estado===filter;
  return row.pendientes.some(i=>i.categoria===filter);
}
export function LegajoQualityPanel({data,error,retry,filter,onFilter,onNavigate,onBranch,onEmployee,compact=false,employeeNames}:{
 data:LegajoQuality|null;error:boolean;retry:()=>void;filter?:LegajoFilter;onFilter?:(v:LegajoFilter)=>void;onNavigate?:()=>void;onBranch?:(b:string)=>void;onEmployee?:(id:string)=>void;compact?:boolean;employeeNames?:Record<string,string>;
}){
  const metrics=data?[
    {key:'Todos',title:'Trabajadores evaluados',value:data.total,color:'text-blue-600 dark:text-blue-400'},
    {key:'completo',title:'Legajos completos',value:data.completos,color:'text-emerald-600 dark:text-emerald-400'},
    {key:'pendiente',title:'Con pendientes',value:data.pendientes,color:'text-amber-600 dark:text-amber-400'},
    {key:'sin_verificar',title:'Sin verificar',value:data.sin_verificar,color:'text-slate-500'},
  ]:[];
  return <Card className="space-y-4 p-4 sm:p-5">
    <div className="flex flex-wrap items-start justify-between gap-2">
      <div><h2 className="text-base font-bold">{compact?'Estado de legajos digitales':'Indicadores de legajos digitales'}</h2><p className="text-xs text-slate-500">Padrón activo · filtros generales · control administrativo, no certificación legal.</p></div>
      {onNavigate&&<Button size="sm" variant="outline" onClick={onNavigate}>Ir a Legajos Digitales →</Button>}
    </div>
    {!data?<div className="flex items-center gap-3 text-sm text-slate-500">{error?'No se pudo consultar el estado de los legajos.':'Consultando legajos…'}{error&&<Button size="sm" variant="outline" onClick={retry}>Reintentar</Button>}</div>:<>
      <div className="grid gap-2 grid-cols-2 xl:grid-cols-4">
        {metrics.map(m=><button key={m.key} type="button" disabled={!onFilter&&!onNavigate} onClick={()=>onFilter?onFilter(m.key):onNavigate?.()} className={'min-w-0 rounded-xl border p-3 text-left transition-colors '+(filter===m.key?'border-blue-500 bg-blue-500/5':'border-slate-200 dark:border-slate-800 hover:border-blue-400')}>
          <p className="text-xs text-slate-500">{m.title}</p><p className={'mt-1 text-2xl font-bold tabular-nums '+m.color}>{m.value}</p>
          <p className="text-xs text-slate-500">{m.key==='Todos'?'Activos con identidad distinguible':percent(m.value,data.total)}</p>
        </button>)}
      </div>
      {(!data.documentos_disponibles||data.registros_excluidos>0)&&<div className="rounded-lg border border-amber-500/30 bg-amber-500/[0.07] p-3 text-xs text-amber-700 dark:text-amber-300">
        {!data.documentos_disponibles&&<p>No se pudo verificar toda la documentación. Los pendientes conocidos se conservan y ningún legajo sin verificar aparece como completo. La categoría Sin verificar incluye solo legajos sin otros pendientes detectados.</p>}
        {!!data.registros_excluidos&&<p>{data.registros_excluidos} registros provisionales, sin identificar o duplicados fuera del total. {onFilter&&<button type="button" className="underline font-semibold" onClick={()=>onFilter('excluidos')}>Ver registros</button>}</p>}
      </div>}
      <div className="flex flex-wrap items-center gap-3 text-xs">
        <button type="button" disabled={!onFilter&&!onNavigate} onClick={()=>onFilter?onFilter('vencidos'):onNavigate?.()} className="rounded-lg border border-rose-500/30 px-3 py-1 text-rose-600 dark:text-rose-400">{data.documentos_vencidos} documentos vencidos</button>
        <span className="text-slate-500">{data.fecha.split('-').reverse().join('/')} · {data.observaciones} observaciones</span>
        <button type="button" disabled={!onFilter&&!onNavigate} onClick={()=>onFilter?onFilter('por_vencer'):onNavigate?.()} className="rounded-lg border border-amber-500/30 px-3 py-1 text-amber-700 dark:text-amber-300">{data.por_vencer} trabajadores con documentos próximos a vencer</button>
      </div>
      {compact?<div className="flex h-2 rounded-full overflow-hidden bg-slate-100 dark:bg-slate-800" role="img" aria-label={`${data.completos} completos, ${data.pendientes} pendientes, ${data.sin_verificar} sin verificar sin otro pendiente`}>
        {[[data.completos,'#10b981'],[data.pendientes,'#f59e0b'],[data.sin_verificar,'#64748b']].map(([n,c])=>Number(n)>0&&<div key={String(c)} style={{flex:Number(n),backgroundColor:String(c)}}/>)}
      </div>:<>
        <div className="grid items-center gap-4 lg:grid-cols-[minmax(230px,1fr)_minmax(0,2fr)]">
          <div>
            <h3 className="flex items-center gap-1.5 font-semibold text-sm">
              Tipos de pendientes
              <InfoTip
                title="¿Qué significan estos porcentajes?"
                text="Cada porcentaje representa qué parte del total de observaciones administrativas corresponde a ese tema (una misma persona puede tener más de un dato pendiente). Pasa el cursor o toca cualquier categoría para ver quiénes están afectados y qué les falta."
                align="left"
                position="bottom"
              />
            </h3>
            {data.observaciones>0?<div className="relative h-56"><ResponsiveContainer width="100%" height="100%"><PieChart><Pie data={data.categorias} nameKey="label" dataKey="items" innerRadius="59%" outerRadius="85%" paddingAngle={2} onClick={(entry:any)=>entry?.key&&onFilter?.(filter===entry.key?'Todos':entry.key)}>{data.categorias.map((c,i)=><Cell key={c.key} fill={colors[i%colors.length]} stroke="transparent" className="cursor-pointer"/>)}</Pie><Tooltip content={({active,payload}:any)=>{
              if(!active||!payload?.length)return null;
              const cat=payload[0].payload;
              const affected=data.items.filter(r=>r.pendientes.some(p=>p.categoria===cat.key));
              const details=Array.from(new Set(affected.flatMap(r=>r.pendientes.filter(p=>p.categoria===cat.key).map(p=>p.detalle))));
              return <div className="max-w-[260px] rounded-xl border border-blue-400/35 bg-[#172033] p-2.5 text-xs text-slate-100 shadow-2xl">
                <div className="font-bold text-blue-300">{cat.label} · {percent(cat.items,data.observaciones)}</div>
                <div className="mt-0.5 text-[11px] text-slate-300">{cat.items} observaciones en {cat.trabajadores} trabajador{cat.trabajadores===1?'':'es'}</div>
                {details.length>0&&<div className="mt-1 text-[10px] text-amber-300">{details.slice(0,2).join(' · ')}</div>}
                {affected.length>0&&<div className="mt-1.5 border-t border-slate-700 pt-1 text-[10px] text-slate-300">
                  {affected.slice(0,4).map(r=>employeeNames?.[r.employee_id]||r.employee_id).join(', ')}
                  {affected.length>4?` + ${affected.length-4} más`:''}
                </div>}
              </div>;
            }}/></PieChart></ResponsiveContainer><div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center"><b className="text-2xl">{data.observaciones}</b><span className="text-xs text-slate-500">observaciones</span></div></div>:<p className="p-5 text-sm text-slate-500">{data.documentos_disponibles?'No hay observaciones en el alcance seleccionado.':'No hay observaciones verificadas.'}</p>}
          </div>
          <div className="space-y-1"><p className="text-xs text-slate-500">Pasa el cursor o toca una categoría para ver quiénes tienen esa observación y qué les falta (clic para filtrar la tabla).</p>
            {data.categorias.map((c,i)=>{
              const affected=data.items.filter(r=>r.pendientes.some(p=>p.categoria===c.key));
              const detailCounts=affected.flatMap(r=>r.pendientes.filter(p=>p.categoria===c.key).map(p=>p.detalle)).reduce<Record<string,number>>((acc,d)=>{acc[d]=(acc[d]||0)+1;return acc;},{});
              const tipBody=<div className="space-y-1.5">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-bold text-white">{c.label}</span>
                  <Badge variant="warning">{percent(c.items,data.observaciones)}</Badge>
                </div>
                <div className="text-[11px] text-blue-300">{c.items} observaci{c.items===1?'ón':'ones'} en {c.trabajadores} trabajador{c.trabajadores===1?'':'es'}</div>
                <div className="space-y-0.5 text-[11px] text-amber-200">
                  {Object.entries(detailCounts).slice(0,3).map(([d,n])=><div key={d}>• {d} ({n})</div>)}
                </div>
                <div className="border-t border-slate-700/80 pt-1.5 text-[11px] text-slate-300">
                  <div className="mb-0.5 text-[10px] font-bold uppercase text-slate-400">Trabajadores afectados:</div>
                  {affected.slice(0,6).map(r=><div key={r.employee_id} className="truncate">• {employeeNames?.[r.employee_id]||r.employee_id} <span className="text-slate-400">({r.local})</span></div>)}
                  {affected.length>6&&<div className="text-[10px] text-slate-400">+ {affected.length-6} trabajadores más</div>}
                </div>
                <div className="pt-1 text-[10px] text-blue-300 border-t border-slate-700/70">Haz clic para filtrar estos trabajadores abajo</div>
              </div>;
              return <RichTooltip key={c.key} content={tipBody}><button type="button" onClick={()=>onFilter?.(filter===c.key?'Todos':c.key)} className={'grid w-full grid-cols-[minmax(0,1fr)_auto_auto] items-center gap-3 rounded-lg px-2 py-2 text-left text-xs border transition-colors cursor-pointer '+(filter===c.key?'border-blue-500 bg-blue-500/10':'border-transparent hover:bg-slate-100 dark:hover:bg-slate-800')}>
                <span className="flex items-center gap-2"><i className="h-2.5 w-2.5 shrink-0 rounded-full" style={{backgroundColor:colors[i%colors.length]}}/>{c.label}</span><span className="text-slate-500">{c.trabajadores} pers.</span><b className="tabular-nums">{c.items} · {percent(c.items,data.observaciones)}</b>
              </button></RichTooltip>;
            })}
          </div>
        </div>
        {onEmployee&&filter&&data.categorias.some(c=>c.key===filter)&&<div className="rounded-lg border border-blue-500/30 p-3"><h3 className="font-bold text-sm">Trabajadores con {data.categorias.find(c=>c.key===filter)?.label} pendiente</h3><div className="max-h-52 overflow-auto">{data.items.filter(r=>r.pendientes.some(p=>p.categoria===filter)).map(r=><button key={r.employee_id} type="button" className="block text-left w-full border-b border-slate-200 dark:border-slate-800 p-2 text-xs hover:bg-blue-500/10" onClick={()=>onEmployee(r.employee_id)}><b className="text-blue-500">{employeeNames?.[r.employee_id]||r.employee_id} · {r.local} →</b><p>{r.pendientes.filter(p=>p.categoria===filter).map(p=>p.detalle).join(' · ')}</p></button>)}</div></div>}
        {!!data.por_sucursal.length&&<div><h3 className="mb-2 text-sm font-bold">Estado por sucursal principal</h3><div className="grid gap-2 sm:grid-cols-2 xl:grid-cols-4">{data.por_sucursal.map(b=><div key={b.razon_social+'|'+b.local} className="rounded-xl border border-slate-200 p-3 dark:border-slate-800">
          <button type="button" className="text-sm font-bold text-blue-500 hover:underline" disabled={!onBranch} onClick={()=>onBranch?.(b.local)}>{b.local}</button><p className="text-xs text-slate-500">{b.razon_social} · {b.total} pers.</p><div className="my-2 h-2 flex overflow-hidden rounded-full bg-slate-200 dark:bg-slate-800">{[[b.completos,'#10b981'],[b.pendientes,'#f59e0b'],[b.sin_verificar,'#64748b']].map(([n,c])=>Number(n)>0&&<div key={String(c)} style={{flex:Number(n),backgroundColor:String(c)}}/>)}</div><p className="text-xs">{b.completos} completos · {b.pendientes} pendientes · {b.sin_verificar} por verificar sin otros pendientes</p>
        </div>)}</div></div>}
        <details className="text-xs text-slate-500"><summary className="cursor-pointer font-semibold">Qué se evalúa</summary><p className="mt-2">Nombre y apellido, DNI y CUIL (formato y archivo), nacimiento, domicilio confirmado, contacto, ingreso, datos laborales y situación registral; información ART para registros formal/mixto, y controles documentales requeridos en el monitor (vigencia y adjunto). No equivale a validar autenticidad, cobertura, ni cumplimiento legal.</p></details>
      </>}
    </>}
  </Card>;
}
