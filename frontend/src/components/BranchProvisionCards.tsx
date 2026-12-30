import React, { useEffect, useState } from 'react';
import { api } from '../lib/api';
import type { CostoLaboral, GlobalFilters, LaborProvisionsResponse, LaborSummary, ProvisionPeriod } from '../types/rrhh';
import { Badge, InfoTip } from './ui/primitives';

const BRANCH_COMPANY: Record<string,string> = { Entrada:'Misión', Savio:'Misión', 'Ruta 26':'Il Comendatori', Colectora:'Il Comendatori' };
const ORDER = ['Entrada','Ruta 26','Colectora','Savio'];
export const provisionARS = (n:number|null|undefined) => n==null?'—':new Intl.NumberFormat('es-AR',{style:'currency',currency:'ARS',minimumFractionDigits:2,maximumFractionDigits:2}).format(n);
function patronalInclArt(g:LaborSummary,period:ProvisionPeriod) {
  const a=g.provisiones.cargas_sociales[period],b=g.provisiones.art[period];
  return a==null&&b==null?null:(a??0)+(b??0);
}
export const periodLabel: Record<ProvisionPeriod,string> = { diario:'día corrido', semanal:'7 días', mensual:'mes' };

export function hasMonthlyReceipt(c:CostoLaboral) {
  return /^\d{4}-(0[1-9]|1[0-2])$/.test(c.periodo_base_declarada??'') &&
    ((c.bruto_declarado_ars??0)>0 || (c.remunerativo_declarado_ars??0)>0);
}
export function ReceiptCoverage({summary:g}:{summary:LaborSummary}) {
  const count=g.con_recibo_registrado;
  return <div className="mt-2 space-y-1 text-xs">
    <p>Con recibo mensual registrado: <b>{count??'—'}</b> de {g.trabajadores}</p>
    <p className="text-slate-500">Sin recibo mensual confirmado: <b>{count==null?'—':g.trabajadores-count}</b></p>
    <p>Sin desembolso patronal previsto: <b>{g.sin_desembolso_patronal_previsto??'—'}</b>{!!g.sin_desembolso_patronal_excel&&' · '+g.sin_desembolso_patronal_excel+' según padrón Excel (por confirmar)'}</p>
  </div>;
}

export function ProvisionAmounts({summary:g,period='diario',days}:{summary:LaborSummary;period?:ProvisionPeriod;days:number}) {
  return <div className="space-y-2">
    {([
      ['sac','Aguinaldo (SAC)'],
      ['cargas_sociales','Cargas sociales (incl. ART)'],
    ] as const).map(([key,title])=>{
      const sac=key==='sac';
      return <div key={key} className={'rounded-xl border p-3 '+(sac?'border-emerald-500/30 bg-emerald-500/[0.07]':'border-blue-500/30 bg-blue-500/[0.07]')}>
        <div className={'flex items-center justify-between gap-1 text-xs font-bold '+(sac?'text-emerald-700 dark:text-emerald-300':'text-blue-700 dark:text-blue-300')}>
          <span>{title} / {periodLabel[period]}</span>
          <InfoTip title={title} text={sac?'Referencia de ahorro: mitad de la mayor remuneración mensual del semestre (ordinario y extras del mismo mes), dividida en 6. No incluye cargas sociales ni reemplaza la liquidación.':'Suma de conceptos fijos y variables, incluida ART informada, por trabajador. Sin perfil individual se usan bases de referencia provisionales; excluye el desembolso patronal previsto de personal identificado no registrado sin base de recibo. Incluye previsión de cargas sobre SAC y plus de esa base. Validar con contador; sin recibo no implica ausencia de obligación.'} align="right"/>
        </div>
        <p className={'mt-1 break-words text-lg font-extrabold tabular-nums '+(sac?'text-emerald-700 dark:text-emerald-300':'text-blue-700 dark:text-blue-300')}>{provisionARS(sac?g.provisiones[key][period]:patronalInclArt(g,period))}</p>
        {period!=='mensual'&&<p className="text-xs text-slate-500">Por mes: {provisionARS(sac?g.provisiones[key].mensual:patronalInclArt(g,'mensual'))}</p>}
        {period==='mensual'&&<p className="text-xs text-slate-500">Por día corrido ({days} días): {provisionARS(sac?g.provisiones[key].diario:patronalInclArt(g,'diario'))}</p>}
        {sac?<p className="text-xs text-slate-500">Meta del semestre: {provisionARS(g.costos.provision_sac_semestral)}</p>:
          <div className="mt-2 space-y-1 border-t border-blue-500/20 pt-2 text-xs">
            <p>Perfiles individuales: <b>{g.con_perfil_patronal??0}</b> de {g.trabajadores}</p>
            <p>Contribuciones documentadas (sin ART): <b>{provisionARS(g.patronal_documentada?.[period])}</b></p>
            <p className="text-amber-700 dark:text-amber-300">Estimación pendiente de validar (sin ART): <b>{provisionARS(g.patronal_provisional?.[period])}</b></p>
            <details><summary className="cursor-pointer text-blue-600 dark:text-blue-300">Ver desglose mensual</summary>
            <p>Sobre sueldo: <b>{provisionARS(g.costos.cargas_patronales)}</b></p>
            <p>Sobre SAC: <b>{provisionARS(g.costos.cargas_sac)}</b></p>
            <p>Sobre plus: <b>{provisionARS(g.costos.cargas_plus)}</b></p><p>ART (incluida en el total): <b>{provisionARS(g.provisiones.art.mensual)}</b></p></details>
          </div>}
      </div>;
    })}
    <div className="rounded-xl border border-violet-500/30 bg-violet-500/[0.07] p-3">
      <p className="text-xs font-semibold text-violet-700 dark:text-violet-300">Vacaciones · ahorro de caja / {periodLabel[period]}</p>
      <p className="mt-1 text-base font-bold tabular-nums">{provisionARS(g.provisiones.vacaciones_liquidez[period])}</p>
      <p className="text-xs text-slate-500">{period==='mensual'?'Por día corrido ('+days+' días): '+provisionARS(g.provisiones.vacaciones_liquidez.diario):'Por mes: '+provisionARS(g.provisiones.vacaciones_liquidez.mensual)}</p>
      <p className="text-xs text-slate-500">Sueldo habitual y días de vacaciones; plazo por trabajador. No es costo adicional.</p>{g.sin_dias_vacaciones>0&&<p className="text-xs text-amber-500">{g.sin_dias_vacaciones} personas sin días de referencia: el total puede estar incompleto.</p>}
    </div>
  </div>;
}

export function BranchProvisionCards({data,period='diario',anonymize=false}:{data:LaborProvisionsResponse;period?:ProvisionPeriod;anonymize?:boolean}) {
  const groups=[...data.por_sucursal].sort((a,b)=>(ORDER.indexOf(a.local)<0?99:ORDER.indexOf(a.local))-(ORDER.indexOf(b.local)<0?99:ORDER.indexOf(b.local)));
  return <div className="space-y-2">
    <p className="text-xs text-slate-500">Mes: {data.mes} · {data.dias_mes} días corridos · Importes estimados en ARS. No representan depósitos.</p>
    <div className="grid gap-3 sm:grid-cols-2 2xl:grid-cols-4">
      {groups.map(g=>{
        const cal=data.calendarios_pago?.[g.local],company=BRANCH_COMPANY[g.local];
        return <div key={g.local} className={'min-w-0 rounded-2xl border border-t-4 border-slate-200 bg-white p-3 dark:border-slate-800 dark:bg-[#0F172A] '+(company==='Misión'?'!border-t-blue-500':'!border-t-orange-500')}>
          <div className="flex flex-wrap items-center justify-between gap-1">
            <h4 className="text-base font-bold">{g.local}</h4>
            {company&&<Badge variant={company==='Misión'?'primary':'warning'}>{company}</Badge>}
          </div>
          <p className="mt-1 text-xs text-slate-500">{g.trabajadores} trabajadores · {cal?cal.frecuencia==='semanal'?cal.cantidad_pagos+' '+cal.dia_nombre.toLowerCase()+' de pago':cal.frecuencia==='quincenal'?'2 pagos · 15 y fin de mes':'Pago mensual fijo':'Sin calendario'}</p>
          {(cal?.fechas_pago?.length??0)>0&&<p className="text-xs text-slate-500">Fechas: {cal?.fechas_pago.map(d=>d.slice(8)).join(', ')} / {data.mes.slice(5)}</p>}
          <p className="mt-1 text-sm">Sueldos previstos del mes: <b>{provisionARS(g.costos.bruto)}</b></p>
          <ReceiptCoverage summary={g}/>
          <div className="mt-3"><ProvisionAmounts summary={g} period={period} days={data.dias_mes}/></div>
          <details className="mt-3 border-t dark:border-slate-700 pt-2"><summary className="cursor-pointer text-xs font-bold text-blue-500">Ver quiénes integran los importes</summary><div className="space-y-2 max-h-96 overflow-y-auto">{data.items.filter(r=>r.local===g.local).map(r=><div key={r.employee_id} className="p-2 rounded bg-slate-100 dark:bg-slate-800 text-xs"><b>{anonymize?"Trabajador "+r.employee_id:r.nombre}</b><p>SAC: {provisionARS(r.provisiones.sac[period])} · base {provisionARS(r.costo.base_sac_ars)}</p><p>Patronal: {provisionARS(r.provisiones.cargas_sociales[period])} · base {provisionARS(r.costo.base_patronal_ars)} · {r.costo.patronal_pct??'—'}%</p><p>Vacaciones: {provisionARS(r.provisiones.vacaciones_liquidez[period])} · {r.costo.vacation_cash_plan?.dias_vacaciones??'Días sin confirmar'}</p>{r.costo.vacation_cash_plan?.objetivo_ars!=null&&<p>Meta de caja: {provisionARS(r.costo.vacation_cash_plan.objetivo_ars)} · {r.costo.vacation_cash_plan.meses_ahorro} meses</p>}{r.costo.advertencias?.filter(a=>/sin|provisional|confirmar/i.test(a)).slice(0,3).map((a,i)=><p key={i} className="text-amber-500">{a}</p>)}</div>)}</div></details>
        </div>;
      })}
    </div>
    {!groups.length&&<p className="text-sm text-slate-500">No hay trabajadores para los filtros elegidos.</p>}
  </div>;
}

export function DashboardProvisionCards({filters,month,regFilter,anonymize=false}:{filters:GlobalFilters;month?:string;regFilter:string;anonymize?:boolean}) {
  const [data,setData]=useState<LaborProvisionsResponse|null>(null);
  const [error,setError]=useState('');
  useEffect(()=>{
    let alive=true;
    setData(null);setError('');
    api.getLaborProvisions({...filters,situacion_registral:regFilter},month).then(r=>{if(alive)setData(r)}).catch(e=>{if(alive)setError(e.message||'No se pudieron cargar las provisiones')});
    return ()=>{alive=false};
  },[filters.razon_social,filters.local,filters.unidad,month,regFilter]);
  if(error)return <p className="text-sm text-rose-600">Provisiones: {error}</p>;
  if(!data)return <p className="text-sm text-slate-500">Calculando ahorro por sucursal…</p>;
  return <div className="space-y-3">
    <div className="rounded-xl border border-slate-200 p-3 dark:border-slate-800">
      <h4 className="mb-2 text-sm font-bold">Total de sucursales filtradas</h4>
      <div className="grid gap-3 sm:grid-cols-3">
        {(['sac','cargas_sociales'] as const).map(key=><div key={key} className={'rounded-xl border p-3 '+(key==='sac'?'border-emerald-500/30 bg-emerald-500/[0.07]':'border-blue-500/30 bg-blue-500/[0.07]')}>
          <p className="text-xs font-bold">{key==='sac'?'Aguinaldo (SAC)':'Cargas sociales (incl. ART)'} / día corrido</p>
          <p className={'mt-1 text-xl font-extrabold tabular-nums '+(key==='sac'?'text-emerald-600 dark:text-emerald-300':'text-blue-600 dark:text-blue-300')}>{provisionARS(key==='sac'?data.resumen.provisiones[key].diario:patronalInclArt(data.resumen,'diario'))}</p>
          <p className="text-xs text-slate-500">Por mes: {provisionARS(key==='sac'?data.resumen.provisiones[key].mensual:patronalInclArt(data.resumen,'mensual'))}</p>
        </div>)}
        <div className="rounded-xl border border-violet-500/30 bg-violet-500/[0.07] p-3">
          <p className="text-xs font-bold">Vacaciones · ahorro de caja / día corrido</p>
          <p className="mt-1 text-xl font-extrabold tabular-nums text-violet-600 dark:text-violet-300">{provisionARS(data.resumen.provisiones.vacaciones_liquidez.diario)}</p>
          <p className="text-xs text-slate-500">Por mes: {provisionARS(data.resumen.provisiones.vacaciones_liquidez.mensual)}</p>
        </div>
      </div>
      <p className="mt-2 text-xs text-slate-500">Las cargas incluyen referencias provisionales; no son importes liquidados. Sin conexión a Mercado Pago.</p>
    </div>
    <BranchProvisionCards data={data} anonymize={anonymize}/>
  </div>;
}
