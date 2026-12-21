import React,{useEffect,useState} from 'react';
import {Download,CalendarDays,AlertTriangle} from 'lucide-react';
import {toast} from 'sonner';
import {api} from '../lib/api';
import type {GlobalFilters} from '../types/rrhh';
import {Badge,Button,Card,Input,Select} from './ui/primitives';
import {hour} from './PlannerCoverage';

const TYPES=[['Todas','Todas las planillas'],['bano','Servicios higiénicos'],['camara_carne','Cámara de carnicería'],['camara_verdura','Cámara de verdulería'],['salon','Salón']];
const DAYS=['Lunes','Martes','Miércoles','Jueves','Viernes','Sábado','Domingo'];
export function CleaningPlanner({start,filters}:{start:string;filters:GlobalFilters}){
 const [data,setData]=useState<any>(null);
 const [sim,setSim]=useState(false);
 const [holiday,setHoliday]=useState(true);
 const [morning,setMorning]=useState('08:00');
 const [afternoon,setAfternoon]=useState('14:00');
 const [type,setType]=useState('Todas');
 const [site,setSite]=useState(filters.local);
 const [error,setError]=useState('');
 const params={start,incluir_simulados:String(sim),feriados_cerrados:String(holiday),manana:morning,tarde:afternoon};
 useEffect(()=>{let active=true;setError('');setData(null);api.getCleaning(params).then(v=>{if(active)setData(v)}).catch(e=>{if(active)setError(e.message)});return()=>{active=false}},[start,sim,holiday,morning,afternoon]);
 useEffect(()=>setSite(filters.local),[filters.local,filters.razon_social]);
 const sites=[...new Set<string>((data?.sheets||[]).filter((s:any)=>filters.razon_social==='Todas'||s.razon_social===filters.razon_social).map((s:any)=>s.local))];
 const sheets=(data?.sheets||[]).filter((s:any)=>(site==='Todas'||s.local===site)&&(filters.razon_social==='Todas'||s.razon_social===filters.razon_social)&&(type==='Todas'||type===s.key));
 const download=async(local=site,kind=type)=>{try{await api.downloadCleaningPdf({...params,local,razon_social:filters.razon_social,tipo:kind})}catch(e:any){toast.error(e.message)}};
 return <div className="space-y-4"><Card className="p-4 space-y-3"><h2 className="font-bold text-lg flex items-center gap-2"><CalendarDays size={18}/> Planificador semanal de limpieza</h2><p className="text-xs text-slate-500">Elige responsables disponibles por turno. Las cámaras se asignan únicamente a trabajadores del área correspondiente; no se asigna el mismo trabajador a dos limpiezas simultáneas.</p>
  <div className="flex flex-wrap gap-2 items-center">
   <Select value={site} onChange={e=>setSite(e.target.value)} className="w-40"><option value="Todas">Todas las sucursales</option>{sites.map(s=><option key={s}>{s}</option>)}</Select>
   <Select value={type} onChange={e=>setType(e.target.value)} className="w-48">{TYPES.map(([k,v])=><option key={k} value={k}>{v}</option>)}</Select>
   <label className="flex items-center gap-1 text-xs">Mañana <Input type="time" className="w-28" value={morning} onChange={e=>setMorning(e.target.value)}/></label>
   <label className="flex items-center gap-1 text-xs">Tarde <Input type="time" className="w-28" value={afternoon} onChange={e=>setAfternoon(e.target.value)}/></label>
   <Button disabled={!data} onClick={()=>download()}><Download size={15}/> Generar PDF</Button>
  </div><div className="flex flex-wrap gap-4"><label className="flex gap-1 items-center text-xs"><input type="checkbox" checked={sim} onChange={e=>setSim(e.target.checked)}/> Incluir turnos simulados (se identifican)</label><label className="flex gap-1 items-center text-xs"><input type="checkbox" checked={holiday} onChange={e=>setHoliday(e.target.checked)}/> Marcar feriados como cerrados</label></div>
  <p className="text-xs font-medium text-amber-600"><AlertTriangle size={13} className="inline"/> Validar las tareas antes de imprimir. La planilla asigna responsables, no descuenta tiempo de cobertura: falta definir la duración de cada limpieza.</p>
 </Card>
 {error?<Card className="p-3 text-rose-600">{error}</Card>:!data?<Card className="p-4">Generando planillas...</Card>:sheets.map((sheet:any)=><Card className="p-4 overflow-auto" key={sheet.local+sheet.key}><div className="flex justify-between items-center gap-3 mb-3"><div><h3 className="font-bold">{sheet.nombre}</h3><p className="text-xs text-slate-500">{sheet.local} · {sheet.razon_social} · {start}</p></div><Button size="sm" variant="outline" onClick={()=>download(sheet.local,sheet.key)}><Download size={14}/> PDF</Button></div>
  <table className="w-full text-xs text-left min-w-[750px] border-collapse"><thead className="bg-slate-100 dark:bg-slate-800"><tr>{['Fecha','Día','Mañana','Empleado','Firma','Tarde','Empleado','Firma'].map((h,i)=><th className="p-2 border border-slate-200 dark:border-slate-700" key={i}>{h}</th>)}</tr></thead><tbody>{sheet.rows.map((r:any,i:number)=><tr key={r.fecha}><td className="border p-2 dark:border-slate-700">{r.fecha.slice(5)}</td><td className="border p-2 dark:border-slate-700">{DAYS[i]}</td>{['manana','tarde'].map(k=>{const c=r[k];return c.estado==='Cerrado'||c.estado==='Feriado'?<td key={k} colSpan={3} className="border text-center p-2 font-semibold bg-slate-50 dark:bg-slate-900 dark:border-slate-700">{c.estado}</td>:<React.Fragment key={k}><td className="border p-2 dark:border-slate-700">{hour(c.hora)}</td><td className="border p-2 dark:border-slate-700">{c.nombre||<Badge variant="warning">Pendiente</Badge>}{c.simulado&&<Badge variant="warning">Simulado</Badge>}</td><td className="border p-2 w-24 dark:border-slate-700"/></React.Fragment>})}</tr>)}</tbody></table></Card>)}
 </div>
}
