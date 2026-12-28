import React,{useEffect,useState} from 'react';
import {Download,CalendarDays,AlertTriangle} from 'lucide-react';
import {toast} from 'sonner';
import {api} from '../lib/api';
import type {GlobalFilters} from '../types/rrhh';
import {Badge,Button,Card,Input,Select} from './ui/primitives';
import {hour} from './PlannerCoverage';

const TYPES=[['Todas','Todas las planillas'],['bano','Servicios higiénicos'],['camara_carne','Cámara de carnicería'],['camara_verdura','Cámara de verdulería'],['salon','Salón']];
const DAYS=['Lunes','Martes','Miércoles','Jueves','Viernes','Sábado','Domingo'];
type Cell={hora:number;nombre:string;employee_id:string|null;simulado:boolean;estado:string;area:string|null;motivo?:string|null};
type Sheet={local:string;razon_social:string;key:string;nombre:string;area:string|null;aplica?:boolean;mensaje?:string;personal_elegible?:number;rows:{fecha:string;manana:Cell;tarde:Cell}[]};
type CleaningResponse={dates:string[];sheets:Sheet[]};

function CleaningCell({cell:c}:{cell:Cell}){
 if(['Cerrado','Feriado','No aplica'].includes(c.estado))return <td colSpan={3} className="border text-center p-2 font-semibold bg-slate-50 dark:bg-slate-900 dark:border-slate-700">{c.estado}</td>;
 return <>
  <td className="border p-2 dark:border-slate-700">{hour(c.hora)}</td>
  <td className="border p-2 dark:border-slate-700">
   {c.nombre?<><p className="font-medium">{c.nombre}</p>{c.area&&<p className="text-xs text-slate-500">{c.area}</p>}{c.simulado?<Badge variant="warning">Propuesta · validar turno</Badge>:<Badge variant="success">Turno confirmado</Badge>}</>:<><Badge variant="warning">Pendiente</Badge><p className="mt-1 text-xs text-slate-500">{c.motivo||'No hay responsable disponible.'}</p></>}
  </td>
  <td className="border p-2 w-24 dark:border-slate-700"/>
 </>;
}

export function CleaningPlanner({start,filters}:{start:string;filters:GlobalFilters}){
 const [data,setData]=useState<CleaningResponse|null>(null);
 // Include unconfirmed shifts as proposals by default, not confirmations.
 const [sim,setSim]=useState(true);
 const [holiday,setHoliday]=useState(true);
 const [morning,setMorning]=useState('08:00');
 const [afternoon,setAfternoon]=useState('14:00');
 const [type,setType]=useState('Todas');
 const [site,setSite]=useState(filters.local);
 const [error,setError]=useState('');
 const [rev,setRev]=useState(0);
 const params={start,incluir_simulados:String(sim),feriados_cerrados:String(holiday),manana:morning,tarde:afternoon};

 useEffect(()=>{
  let active=true;setError('');setData(null);
  api.getCleaning(params).then(v=>{if(active)setData(v)}).catch(e=>{if(active)setError(e.message)});
  return()=>{active=false};
 },[start,sim,holiday,morning,afternoon,rev]);
 useEffect(()=>setSite(filters.local),[filters.local,filters.razon_social]);
 const sites=[...new Set((data?.sheets||[]).filter(s=>filters.razon_social==='Todas'||s.razon_social===filters.razon_social).map(s=>s.local))];
 const sheets=(data?.sheets||[]).filter(s=>(site==='Todas'||s.local===site)&&(filters.razon_social==='Todas'||s.razon_social===filters.razon_social)&&(type==='Todas'||type===s.key));
 const download=async(local=site,kind=type)=>{try{await api.downloadCleaningPdf({...params,local,razon_social:filters.razon_social,tipo:kind})}catch(e:any){toast.error(e.message)}};

 return <div className="space-y-4">
  <Card className="p-4 space-y-3">
   <h2 className="font-bold text-lg flex items-center gap-2"><CalendarDays size={18}/> Planificador semanal de limpieza</h2>
   <p className="text-sm text-slate-500">Se generan responsables automáticamente a partir del padrón y de los turnos de cada sucursal. No se modifican los horarios.</p>
   <div className="grid gap-2 sm:grid-cols-2">
    <div className="rounded-lg border border-slate-200 p-3 text-xs dark:border-slate-800"><b>Servicios higiénicos y salón</b><p className="mt-1 text-slate-500">Participa todo el personal disponible, sin importar el área. Se priorizan turnos confirmados y se rotan las tareas.</p></div>
    <div className="rounded-lg border border-slate-200 p-3 text-xs dark:border-slate-800"><b>Cámaras de carnicería y verdulería</b><p className="mt-1 text-slate-500">Solo personal del área correspondiente. Si la sucursal no cuenta con el área en el padrón y configuración, se indica que no aplica.</p></div>
   </div>
   <div className="flex flex-wrap gap-2 items-center">
    <Select value={site} onChange={e=>setSite(e.target.value)} className="w-40"><option value="Todas">Todas las sucursales</option>{sites.map(s=><option key={s}>{s}</option>)}</Select>
    <Select value={type} onChange={e=>setType(e.target.value)} className="w-48">{TYPES.map(([k,v])=><option key={k} value={k}>{v}</option>)}</Select>
    <label className="flex items-center gap-1 text-xs">Mañana <Input type="time" className="w-28" value={morning} onChange={e=>setMorning(e.target.value)}/></label>
    <label className="flex items-center gap-1 text-xs">Tarde <Input type="time" className="w-28" value={afternoon} onChange={e=>setAfternoon(e.target.value)}/></label>
    <Button variant="outline" onClick={()=>setRev(v=>v+1)}>Actualizar desde padrón</Button>
    <Button disabled={!data||!sheets.length} onClick={()=>download()}><Download size={15}/> Generar PDF</Button>
   </div>
   <div className="flex flex-wrap gap-4">
    <label className="flex gap-1 items-center text-xs"><input type="checkbox" checked={sim} onChange={e=>setSim(e.target.checked)}/> Proponer personal con turno aún sin confirmar</label>
    <label className="flex gap-1 items-center text-xs"><input type="checkbox" checked={holiday} onChange={e=>setHoliday(e.target.checked)}/> Marcar feriados como cerrados</label>
   </div>
   <p className="text-xs text-slate-500">No se asigna a nadie en vacaciones, ausencia, licencia, descanso ni en dos tareas simultáneas. Si no hay personal disponible a la hora elegida, se explica el motivo.</p>
   {sim&&<p className="text-xs font-medium text-amber-600 dark:text-amber-300"><AlertTriangle size={13} className="inline"/> Las asignaciones de turno sin confirmar son propuestas: verificá la presencia antes de imprimir para uso operativo.</p>}
   <p className="text-xs text-slate-500">La planilla indica responsables; todavía no descuenta duración de limpieza de la cobertura del área.</p>
  </Card>
  {error?<Card className="p-3 text-rose-600">{error}<Button variant="outline" size="sm" className="ml-2" onClick={()=>setRev(v=>v+1)}>Reintentar</Button></Card>:!data?<Card className="p-4">Generando planillas...</Card>:!sheets.length?<Card className="p-4 text-sm text-slate-500">No hay planillas para la sucursal seleccionada.</Card>:sheets.map(sheet=>{
   const cells=sheet.rows.flatMap(r=>[r.manana,r.tarde]);
   const assigned=cells.filter(c=>!!c.employee_id&&!c.simulado).length;
   const proposed=cells.filter(c=>!!c.employee_id&&c.simulado).length;
   const pending=cells.filter(c=>c.estado==='Pendiente').length;
   return <Card className="p-4 overflow-auto" key={sheet.local+sheet.key}>
    <div className="flex justify-between items-start gap-3 mb-3">
     <div><h3 className="font-bold">{sheet.nombre}</h3><p className="text-xs text-slate-500">{sheet.local} · {sheet.razon_social} · Semana del {start}</p>
      {sheet.aplica!==false&&<p className="mt-1 text-xs text-slate-500">{sheet.personal_elegible!=null?sheet.personal_elegible+' trabajadores del padrón · ':''}{assigned} confirmadas · {proposed} propuestas · {pending} pendientes</p>}
     </div>
     <Button size="sm" variant="outline" onClick={()=>download(sheet.local,sheet.key)}><Download size={14}/> PDF</Button>
    </div>
    {sheet.aplica===false?<div className="rounded-lg border border-slate-200 p-4 text-sm text-slate-500 dark:border-slate-800"><Badge variant="outline">No aplica</Badge><p className="mt-2">{sheet.mensaje||'La sucursal no tiene esta área registrada.'}</p></div>:
    <table className="w-full text-xs text-left min-w-[760px] border-collapse">
     <thead className="bg-slate-100 dark:bg-slate-800"><tr>{['Fecha','Día','Mañana','Responsable','Firma','Tarde','Responsable','Firma'].map((h,i)=><th className="p-2 border border-slate-200 dark:border-slate-700" key={i}>{h}</th>)}</tr></thead>
     <tbody>{sheet.rows.map((r,i)=><tr key={r.fecha}><td className="border p-2 dark:border-slate-700">{r.fecha.slice(8)+'/'+r.fecha.slice(5,7)}</td><td className="border p-2 dark:border-slate-700">{DAYS[i]}</td><CleaningCell cell={r.manana}/><CleaningCell cell={r.tarde}/></tr>)}</tbody>
    </table>}
   </Card>;
  })}
 </div>;
}
