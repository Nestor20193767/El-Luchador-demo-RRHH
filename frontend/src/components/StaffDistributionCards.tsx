import React,{useEffect,useState} from 'react';
import {api} from '../lib/api';
import type {Employee} from '../types/rrhh';
import {Card,Button} from './ui/primitives';

const branches=['Entrada','Ruta 26','Colectora','Savio'];
type Distribution={activos:number;desvinculados:number;por_sucursal:Record<string,number>;sin_sucursal:number};
function fromRoster(items:Employee[]):Distribution{
  const r:Distribution={activos:0,desvinculados:0,por_sucursal:Object.fromEntries(branches.map(b=>[b,0])),sin_sucursal:0};
  const seen=new Set<string>();
  for(const e of items){
    if(seen.has(e.id)||(e as Employee&{planner_provisional?:boolean}).planner_provisional)continue;
    seen.add(e.id);
    if(e.estado_laboral==='Desvinculado'){r.desvinculados++;continue;}
    r.activos++;
    if(branches.includes(e.local))r.por_sucursal[e.local]++;
    else r.sin_sucursal++;
  }
  return r;
}
export function StaffDistributionCards({employees,revision=0}:{employees:Employee[];revision?:number}){
  const [staff,setStaff]=useState<Distribution|null>(null);
  const [source,setSource]=useState('');
  const [error,setError]=useState('');
  const [retry,setRetry]=useState(0);
  useEffect(()=>{
    let live=true;
    setError('');setStaff(null);
    const sql=(api as typeof api & {getStaffDistribution?:()=>Promise<Distribution>}).getStaffDistribution;
    async function load(){
      if(sql){
        try{
          const r=await sql();
          if(live){setStaff(r);setSource('Padrón SQL · sin filtros');}
          return;
        }catch(err){
          // Older local versions may not expose the SQL summary route.
          // Do not label the fallback as direct SQL evidence.
        }
      }
      try{
        const r=await api.getEmployees({});
        if(live){setStaff(fromRoster(r.items));setSource('Padrón de la plataforma · sin filtros (resumen SQL directo no disponible)');}
      }catch(e){if(live){setError('No se pudo consultar el padrón actual.');setStaff(null);}}
    }
    void load();
    return()=>{live=false};
  },[employees,revision,retry]);
  return <div className="space-y-2">
    <div className="grid gap-4 sm:grid-cols-3">
      <Card className="p-4">
        <p className="text-xs font-medium text-slate-500">Dotación activa total</p>
        <p className="mt-1 text-2xl font-extrabold text-emerald-600 dark:text-emerald-400">{staff?.activos??'—'}</p>
      </Card>
      <Card className="p-4">
        <p className="text-xs font-medium text-slate-500">Personal desvinculado</p>
        <p className="mt-1 text-2xl font-extrabold text-rose-600 dark:text-rose-400">{staff?.desvinculados??'—'}</p>
      </Card>
      <Card className="p-4">
        <p className="text-xs font-medium text-slate-500">Personal activo por sucursal base</p>
        <div className="mt-2 grid grid-cols-2 gap-x-4 gap-y-2">
          {branches.map(b=><div key={b} className="flex justify-between gap-2 rounded-md bg-slate-100 px-2 py-1 text-sm dark:bg-slate-800/70"><span>{b}</span><b className="tabular-nums">{staff?.por_sucursal[b]??'—'}</b></div>)}
        </div>
        {!!staff?.sin_sucursal&&<p className="mt-2 text-xs text-amber-600 dark:text-amber-300">Sin sucursal base: {staff.sin_sucursal}</p>}
      </Card>
    </div>
    {error?<div className="flex items-center gap-2 text-xs text-rose-600">{error}<Button size="sm" variant="outline" onClick={()=>setRetry(v=>v+1)}>Reintentar</Button></div>:<p className="text-xs text-slate-500">{staff?source+' · cada persona se cuenta una vez por sucursal base.':'Consultando padrón actual…'}</p>}
  </div>;
}
