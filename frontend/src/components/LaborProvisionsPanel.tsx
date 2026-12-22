import React, { useEffect, useState } from 'react';
import { Calculator, CalendarDays, Wallet } from 'lucide-react';
import { toast } from 'sonner';
import { api } from '../lib/api';

import type { GlobalFilters, LaborProvisionsResponse, LaborRates, ProvisionKey, ProvisionPeriod } from '../types/rrhh';
import { Badge, Button, Card } from './ui/primitives';

function currentMonthAR() {
  const parts = new Intl.DateTimeFormat('en-CA', {timeZone: 'America/Argentina/Buenos_Aires', year:'numeric', month:'2-digit'}).formatToParts(new Date());
  return parts.find(p=>p.type==='year')?.value+'-'+parts.find(p=>p.type==='month')?.value;
}
const concepts: {key:ProvisionKey;label:string;detail:string}[] = [
  {key:'sac',label:'Aguinaldo (SAC)',detail:'1/12 del salario de referencia (8,33%)'},
  {key:'cargas_sociales',label:'Contribuciones patronales',detail:'Sobre salario, SAC y plus estimado'},
  {key:'art',label:'ART',detail:'Solo tasas informadas'},
  {key:'plus_vacacional',label:'Plus vacacional',detail:'Diferencia entre salario vacacional y habitual / 12'},
  {key:'reserva_adicional',label:'Total adicional al salario',detail:'Suma de los cuatro conceptos anteriores disponibles'},
  {key:'vacaciones_liquidez',label:'Vacaciones · liquidez',detail:'Pago bruto completo / 12; no sumar dos veces al costo'},
];
const periods: ProvisionPeriod[]=['diario','semanal','mensual'];
const labelPeriod: Record<ProvisionPeriod,string>={diario:'Día',semanal:'Semana (7 días)',mensual:'Mes'};
const control='rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-900 dark:text-white';
function formatARS(n:number|null|undefined){return n==null?'—':new Intl.NumberFormat('es-AR',{style:'currency',currency:'ARS',maximumFractionDigits:2}).format(n);}
function factor(x:number|null|undefined){ return x==null?'—':x.toFixed(4).replace('.',','); }

export function LaborProvisionsPanel({filters}:{filters:GlobalFilters}) {
  const [month,setMonth]=useState(currentMonthAR);
  const [period,setPeriod]=useState<ProvisionPeriod>('mensual');
  const [data,setData]=useState<LaborProvisionsResponse|null>(null);
  const [rates,setRates]=useState<LaborRates>({});
  const [search,setSearch]=useState('');
  const [legalFilter,setLegalFilter]=useState('Todas');
  const [loading,setLoading]=useState(true);
  const [saving,setSaving]=useState(false);
  const [error,setError]=useState('');
  const [revision,setRevision]=useState(0);
  useEffect(()=>{
    let active=true;
    setLoading(true);setError('');
    api.getLaborProvisions(filters,month,legalFilter).then(r=>{
      if(active){setData(r);setRates(r.rates);}
    }).catch(e=>{if(active){setData(null);setError(e.message||'No se pudieron consultar las provisiones');}}).finally(()=>{if(active)setLoading(false);});
    return ()=>{active=false;};
  },[filters.razon_social,filters.local,filters.unidad,month,legalFilter,revision]);
  const changeRate=(entity:string, field:'patronal_pct'|'art_pct', value:number|null)=>{
    setRates(previous=>({...previous,[entity]:field==='patronal_pct'?{...previous[entity],patronal_pct:value??24}:{...previous[entity],art_pct:value}}));
  };
  const save=async()=>{
    setSaving(true);
    try{await api.updateLaborCostRates(rates);toast.success('Tasas de referencia guardadas');setRevision(v=>v+1);}
    catch(e:any){toast.error(e.message||'No se guardaron las tasas');}
    finally{setSaving(false);}
  };
  const result=data?.resumen;
  const rows=data?.items.filter(r=>!search||[r.nombre,r.local,r.employee_id,r.unidad_negocio,r.empleador_calculo].some(v=>String(v??'').toLowerCase().includes(search.toLowerCase())))||[];
  const groups=data?.por_sucursal||[];
  return <div className="space-y-4">
    <Card className="p-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h2 className="flex items-center gap-2 text-lg font-bold text-slate-900 dark:text-white"><Calculator className="h-5 w-5 text-blue-500"/> Provisiones de personal</h2>
          <p className="text-xs text-slate-500">Objetivos de ahorro estimados en ARS. No representan dinero ya reservado.</p>
        </div>
        <div className="flex flex-wrap items-end gap-3">
        <label className="text-xs text-slate-500">Empleador legal
          <select className={control+' ml-2'} value={legalFilter} onChange={e=>setLegalFilter(e.target.value)}>
            <option value="Todas">Todos</option><option>Misión</option><option>Il Comendatori</option><option>Sin identificar</option>
          </select>
        </label>
        <label className="text-xs text-slate-500">Mes de referencia
          <input className={control+' ml-2'} type="month" value={month} onChange={e=>{if(e.target.value)setMonth(e.target.value);}} />
        </label>
        </div>
      </div>
      <div className="mt-4 grid gap-3 md:grid-cols-2">
        {Object.entries(rates).map(([entity,rate])=><div key={entity} className="rounded-xl border border-slate-200 p-3 dark:border-slate-800">
          <div className="flex items-center justify-between"><h3 className="font-bold">{entity}</h3><Badge variant="warning">Provisional</Badge></div>
          <div className="mt-3 grid grid-cols-2 gap-2">
            <label className="text-xs text-slate-500">Patronal (%)
              <select className={control+' mt-1 w-full'} value={rate.patronal_pct} onChange={e=>changeRate(entity,'patronal_pct',Number(e.target.value))}>
                <option value={24}>24% (18 + 6)</option><option value={26.4}>26,4% (20,4 + 6)</option>
              </select>
            </label>
            <label className="text-xs text-slate-500">ART (%)
              <input className={control+' mt-1 w-full'} type="number" min="0" max="100" step="0.01" placeholder="Sin informar"
                value={rate.art_pct??''} onChange={e=>changeRate(entity,'art_pct',e.target.value===''?null:Number(e.target.value))}/>
            </label>
          </div>
          <p className="mt-2 text-xs text-slate-500">SAC 8,33% · Factor base {factor((1+1/12)*(1+rate.patronal_pct/100+(rate.art_pct??0)/100))}{rate.art_pct==null?' (sin ART)':''}; sin plus.</p>
        </div>)}
      </div>
      {Object.keys(rates).length>0&&<div className="mt-3 flex flex-wrap items-center justify-between gap-2">
        <p className="text-xs text-slate-500">Confirmar tasas y bases imponibles con contador / F.931. El empleador legal declarado prima si está identificado.</p>
        <Button size="sm" disabled={saving||loading} onClick={save}>{saving?'Guardando...':'Guardar tasas'}</Button>
      </div>}
    </Card>
    {error&&<Card className="p-4 text-sm text-rose-600">{error}<Button className="ml-2" size="sm" onClick={()=>setRevision(v=>v+1)}>Reintentar</Button></Card>}
    {loading?<Card className="p-5 text-sm text-slate-500">Calculando provisiones...</Card>:result&&data&&<>
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {[
          {title:'Salario mensual de referencia',value:result.costos.bruto,detail:'Supuesto bruto, pendiente validar recibos'},
          {title:'Costo laboral estimado / mes',value:result.costos.costo_total_mensual,detail:'Incluye los conceptos conocidos'},
          {title:'Reserva adicional / día',value:result.provisiones.reserva_adicional.diario,detail:data.dias_mes+' días corridos en el mes'},
          {title:'Reserva adicional / mes',value:result.provisiones.reserva_adicional.mensual,detail:'SAC + patronal + ART informada + plus'},
        ].map(c=><Card key={c.title} className="p-4"><p className="text-xs text-slate-500">{c.title}</p><p className="mt-1 text-xl font-bold tabular-nums text-blue-600 dark:text-blue-400">{formatARS(c.value)}</p><p className="mt-1 text-xs text-slate-500">{c.detail}</p></Card>)}
      </div>
      <Card className="p-4 text-xs text-amber-700 dark:text-amber-300">
        <b>Estimación parcial:</b> {result.sin_salario} sin salario positivo · {result.sin_art} sin tasa ART · {result.sin_dias_vacaciones} sin días de vacaciones de referencia · {result.sin_empleador} sin empleador identificado. No se presumen valores faltantes ni se excluyen legalmente obligaciones por un estado registral. El período elegido distribuye la referencia actual, no reconstruye sueldos históricos.
      </Card>
      <Card className="p-5">
        <h3 className="flex items-center gap-2 font-bold"><Wallet className="h-4 w-4 text-blue-500"/> Objetivo de provisión por concepto</h3>
        <div className="mt-3 overflow-x-auto"><table className="w-full min-w-[660px] text-left text-sm">
          <thead className="text-xs text-slate-500"><tr><th className="p-2">Concepto</th>{periods.map(p=><th key={p} className="p-2 text-right">{labelPeriod[p]}</th>)}</tr></thead>
          <tbody>{concepts.map(c=><tr key={c.key} className="border-t border-slate-200 dark:border-slate-800">
            <td className="p-2"><p className="font-semibold">{c.label}</p><p className="text-xs text-slate-500">{c.detail}</p></td>
            {periods.map(p=><td key={p} className="p-2 text-right font-mono">{formatARS(result.provisiones[c.key][p])}</td>)}
          </tr>)}</tbody>
        </table></div>
        <p className="mt-3 text-xs text-slate-500">Día = mensual / {data.dias_mes}. Semana = 7 días del mes seleccionado. El objetivo de liquidez vacacional se basa en los días de referencia de la ficha y 12 meses de ahorro; solo el plus y sus cargas aumentan el costo laboral.</p>
      </Card>
      <Card className="p-5">
        <h3 className="font-bold">Resumen por empleador legal</h3>
        <div className="mt-3 grid gap-3 md:grid-cols-2">
          {data.por_empleador.map(g=><div key={g.empleador} className="rounded-xl border border-slate-200 p-3 dark:border-slate-800">
            <p className="font-semibold">{g.empleador} · {g.trabajadores} trabajadores</p>
            <p className="text-xs text-slate-500">Masa mensual: {formatARS(g.costos.bruto)} · Costo estimado: {formatARS(g.costos.costo_total_mensual)}</p>
            <p className="mt-1 text-sm font-bold text-blue-600 dark:text-blue-400">Reserva mensual: {formatARS(g.provisiones.reserva_adicional.mensual)}</p>
          </div>)}
        </div>
      </Card>
      <Card className="p-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="flex items-center gap-2 font-bold"><CalendarDays className="h-4 w-4 text-blue-500"/> Provisiones por sucursal y trabajador</h3>
          <select className={control} value={period} onChange={e=>setPeriod(e.target.value as ProvisionPeriod)}>{periods.map(p=><option key={p} value={p}>{labelPeriod[p]}</option>)}</select>
        </div>
        <div className="mt-3 grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
          {groups.map(g=><div key={g.local} className="rounded-xl border border-slate-200 p-3 dark:border-slate-800">
            <p className="text-sm font-bold">{g.local}</p>
            <p className="text-xs text-slate-500">{g.trabajadores} trabajadores · {labelPeriod[period]}</p>
            <p className="mt-2 text-xs">SAC <b>{formatARS(g.provisiones.sac[period])}</b></p>
            <p className="text-xs">Patronal <b>{formatARS(g.provisiones.cargas_sociales[period])}</b></p>
            <p className="text-xs">Reserva adicional <b>{formatARS(g.provisiones.reserva_adicional[period])}</b></p>
          </div>)}
        </div>
        <div className="mt-4 flex flex-wrap items-center justify-between gap-2"><label className="text-xs text-slate-500">Buscar trabajador o sucursal <input className={control+' ml-2'} value={search} onChange={e=>setSearch(e.target.value)}/></label><span className="text-xs text-slate-500">{rows.length} de {data.items.length}</span></div>
        <div className="mt-3 overflow-x-auto"><table className="min-w-[1150px] w-full text-left text-xs">
          <thead className="text-slate-500"><tr>{['Trabajador / sucursal','Empleador / tasa','Salario mes','Factor base / total','SAC','Patronal','ART','Plus vac.','Liquidez vac.','Reserva adicional','Costo mensual'].map(x=><th key={x} className="p-2">{x}</th>)}</tr></thead>
          <tbody>{rows.map(r=><tr key={r.employee_id} className="border-t border-slate-200 dark:border-slate-800">
            <td className="p-2"><div className="font-semibold">{r.nombre}</div><div className="text-slate-500">{r.local} · {r.unidad_negocio}</div>
              <div className="text-slate-500">{r.situacion_registral==='Pendiente de confirmar'&&r.clasificacion_registral_excel?r.clasificacion_registral_excel+' (Excel provisional)':r.situacion_registral}</div>
              {r.costo.advertencias?.length?<div className="text-amber-600 dark:text-amber-400" title={r.costo.advertencias.join(' · ')}>Datos pendientes</div>:null}</td>
            <td className="p-2">{r.empleador_calculo||'Sin identificar'}<div className="text-slate-500">Patronal {r.costo.patronal_pct??'—'}% · ART {r.costo.art_pct??'—'}%</div></td>
            <td className="p-2 font-mono">{formatARS(r.costo.bruto)}</td><td className="p-2 font-mono">{factor(r.costo.factor_base)} / {factor(r.costo.factor_total)}</td>
            {(['sac','cargas_sociales','art','plus_vacacional','vacaciones_liquidez','reserva_adicional'] as ProvisionKey[]).map(k=><td key={k} className="p-2 font-mono">{formatARS(r.provisiones[k][period])}</td>)}
            <td className="p-2 font-mono font-bold">{formatARS(r.costo.costo_total_mensual)}</td>
          </tr>)}</tbody>
        </table>{!rows.length&&<p className="p-4 text-sm text-slate-500">No hay trabajadores que coincidan.</p>}</div>
      </Card>
      <Card className="p-4 text-xs text-slate-500">No conectado a Mercado Pago. Los objetivos de ahorro no reflejan depósitos ni saldos reales. Se utiliza el salario mensual de referencia y el porcentaje de SAC presupuestado; la liquidación y eventuales ajustes semestrales requieren datos efectivos de nómina.</Card>
    </>}
  </div>;
}
