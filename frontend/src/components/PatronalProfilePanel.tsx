import {useEffect,useState} from 'react';
import {toast} from 'sonner';
import {api} from '../lib/api';
import type {Employee,PatronalProfilesResponse} from '../types/rrhh';
import {Button,Input,Select} from './ui/primitives';
import {PatronalDetailTable} from './PatronalDetailTable';

type Draft = Record<string,{enabled:boolean;rate:string;base:string;amount:string}>;
const empty={enabled:false,rate:'',base:'',amount:''};
function currentMonth() { const p=new Intl.DateTimeFormat('en-CA',{timeZone:'America/Argentina/Buenos_Aires',year:'numeric',month:'2-digit'}).formatToParts(new Date());return p.find(x=>x.type==='year')?.value+'-'+p.find(x=>x.type==='month')?.value; }

export function PatronalProfilePanel({employee,role,onSaved}:{employee:Employee;role:string;onSaved:()=>void}) {
  const [data,setData]=useState<PatronalProfilesResponse|null>(null);
  const [error,setError]=useState('');
  const [month,setMonth]=useState(currentMonth);
  const [draft,setDraft]=useState<Draft>({});
  const [employer,setEmployer]=useState('');
  const [increment,setIncrement]=useState('');
  const [note,setNote]=useState('');
  const [saving,setSaving]=useState(false);
  const prior=data?.perfiles.filter(p=>p.periodo<=month).sort((a,b)=>b.periodo.localeCompare(a.periodo))[0];
  const locked=prior?.periodo===month&&prior.fuente==='recibo';
  const refresh=()=>api.getPatronalProfiles(employee.id).then(setData).catch(e=>setError(e.message));
  useEffect(()=>{let active=true;setData(null);setError('');api.getPatronalProfiles(employee.id).then(r=>{if(active)setData(r)}).catch(e=>{if(active)setError(e.message)});return()=>{active=false}},[employee.id]);
  useEffect(()=>{
    if(!data)return;
    setDraft(Object.fromEntries(data.catalogo.map(c=>{const r=prior?.conceptos.find(x=>x.codigo===c.codigo);return [c.codigo,r?{enabled:true,rate:String(r.tasa_pct??''),base:String(r.base_ars??''),amount:String(r.importe_ars)}:{...empty}]})));
    setEmployer(prior?.empleador??'');setIncrement(String(prior?.base_incremental_ars??''));setNote('');
  },[data,month]);
  const setField=(code:string,change:Partial<typeof empty>)=>setDraft(old=>({...old,[code]:{...(old[code]??empty),...change}}));
  const detail=employee.costo_laboral?.patronal_detalle;
  async function save() {
    if(!data||locked||saving)return;
    const lines=data.catalogo.filter(c=>draft[c.codigo]?.enabled).map(c=>{const d=draft[c.codigo];return {codigo:c.codigo,tasa_pct:c.tipo==='variable'&&d.rate!==''?Number(d.rate):null,base_ars:c.tipo==='variable'&&d.base!==''?Number(d.base):null,importe_ars:d.amount!==''?Number(d.amount):null};});
    if(!month||!employer||!lines.length||lines.some(r=>r.tasa_pct==null&&r.importe_ars==null||r.tasa_pct!=null&&r.base_ars==null)){toast.error('Completa empleador, período y los campos de cada concepto seleccionado.');return;}
    setSaving(true);
    try{await api.savePatronalProfile(employee.id,month,{empleador:employer,conceptos:lines,base_incremental_ars:increment===''?null:Number(increment),nota:note,usuario:'Administrador',rol:role});toast.success('Perfil patronal guardado');await refresh();onSaved();}catch(e){toast.error(e instanceof Error?e.message:'No se pudo guardar');}finally{setSaving(false)}
  }
  return <section className="space-y-3 rounded-xl border border-slate-200 p-4 text-sm dark:border-slate-800">
    <details>
      <summary className="cursor-pointer font-semibold text-blue-600 dark:text-blue-300">Cargas sociales · editar importes y tasas por trabajador</summary>
      <div className="mt-4 space-y-3">
        {detail&&<PatronalDetailTable detail={detail}/>}
        {error?<p className="text-red-500">{error}</p>:!data?<p>Cargando perfil…</p>:<>
          <div className="grid gap-2 sm:grid-cols-2">
            <label>Vigencia desde<Input type="month" value={month} onChange={e=>setMonth(e.target.value)} /></label>
            <label>Empleador legal<Select disabled={locked} value={employer} onChange={e=>setEmployer(e.target.value)}><option value="">Seleccionar</option><option>Misión</option><option>Il Comendatori</option></Select></label>
          </div>
          <p className="text-xs text-slate-500">{prior?`Referencia: ${prior.periodo} · ${prior.fuente}`:'Sin perfil registrado. Selecciona únicamente conceptos confirmados.'} {locked?'Recibo histórico protegido. Elige un período posterior para modificar montos.':''}</p>
          <div className="overflow-x-auto"><table className="w-full text-xs text-left"><thead><tr><th className="p-2">Concepto informado</th><th className="p-2">Tasa (%)</th><th className="p-2">Base ARS</th><th className="p-2">Importe fijo ARS</th></tr></thead><tbody>
          {data.catalogo.map(c=>{const d=draft[c.codigo]??empty;return <tr key={c.codigo} className="border-t border-slate-200 dark:border-slate-800"><td className="p-2"><label className="flex items-center gap-2"><input type="checkbox" checked={d.enabled} disabled={locked} onChange={e=>setField(c.codigo,{enabled:e.target.checked})}/>{c.concepto}</label></td><td className="p-1">{c.tipo==='variable'&&<Input type="number" min="0" max="100" step="any" disabled={locked||!d.enabled} value={d.rate} onChange={e=>setField(c.codigo,{rate:e.target.value})}/>}</td><td className="p-1">{c.tipo==='variable'&&<Input type="number" min="0" step="0.01" disabled={locked||!d.enabled} value={d.base} onChange={e=>setField(c.codigo,{base:e.target.value})}/>}</td><td className="p-1">{c.tipo==='fijo'&&<Input type="number" min="0" step="0.01" disabled={locked||!d.enabled} value={d.amount} onChange={e=>setField(c.codigo,{amount:e.target.value})}/>}</td></tr>})}
          </tbody></table></div>
          <label className="block">Base remunerativa para previsiones sobre SAC y plus (ARS)<Input type="number" min="0" step="0.01" disabled={locked} value={increment} onChange={e=>setIncrement(e.target.value)} placeholder="Sin informar"/></label>
          <label className="block">Motivo o fuente del cambio<Input disabled={locked} value={note} onChange={e=>setNote(e.target.value)} maxLength={500}/></label>
          <p className="text-xs text-slate-500">Desmarcado significa no informado; no se presume una exención. Las modificaciones se guardan en SQL para el período elegido sin alterar el recibo original.</p>
          <Button disabled={saving||locked} onClick={save}>{saving?'Guardando…':'Guardar perfil patronal'}</Button>
          {!!data.perfiles.length&&<details className="text-xs"><summary className="cursor-pointer">Histórico de vigencias</summary>{data.perfiles.map(p=><div key={p.periodo} className="py-1">{p.periodo} · {p.fuente} · {p.total_base_ars.toLocaleString('es-AR',{style:'currency',currency:'ARS'})} {p.recibo?.periodo?'(recibo de '+p.recibo.periodo+')':''}</div>)}</details>}
        </>}
      </div>
    </details>
  </section>;
}
