import React, { useEffect, useState } from 'react';
import { CalendarDays, ChevronDown, PiggyBank } from 'lucide-react';
import { toast } from 'sonner';
import { api } from '../lib/api';
import type { GlobalFilters } from '../types/rrhh';
import type { SacBudgetEmployee, SacBudgetResponse, SacMonth } from '../types/sacBudget';
import { Badge, Button, Card } from './ui/primitives';

const ars = (n:number|null|undefined) => n == null ? '—' : new Intl.NumberFormat('es-AR',{style:'currency',currency:'ARS'}).format(n);
const currentMonth = () => new Intl.DateTimeFormat('en-CA',{timeZone:'America/Argentina/Buenos_Aires',year:'numeric',month:'2-digit'}).formatToParts(new Date()).filter(p=>p.type==='year'||p.type==='month').map(p=>p.value).join('-');
const inputClass='rounded-lg border border-slate-300 bg-transparent px-3 py-2 text-sm dark:border-slate-700';
type Mode = 'ahorro'|'fijo'|'dinamico';
const sum = (rows:SacBudgetEmployee[],key:`${Mode}_ars`|`${Mode}_mensual_ars`|`${Mode}_diario_ars`) => {
  const values=rows.map(r=>r[key]).filter((v):v is number=>v!=null);
  return values.length?values.reduce((a,b)=>a+b,0):null;
};
const weekSource=(m:SacMonth|undefined)=>m?.fuente_semanal==='semanal_excel_ars'?'Semanal · Hoja1':m?.fuente_semanal==='semanal_ars'?'Semanal registrado':m?.fuente_semanal==='mensual_dividido_4'?'Estimado · sueldo/4':'Sin semanal';
function MonthEditor({employee,month,today,role,refresh,close}:{employee:SacBudgetEmployee;month:SacMonth;today:string;role:string;refresh:()=>void;close:()=>void}) {
  const [ordinary,setOrdinary]=useState(month.registrado?.ordinario_ars.toString()??'');
  const [extras,setExtras]=useState(month.registrado?.extras_ars.toString()??'0');
  const [closed,setClosed]=useState(month.registrado?.cerrado??false);
  const [saving,setSaving]=useState(false);
  const valid=ordinary.trim()!==''&&extras.trim()!==''&&Number.isFinite(Number(ordinary))&&Number(ordinary)>=0&&Number.isFinite(Number(extras))&&Number(extras)>=0;
  const save=async()=>{
    if(!valid)return;
    setSaving(true);
    try{
      await api.saveSacMonth(employee.employee_id,month.mes,{ordinario_ars:Number(ordinary),extras_ars:Number(extras),cerrado:closed,rol:role});
      toast.success('Remuneración mensual registrada'); close();refresh();
    }catch(e){toast.error(e instanceof Error?e.message:'No se pudo guardar');}
    finally{setSaving(false);}
  };
  return <div className="mt-3 rounded-xl border border-blue-500/30 bg-blue-500/5 p-4">
    <h4 className="font-bold">{employee.nombre} · {month.mes}</h4>
    <p className="mt-1 text-xs text-slate-500">Registrá la remuneración ordinaria del mes sin horas extras y los extras por separado. No dupliques pagos ni cargues anticipos como salario adicional.</p>
    <div className="mt-3 flex flex-wrap items-end gap-3">
      <label className="flex flex-col gap-1 text-xs">Ordinario acumulado (ARS)<input className={inputClass} type="number" min="0" step=".01" value={ordinary} onChange={e=>setOrdinary(e.target.value)} /></label>
      <label className="flex flex-col gap-1 text-xs">Horas extras / adicionales remunerativos (ARS)<input className={inputClass} type="number" min="0" step=".01" value={extras} onChange={e=>setExtras(e.target.value)} /></label>
      <label className="flex items-center gap-2 pb-2 text-sm"><input type="checkbox" checked={closed} onChange={e=>setClosed(e.target.checked)}/> Mes cerrado</label>
      <Button disabled={!valid||saving||month.mes>today.slice(0,7)} onClick={save}>{saving?'Guardando…':'Guardar registro'}</Button>
      <Button variant="outline" onClick={close}>Cancelar</Button>
    </div>
    {valid&&<div className="mt-2 text-sm">Total registrado: <strong>{ars(Number(ordinary)+Number(extras))}</strong></div>}
    <p className="mt-1 text-xs text-slate-500">Un mes cerrado sustituye la estimación por el importe confirmado; uno parcial mantiene el sueldo habitual si es mayor y añade los extras registrados.</p>
  </div>;
}
export function SacBudgetPanel({filters}:{filters:GlobalFilters}){
  const [mode,setMode]=useState<Mode>('ahorro');
  const [month,setMonth]=useState(currentMonth);
  const [data,setData]=useState<SacBudgetResponse|null>(null);
  const [loading,setLoading]=useState(false);
  const [error,setError]=useState('');
  const [query,setQuery]=useState('');
  const [expanded,setExpanded]=useState<string|null>(null);
  const [edit,setEdit]=useState<string|null>(null);
  const [revision,setRevision]=useState(0);
  useEffect(()=>{
    let live=true;
    setLoading(true);setError('');setData(null);setEdit(null);
    api.getSacBudget(filters,month).then(r=>{if(live)setData(r);}).catch(e=>{if(live)setError(e.message||'Error de carga');}).finally(()=>{if(live)setLoading(false);});
    return()=>{live=false;};
  },[month,filters.local,filters.razon_social,filters.unidad,revision]);
  const rows=data?.items??[];
  const visible=rows.filter(r=>(r.nombre+' '+r.employee_id+' '+r.local).toLocaleLowerCase('es').includes(query.trim().toLocaleLowerCase('es')));
  const branches=Array.from(new Set(rows.map(r=>r.local))).sort();
  const semester=Number(month.slice(5))<=6?'Enero – junio':'Julio – diciembre';
  const noBase=rows.filter(r=>r[`${mode}_ars`]==null).length;
  const estimates=rows.filter(r=>r.fuente_fijo.startsWith('Estimado')).length;
  return <div className="space-y-4">
    <Card className="space-y-4 p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div><h2 className="flex items-center gap-2 text-lg font-bold"><PiggyBank className="h-5 w-5 text-emerald-500"/> Aguinaldo · reserva por sucursal</h2>
        <p className="text-sm text-slate-500">{semester} {month.slice(0,4)} · Objetivo de caja, no transferencia ni liquidación final.</p></div>
        <label className="flex items-center gap-2 text-sm"><CalendarDays className="h-4 w-4"/> Mes <input type="month" className={inputClass} min="1900-01" max="2100-12" value={month} onChange={e=>{if(e.target.value)setMonth(e.target.value);}}/></label>
      </div>
      <div className="flex flex-wrap gap-2">
        <Button variant={mode==='ahorro'?'primary':'outline'} onClick={()=>setMode('ahorro')}>Reserva SAC · mayor mes</Button>
        <Button variant={mode==='fijo'?'primary':'outline'} onClick={()=>{setMode('fijo');setEdit(null);}}>Aguinaldo fijo</Button>
        <Button variant={mode==='dinamico'?'primary':'outline'} onClick={()=>setMode('dinamico')}>Proyección por pagos del semestre</Button>
      </div>
      <p className="text-sm text-slate-500">{mode==='fijo'?'Importes de Aguinaldo junio/diciembre de Hoja1; si falta el valor se estima sobre la ficha y se señala su origen. No suma extras.':mode==='ahorro'?'El 50% de la mayor remuneración del semestre (ordinario y extras del mismo mes). Mes cerrado: importe real; sin registro: sueldo habitual (4 semanas o mensual fijo). La meta mensual se divide entre 6. Es la referencia aplicada en Costos y Seguimiento.':'Mitad del mayor mes proyectado según calendario de pagos, registros y extras. Comparación de caja, no liquidación legal ni objetivo automático de ahorro.'} El pago semanal sale de Semanal, nunca de semanal real.</p>
      {data&&<div className="flex flex-wrap gap-2"><Badge variant="outline">{rows.length} trabajadores</Badge><Badge variant="outline">{data.referencias_sql} referencias fijas importadas a SQL</Badge>{noBase>0&&<Badge variant="warning">{noBase} sin importe</Badge>}{mode==='fijo'&&estimates>0&&<Badge variant="warning">{estimates} estimados</Badge>}</div>}
      {loading&&<p className="text-sm text-slate-500">Cargando…</p>}
      {error&&<p className="text-sm text-rose-500">{error}</p>}
      {data&&<div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        {([['Meta semestre',`${mode}_ars`],['Reserva mensual',`${mode}_mensual_ars`],['Ahorro diario',`${mode}_diario_ars`]] as const).map(([label,key])=><div key={key} className="rounded-xl border border-slate-200 p-3 dark:border-slate-800"><p className="text-xs text-slate-500">{label}</p><strong className="text-xl text-emerald-600 dark:text-emerald-400">{ars(sum(rows,key))}</strong></div>)}
      </div>}
    </Card>
    {data&&<>
      <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
        {branches.map(branch=>{const group=rows.filter(r=>r.local===branch);return <Card key={branch} className="p-4"><div className="flex justify-between"><h3 className="font-bold">{branch}</h3><span className="text-xs text-slate-500">{group.length} pers.</span></div><div className="mt-3 text-xs text-slate-500">Ahorro diario · SAC</div><div className="text-xl font-bold text-emerald-600 dark:text-emerald-400">{ars(sum(group,`${mode}_diario_ars`))}</div><div className="mt-2 space-y-1 text-xs"><div>Mes: <b>{ars(sum(group,`${mode}_mensual_ars`))}</b></div><div>Semestre: <b>{ars(sum(group,`${mode}_ars`))}</b></div></div></Card>})}
      </div>
      <Card className="p-4">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-3"><h3 className="font-bold">Detalle por trabajador</h3><input className={inputClass} placeholder="Buscar trabajador o sucursal" value={query} onChange={e=>setQuery(e.target.value)}/></div>
        <div className="overflow-x-auto"><table className="w-full text-left text-xs"><thead className="text-slate-500"><tr className="border-b border-slate-200 dark:border-slate-700"><th className="p-2">Trabajador / sucursal</th><th className="p-2">Semanal</th><th className="p-2">{mode==='fijo'?'Origen':mode==='ahorro'?'Mayor mes · base SAC':'Mayor mes estimado / registrado'}</th><th className="p-2">Meta SAC</th><th className="p-2">Reserva mes</th><th className="p-2">Ahorro día</th></tr></thead>
          <tbody>{visible.map(r=>{const m=r.meses.find(m=>m.mes===month);return <React.Fragment key={r.employee_id}>
            <tr className="border-b border-slate-100 dark:border-slate-800">
              <td className="p-2"><button type="button" className="flex items-center gap-1 text-left font-semibold" onClick={()=>{setExpanded(expanded===r.employee_id?null:r.employee_id);setEdit(null);}}><ChevronDown className={'h-4 w-4 '+(expanded===r.employee_id?'rotate-180':'')}/>{r.nombre}</button><div className="pl-5 text-slate-500">{r.local}</div></td>
              <td className="p-2">{ars(m?.semanal_ars)}<div className="text-slate-500">{weekSource(m)}</div></td>
              <td className="p-2">{mode==='fijo'?r.fuente_fijo:mode==='ahorro'?<>{ars(r.ahorro_base_ars)} · {r.ahorro_mes_mayor??"—"}<div className="text-slate-500">{r.ahorro_estado_mayor??"—"} · {r.meses_cerrados}/6 cerrados</div></>:<>{ars(r.mayor_proyectado_ars)} · {r.mes_mayor??'—'}<div className="text-slate-500">Confirmado/parcial: {ars(r.mayor_registrado_ars)} · {r.meses_cerrados}/6 cerrados</div></>}</td>
              <td className="p-2 font-semibold">{ars(r[`${mode}_ars`])}</td><td className="p-2">{ars(r[`${mode}_mensual_ars`])}</td><td className="p-2 font-semibold text-emerald-600 dark:text-emerald-400">{ars(r[`${mode}_diario_ars`])}</td>
            </tr>
            {expanded===r.employee_id&&<tr><td colSpan={6} className="p-3 bg-slate-50 dark:bg-slate-900/30">
              <div className="mb-2 text-xs text-slate-500">Calendario y registros de remuneración · {r.meses_cerrados}/6 meses cerrados</div>
              <table className="w-full text-left text-xs"><thead><tr className="text-slate-500">{['Mes','Pagos','Ordinario previsto','Ordinario registrado','Extras','Total registrado','Base estimada','Estado',''].map(h=><th key={h} className="p-2">{h}</th>)}</tr></thead><tbody>
              {r.meses.map(m=><tr key={m.mes} className="border-t border-slate-200 dark:border-slate-800"><td className="p-2">{m.mes}</td><td className="p-2">{m.cantidad_pagos}</td><td className="p-2">{ars(m.proyectado_ordinario_ars)}</td><td className="p-2">{ars(m.registrado?.ordinario_ars)}</td><td className="p-2">{ars(m.registrado?.extras_ars)}</td><td className="p-2">{ars(m.real_ars)}</td><td className="p-2">{ars(mode==='ahorro'?m.base_ahorro_mes_ars:m.computable_estimado_ars)}{mode==='ahorro'&&r.ahorro_mes_mayor===m.mes&&<Badge variant="success">Mayor mes</Badge>}</td><td className="p-2">{m.estado}</td><td className="p-2">{mode!=='fijo'&&m.mes<=data.hoy.slice(0,7)&&<Button size="sm" variant="outline" onClick={()=>setEdit(m.mes)}>{m.registrado?'Editar':'Registrar'}</Button>}</td></tr>)}
              </tbody></table>
              {mode!=='fijo'&&edit&&r.meses.find(m=>m.mes===edit)&&<MonthEditor key={r.employee_id+edit} employee={r} month={r.meses.find(m=>m.mes===edit)!} today={data.hoy} role={filters.role} refresh={()=>setRevision(v=>v+1)} close={()=>setEdit(null)}/>}
            </td></tr>}
          </React.Fragment>})}</tbody>
        </table>{visible.length===0&&<p className="p-4 text-sm text-slate-500">Sin trabajadores para estos filtros.</p>}</div>
        <p className="mt-3 text-xs text-slate-500">Los totales suman trabajadores por sucursal base, sin duplicar asignaciones adicionales. Los importes desconocidos no se convierten en cero. La reserva mensual es meta semestral / 6 y el ahorro diario se divide entre días corridos del mes. En Seguimiento se recalcula el faltante a partir de los depósitos y retiros registrados. No sustituye la liquidación legal: validar devengamiento, componentes y proporcionalidad.</p>
      </Card>
    </>}
  </div>;
}
