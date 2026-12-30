import React from 'react';
import type { KpiResponse, MonthlyCostBreakdown } from '../types/rrhh';
import { Card } from './ui/primitives';

const money=(value:number|null|undefined)=>value==null?'—':new Intl.NumberFormat('es-AR',{style:'currency',currency:'ARS',minimumFractionDigits:2,maximumFractionDigits:2}).format(value);
const percent=(value:number|null|undefined)=>value==null?'—':new Intl.NumberFormat('es-AR',{maximumFractionDigits:2}).format(value)+'%';
const colors:Record<string,string>={Entrada:'#2563EB','Ruta 26':'#EA580C',Colectora:'#10B981',Savio:'#8B5CF6'};

export function DashboardLaborBreakdown({data}:{data:KpiResponse}) {
  const b=data.costos_y_provisiones?.desglose_costo_mensual;
  if(!b)return null;
  const fields:[string,keyof MonthlyCostBreakdown,string][]=[
    ['Sueldos previstos','bruto','#2563EB'],
    ['Aguinaldo (SAC)','provision_sac','#10B981'],
    ['Cargas sociales (sin ART)','provision_cargas_sociales','#F59E0B'],
    ['ART informada','provision_art','#06B6D4'],
    ['Plus vacacional','provision_plus_vacacional','#8B5CF6'],
  ];
  return <Card className="p-5">
    <div className="flex flex-wrap items-start justify-between gap-3">
      <div><h3 className="text-sm font-bold">Desglose del costo laboral mensual</h3>
        <p className="text-xs text-slate-500">{data.mes_proyeccion_nomina||'Mes actual'} · presupuesto de caja de los filtros seleccionados</p></div>
      <div className="text-right"><p className="text-xs text-slate-500">Total estimado</p><p className="text-xl font-bold tabular-nums">{money(b.total)}</p></div>
    </div>
    <div className="mt-4 flex h-3 overflow-hidden rounded-full bg-slate-200 dark:bg-slate-800" role="img" aria-label="Distribución de costo laboral por concepto">
      {fields.map(([label,key,color])=>{const n=b[key];return typeof n==='number'&&n>0&&b.total&&b.total>0?<div key={key} title={label+': '+money(n)} style={{flex:n,backgroundColor:color}}/>:null;})}
    </div>
    <div className="mt-4 grid gap-3 sm:grid-cols-2 xl:grid-cols-5">
      {fields.map(([label,key,color])=><div key={key} className="min-w-0 rounded-xl border border-slate-200 p-3 dark:border-slate-800">
        <p className="flex items-center gap-2 text-xs text-slate-500"><span className="h-2.5 w-2.5 shrink-0 rounded-full" style={{backgroundColor:color}}/>{label}</p>
        <p className="mt-1 break-words font-bold tabular-nums">{money(b[key])}</p>
        <p className="text-xs text-slate-500">{b[key]!=null&&b.total!=null&&b.total>0?percent(b[key]/b.total*100)+' del costo':'Sin importe disponible'}</p>
      </div>)}
    </div>
    {!!b.ajuste_redondeo&&<p className="mt-2 text-xs text-slate-500">Ajuste de redondeo: {money(b.ajuste_redondeo)}.</p>}
    <div className="mt-3 space-y-1 text-xs text-slate-500">
      <p>Incluye {b.trabajadores_incluidos} de {data.headcount} trabajadores en el total. {b.trabajadores_sin_total>0&&b.trabajadores_sin_total+' sin costo completo calculable. '}{b.sin_art>0&&b.sin_art+' sin importe ART informado. '}{b.sin_plus>0&&b.sin_plus+' sin plus calculable.'}</p>
      <p>Sin desembolso patronal previsto: {data.costos_y_provisiones?.sin_desembolso_patronal_previsto??'—'} trabajadores. La reserva de liquidez vacacional se muestra aparte para no duplicar el sueldo.</p>
    </div>
  </Card>;
}

export function BranchSalaryDistribution({data}:{data:KpiResponse}) {
  const rows=data.por_sucursal;
  const known=rows.reduce((sum,r)=>sum+(r.sueldos_con_base??0),0);
  return <Card className="p-5 lg:col-span-2">
    <div className="flex flex-wrap items-end justify-between gap-2">
      <div><h3 className="text-sm font-bold">Dotación y Masa Salarial por Sucursal</h3>
        <p className="text-xs text-slate-500">Comparación mensual · participación sobre las sucursales filtradas</p></div>
      <div className="text-right"><p className="text-xs text-slate-500">Masa salarial conocida</p><p className="font-bold tabular-nums">{known?money(data.masa_salarial_mensual):'—'}</p></div>
    </div>
    <div className="mt-4 overflow-x-auto">
      <table className="w-full min-w-[720px] text-left text-sm">
        <thead className="border-b border-slate-200 text-xs text-slate-500 dark:border-slate-700"><tr>
          <th className="pb-2 pr-3">Sucursal</th><th className="pb-2 pr-3 text-right">Personal</th><th className="pb-2 pr-3 text-right">Masa salarial / mes</th><th className="w-[25%] pb-2 px-3">Participación salarial</th><th className="pb-2 text-right">Promedio / persona</th>
        </tr></thead>
        <tbody>{rows.map(r=><tr key={r.local} className="border-b border-slate-200 last:border-0 dark:border-slate-800">
          <td className="py-3 pr-3 font-semibold"><span className="mr-2 inline-block h-2.5 w-2.5 rounded-full" style={{backgroundColor:colors[r.local]||'#64748b'}}/>{r.local}<p className="ml-[18px] text-xs font-normal text-slate-500">{r.razon_social}</p></td>
          <td className="py-3 pr-3 text-right tabular-nums"><b>{r.headcount}</b><p className="text-xs text-slate-500">{data.headcount?percent(r.headcount/data.headcount*100):'—'} del personal</p></td>
          <td className="py-3 pr-3 text-right font-semibold tabular-nums">{r.sueldos_con_base?money(r.masa_mensual):'—'}</td>
          <td className="px-3 py-3"><div className="flex items-center gap-2"><div className="h-2 flex-1 overflow-hidden rounded-full bg-slate-200 dark:bg-slate-800"><div className="h-full rounded-full" style={{width:Math.max(0,Math.min(100,r.masa_salarial_pct??0))+'%',backgroundColor:colors[r.local]||'#64748b'}}/></div><b className="min-w-[48px] text-right text-xs tabular-nums">{percent(r.masa_salarial_pct)}</b></div></td>
          <td className="py-3 text-right font-semibold tabular-nums">{money(r.salario_promedio_mensual)}{r.sueldos_con_base!=null&&r.sueldos_con_base<r.headcount&&<p className="text-xs font-normal text-amber-600 dark:text-amber-300">{r.sueldos_con_base} de {r.headcount} con salario conocido</p>}</td>
        </tr>)}</tbody>
        {rows.length>0&&<tfoot className="border-t border-slate-300 dark:border-slate-700"><tr className="font-bold"><td className="pt-3">Total</td><td className="pt-3 pr-3 text-right">{data.headcount}</td><td className="pt-3 pr-3 text-right">{known?money(data.masa_salarial_mensual):'—'}</td><td className="pt-3 px-3 text-right">{known&&data.masa_salarial_mensual>0?'100%':'—'}</td><td className="pt-3 text-right">{known?money(data.masa_salarial_mensual/known):'—'}</td></tr></tfoot>}
      </table>
    </div>
    {!rows.length&&<p className="mt-3 text-sm text-slate-500">No hay trabajadores para estos filtros.</p>}
    <p className="mt-3 text-xs text-slate-500">Promedio = masa salarial conocida / trabajadores con sueldo informado ({known} de {data.headcount}). Los sueldos faltantes no se cuentan como cero.</p>
  </Card>;
}
