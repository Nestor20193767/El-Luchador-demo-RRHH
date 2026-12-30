import React from 'react';
import { FileText } from 'lucide-react';
import type { Employee, CostoLaboral } from '../types/rrhh';
import { PlusVacationDetail } from './PlusVacationDetail';
import { PatronalDetailTable } from './PatronalDetailTable';
import { InfoTip } from './ui/primitives';

const money=(n:number|null|undefined)=>n==null?'Sin dato':new Intl.NumberFormat('es-AR',{style:'currency',currency:'ARS',minimumFractionDigits:2,maximumFractionDigits:2}).format(n);

function Line({label,value,detail,strong=false}:{label:string;value:React.ReactNode;detail?:React.ReactNode;strong?:boolean}) {
  return <div className="flex flex-wrap items-start justify-between gap-x-4 gap-y-1 border-b border-slate-200 py-2 last:border-none dark:border-slate-800">
    <div className="min-w-0 flex-1"><p className={strong?'font-semibold':'text-slate-600 dark:text-slate-300'}>{label}</p>{detail&&<p className="mt-0.5 text-xs text-slate-500">{detail}</p>}</div>
    <div className={'text-right tabular-nums '+(strong?'font-bold':'font-medium')}>{value}</div>
  </div>;
}

export function EmployeeLaborSummary({employee}:{employee:Employee}) {
  // Access existing motor values; this component never recalculates payroll.
  const c=employee.costo_laboral as CostoLaboral & {cargas_plus?:number|null;sac_plan?:{mes_mayor?:string|null;meses_cerrados?:number}};
  if(!c)return null;
  const p=c.calendario_pago;
  const weekly=p?.frecuencia==='semanal';
  const period=p?.mes||'mes de referencia';
  const validReceipt= /^\d{4}-(0[1-9]|1[0-2])$/.test(c.periodo_base_declarada??'') && ((c.bruto_declarado_ars??0)>0||(c.remunerativo_declarado_ars??0)>0);
  const excluded=c.patronal_excluida_caja===true;
  const documented=validReceipt&&c.fuente_base_patronal==='remunerativo_declarado';
  const rate=c.patronal_pct==null?'Sin tasa':c.patronal_pct+'%';

  return <section className="space-y-3 rounded-xl border border-slate-200 bg-slate-50 p-4 text-sm dark:border-slate-800 dark:bg-slate-900/60">
    <h3 className="flex items-center gap-2 font-bold"><FileText className="h-4 w-4 text-blue-500"/> Sueldo y provisiones · {period}</h3>
    <div className="grid gap-3 sm:grid-cols-2">
      <div className="rounded-xl border border-slate-200 bg-white p-3 dark:border-slate-700 dark:bg-slate-900">
        <p className="text-xs font-semibold text-slate-500">Sueldo previsto a pagar este mes</p>
        <p className="mt-1 text-xl font-extrabold tabular-nums">{money(c.bruto)}</p>
        <p className="mt-1 text-xs text-slate-500">{weekly?money(p?.semanal_ars)+' por semana · '+p?.cantidad_pagos+' pagos':'Según frecuencia registrada'}{weekly?' · '+p?.dia_nombre:''}</p>
        {!!p?.fechas_pago?.length&&<p className="text-xs text-slate-500">Fechas: {p.fechas_pago.map(d=>d.slice(8)+'/'+d.slice(5,7)).join(', ')}</p>}
      </div>
      <div className="rounded-xl border border-blue-500/30 bg-blue-500/[0.06] p-3">
        <p className="text-xs font-semibold text-blue-700 dark:text-blue-300">Presupuesto laboral estimado del mes</p>
        <p className="mt-1 text-xl font-extrabold tabular-nums text-blue-700 dark:text-blue-300">{money(c.costo_total_mensual)}</p>
        <p className="mt-1 text-xs text-slate-500">Sueldo {money(c.bruto)} + reserva adicional {money(c.reserva_adicional_mensual)}. No es lo que cobra el trabajador ni su carga patronal sola.</p>
      </div>
    </div>
    <div className="rounded-xl border border-slate-200 p-3 dark:border-slate-700">
      <h4 className="font-semibold">Datos del recibo mensual {c.periodo_base_declarada?'· '+c.periodo_base_declarada:''}</h4>
      <Line label="Bruto registrado del recibo" value={money(c.bruto_declarado_ars)} detail="Total bruto informado en el recibo; puede incluir conceptos no remunerativos."/>
      <Line label="Remunerativo del recibo" value={money(c.remunerativo_declarado_ars)} detail="Importe remunerativo registrado, antes de descuentos."/>
      <Line label="Base utilizada para estimar la carga patronal" value={money(c.base_patronal_ars)} detail={excluded?'Sin desembolso patronal previsto según situación registral/padrón (solo caja).':documented?'Remunerativo registrado del recibo.':c.fuente_base_patronal==='bruto_declarado_sin_desglose'?'Bruto sin desglose: estimación pendiente de validar.':'Referencia provisional: falta una base mensual documentada.'}/>
      <Line label="Empleador de cálculo · tasa patronal de referencia" value={(c.empleador_calculo||'Sin identificar')+' · '+rate}/>
    </div>
    <div className="rounded-xl border border-slate-200 p-3 dark:border-slate-700">
      <h4 className="flex items-center gap-2 font-semibold">Cuánto reservar adicionalmente por mes <InfoTip title="Reserva adicional" text="Suma de aguinaldo, cargas sociales estimadas (sin ART), ART informada y plus vacacional. No incluye nuevamente el sueldo ni el pago vacacional completo." align="left"/></h4>
      <Line label="Aguinaldo (SAC)" value={money(c.provision_sac)} detail={<>Mayor remuneración mensual del semestre: {money(c.base_sac_ars)}. Meta del semestre: {money(c.provision_sac_semestral)}; se divide en 6 meses.</>}/>
      <Line label="Cargas sociales estimadas (sin ART)" value={money(c.provision_cargas_sociales)} detail={excluded?"No se presupuesta desembolso patronal; no equivale a exención.":"Contribución sobre el sueldo de referencia más la previsión de contribuciones sobre SAC y plus de esa misma base."}/>
      <details className="rounded-lg bg-slate-100 p-2 text-xs dark:bg-slate-800/70">
        <summary className="cursor-pointer font-semibold text-blue-600 dark:text-blue-300">Ver cálculo de cargas sociales</summary>
        {c.patronal_detalle?<PatronalDetailTable detail={c.patronal_detalle}/>:<>
        <Line label={'Sobre sueldo: '+money(c.base_patronal_ars)+' × '+rate} value={money(c.cargas_patronales)}/>
        <Line label="Previsión de cargas sobre SAC de la base patronal" value={money(c.cargas_sac)} detail="Base patronal / 12 × tasa de referencia; distinta del ahorro de caja del SAC."/>
        <Line label="Previsión de cargas sobre plus de esa base" value={money(c.cargas_plus)} detail="Plus de la base remunerativa, distribuido en 12 meses × tasa."/>
        <Line label="Total mensual estimado" value={money(c.provision_cargas_sociales)} strong/></>}
      </details>
      <Line label="Plus vacacional" value={money(c.provision_plus_vacacional)} detail={'Diferencia (mensual habitual / 25 - mensual habitual / 30) × días, dividida en 12 meses. Días de vacaciones de referencia: '+(c.dias_vacaciones_referencia??'sin confirmar')+'.'}/>
      <Line label="ART" value={money(c.provision_art)} detail={c.patronal_detalle?'Cuota fija y/o componente variable informado en el perfil.':c.art_pct==null?'Tasa no informada; este costo no está incluido en el presupuesto.':'Tasa de referencia '+c.art_pct+'%; validar con la póliza.'}/>
      <Line label="Total de reserva adicional del mes" value={money(c.reserva_adicional_mensual)} strong detail="Suma de los importes disponibles anteriores. No es un pago adicional al trabajador."/>
    </div>
    <PlusVacationDetail cost={c}/>
    {c.vacation_cash_plan&&<div className="rounded-xl border border-violet-500/30 bg-violet-500/[0.05] p-3">
      <h4 className="font-semibold">Ahorro para vacaciones (caja)</h4>
      {c.vacation_cash_plan.fecha_objetivo&&<><p className="text-xs text-slate-500">Meta al {c.vacation_cash_plan.fecha_objetivo} · período {c.vacation_cash_plan.anio}</p><Line label="Días de vacaciones / pagados" value={(c.vacation_cash_plan.dias_vacaciones??'—')+' / '+(c.vacation_cash_plan.dias_pagados_confirmados??0)}/>{c.vacation_cash_plan.pendiente&&<p className="text-xs text-amber-600">{c.vacation_cash_plan.pendiente}</p>}</>}
      <Line label="Meta de caja" value={money(c.vacation_cash_plan.objetivo_ars)} detail={money(c.vacation_cash_plan.base_ars)+' / '+c.vacation_cash_plan.divisor_base+' × '+((c.vacation_cash_plan.fecha_objetivo?c.vacation_cash_plan.dias_a_financiar:c.vacation_cash_plan.dias_vacaciones)??'—')+' días a financiar'}/>
      <Line label={'Ahorro mensual · '+c.vacation_cash_plan.meses_ahorro+' meses'} value={money(c.vacation_cash_plan.mensual_ars)}/>
      <Line label={'Ahorro diario · '+c.vacation_cash_plan.dias_mes+' días corridos'} value={money(c.vacation_cash_plan.diario_ars)} strong/>
      <p className="text-xs text-slate-500">Meta de liquidez separada de la liquidación legal y del plus. No es un costo adicional ni un depósito realizado.</p>
    </div>}
    <p className="text-xs text-slate-500">Importes estimados para planificación. {excluded?'Criterio de caja según situación registral/padrón, revisar contingencias con el contador.':documented?'La base de recibo debe conciliarse con la liquidación y F.931.':'Sin base remunerativa confirmada: el cálculo provisional no implica ausencia de obligación.'} ART, datos pendientes y remuneraciones registradas pueden cambiar la estimación.</p>
    <details className="text-xs text-slate-500"><summary className="cursor-pointer font-semibold">Ver observaciones de cálculo</summary><ul className="mt-2 list-disc space-y-1 pl-4">{c.advertencias?.map((w,i)=><li key={i}>{w}</li>)}</ul></details>
  </section>;
}
