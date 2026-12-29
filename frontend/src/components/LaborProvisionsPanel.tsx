import React, { useEffect, useState } from 'react';
import { BellRing, Calculator, CalendarDays, PiggyBank, Wallet } from 'lucide-react';
import { toast } from 'sonner';
import { api } from '../lib/api';

import type { GlobalFilters, LaborProvisionsResponse, LaborRates, PaymentRules, ProvisionKey, ProvisionPeriod } from '../types/rrhh';
import { Badge, Button, Card, InfoTip } from './ui/primitives';
import { BranchProvisionCards, ReceiptCoverage, hasMonthlyReceipt, periodLabel, provisionARS } from './BranchProvisionCards';

function currentMonthAR() {
  const parts = new Intl.DateTimeFormat('en-CA', {timeZone: 'America/Argentina/Buenos_Aires', year:'numeric', month:'2-digit'}).formatToParts(new Date());
  return parts.find(p=>p.type==='year')?.value+'-'+parts.find(p=>p.type==='month')?.value;
}
const concepts: {key:ProvisionKey;label:string;detail:string;tipTitle:string;tipText:string;tag?:{label:string;variant:'success'|'warning'|'primary'|'outline'}}[] = [
  {
    key:'sac',
    label:'Aguinaldo (SAC)',
    detail:'Sueldo habitual + máximo extra mensual, dividido por 12',
    tipTitle:'¿Cuánto apartar solo para el Aguinaldo?',
    tipText:'Ahorro habitual: mensual fijo o cuatro pagos semanales, más el máximo extra mensual registrado. No cambia por un quinto viernes. Las otras vistas de Aguinaldo son comparativas; no es liquidación legal.',
    tag:{label:'Referencia SAC',variant:'success'},
  },
  {
    key:'cargas_sociales',
    label:'Contribuciones patronales',
    detail:'Tasa × base mensual + previsión de cargas sobre SAC y plus de esa base',
    tipTitle:'Contribuciones Patronales (F.931 / AFIP)',
    tipText:'Tasa configurada (24% o 26,4%) sobre remunerativo declarado, SAC y plus correspondiente; si falta el desglose se indica la referencia provisional. No sustituye el F.931 ni excluye obligaciones sobre remuneraciones reales.',
  },
  {
    key:'art',
    label:'ART',
    detail:'Solo tasas informadas',
    tipTitle:'Aseguradora de Riesgos del Trabajo',
    tipText:'Se calcula automáticamente cuando cargás el porcentaje de alícuota de ART arriba en cada razón social. Mientras esté vacío aparece "—".',
  },
  {
    key:'plus_vacacional',
    label:'Plus vacacional',
    detail:'Diferencia entre salario vacacional y habitual / 12',
    tipTitle:'Plus Vacacional (Base 25 vs 30)',
    tipText:'En Argentina el día de vacación se paga dividiendo por 25 en vez de 30. Esta provisión guarda solo esa diferencia adicional una vez que se confirman los días LCT en los legajos.',
  },
  {
    key:'reserva_adicional',
    label:'Total adicional al salario (Reserva adicional)',
    detail:'Suma de los cuatro conceptos anteriores disponibles',
    tipTitle:'¿Qué es "Reserva adicional"?',
    tipText:'Es la SUMA de todo lo extra por encima del sueldo base: SAC + Contribuciones patronales + ART (si hay tasa) + Plus vacacional. No es solo aguinaldo. La liquidez vacacional se muestra aparte y no se suma nuevamente.',
    tag:{label:'Total adicional',variant:'warning'},
  },
  {
    key:'vacaciones_liquidez',
    label:'Vacaciones · liquidez',
    detail:'Sueldo habitual por días de vacaciones / plazo de ahorro',
    tipTitle:'Liquidez para pago adelantado de vacaciones',
    tipText:'Meta de caja calculada con el sueldo semanal dividido por 7 (mensual fijo dividido por 30), por los días de vacaciones. Se distribuye por el plazo configurado en el legajo. No es liquidación legal ni costo adicional.',
  },
];
const periods: ProvisionPeriod[]=['diario','semanal','mensual'];
const labelPeriod: Record<ProvisionPeriod,string>={diario:'Día corrido',semanal:'Semana (7 días)',mensual:'Mes'};
const control='rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-900 dark:text-white';
function formatARS(n:number|null|undefined){return n==null?'—':new Intl.NumberFormat('es-AR',{style:'currency',currency:'ARS',maximumFractionDigits:2}).format(n);}

export function LaborProvisionsPanel({filters}:{filters:GlobalFilters}) {
  const [month,setMonth]=useState(currentMonthAR);
  const [period,setPeriod]=useState<ProvisionPeriod>('diario');
  const [data,setData]=useState<LaborProvisionsResponse|null>(null);
  const [rates,setRates]=useState<LaborRates>({});
  const [paymentRules,setPaymentRules]=useState<PaymentRules>({});
  const [savingCalendar,setSavingCalendar]=useState(false);
  const [search,setSearch]=useState('');
  const [legalFilter,setLegalFilter]=useState('Todas');
  const [loading,setLoading]=useState(true);
  const [saving,setSaving]=useState(false);
  const [error,setError]=useState('');
  const [revision,setRevision]=useState(0);
  const [sacAlerts,setSacAlerts]=useState<any[]>([]);
  useEffect(()=>{
    let active=true;
    setLoading(true);setError('');
    Promise.all([
      api.getLaborProvisions(filters,month,legalFilter),
      api.getAlerts(filters.local).catch(()=>({items:[]})),
    ]).then(([r,alRes])=>{
      if(active){
        setData(r);
        setRates(r.rates);
        setPaymentRules(r.payment_rules||{});
        const filteredAl=(alRes?.items||[]).filter((a:any)=>/sac|aguinaldo|reserva|salario/i.test(`${a.titulo||''} ${a.categoria||''} ${a.descripcion||''}`));
        setSacAlerts(filteredAl);
      }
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
  const saveCalendar=async()=>{
    setSavingCalendar(true);
    try{
      await api.updatePaymentCalendar(paymentRules);
      toast.success('Calendario de pagos guardado');setRevision(v=>v+1);
    }catch(e:any){toast.error(e.message||'No se pudo guardar el calendario');}
    finally{setSavingCalendar(false);}
  };
  const result=data?.resumen;
  const rows=data?.items.filter(r=>!search||[r.nombre,r.local,r.employee_id,r.unidad_negocio,r.empleador_calculo].some(v=>String(v??'').toLowerCase().includes(search.toLowerCase())))||[];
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
      <div className="mt-4 rounded-xl border border-slate-200 p-3 dark:border-slate-800">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div><h3 className="font-bold">Calendario de pagos de sueldo</h3>
            <p className="text-xs text-slate-500">Viernes como día inicial confirmado. Cuenta pagos del mes, sin trasladar feriados. Los importes del recibo se mantienen separados.</p></div>
          <Button disabled={savingCalendar||loading||Object.keys(paymentRules).length!==4} onClick={saveCalendar}>{savingCalendar?'Guardando…':'Guardar calendario'}</Button>
        </div>
        <div className="mt-3 grid gap-3 md:grid-cols-2 xl:grid-cols-4">
          {Object.entries(paymentRules).map(([loc,r])=><div key={loc} className="rounded-lg border border-slate-200 p-2 dark:border-slate-800">
            <b className="text-sm">{loc}</b>
            <label className="mt-2 block text-xs text-slate-500">Frecuencia<select className={control+' mt-1 w-full'} value={r.frecuencia} onChange={e=>setPaymentRules(p=>({...p,[loc]:{...p[loc],frecuencia:e.target.value as 'semanal'|'quincenal'|'mensual'}}))}><option value="semanal">Semanal</option><option value="quincenal">Quincenal (15 y fin de mes)</option><option value="mensual">Mensual fijo</option></select></label>
            <label className="mt-2 block text-xs text-slate-500">Día de pago<select disabled={r.frecuencia!=='semanal'} className={control+' mt-1 w-full'} value={r.dia_pago} onChange={e=>setPaymentRules(p=>({...p,[loc]:{...p[loc],dia_pago:Number(e.target.value)}}))}>{['Lunes','Martes','Miércoles','Jueves','Viernes','Sábado','Domingo'].map((d,i)=><option key={d} value={i}>{d}</option>)}</select></label>
            {data?.calendarios_pago?.[loc]&&<p className="mt-2 text-xs text-slate-600 dark:text-slate-300">Calendario vigente: <b>{data.calendarios_pago[loc].cantidad_pagos} pagos</b>{data.calendarios_pago[loc].fechas_pago.length>0&&<span> · {data.calendarios_pago[loc].fechas_pago.map(d=>d.slice(8)).join(', ')}</span>}</p>}
          </div>)}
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
          <p className="mt-2 text-xs text-slate-500">Tasa de referencia para estimación; no incluye ART si no se informa.</p>
        </div>)}
      </div>
      {Object.keys(rates).length>0&&<div className="mt-3 flex flex-wrap items-center justify-between gap-2">
        <p className="text-xs text-slate-500">Confirmar tasas y bases imponibles con contador / F.931. El empleador legal declarado prima si está identificado.</p>
        <Button size="sm" disabled={saving||loading} onClick={save}>{saving?'Guardando...':'Guardar tasas'}</Button>
      </div>}
    </Card>
    {error&&<Card className="p-4 text-sm text-rose-600">{error}<Button className="ml-2" size="sm" onClick={()=>setRevision(v=>v+1)}>Reintentar</Button></Card>}
    {loading?<Card className="p-5 text-sm text-slate-500">Calculando provisiones...</Card>:result&&data&&<>
      {/* Notificaciones activas de cambios salariales / SAC */}
      {sacAlerts.length>0&&(
        <div className="space-y-2">
          {sacAlerts.slice(0,3).map((al)=>(
            <div key={al.id} className="flex flex-wrap items-start gap-2.5 rounded-2xl border border-amber-500/40 bg-amber-500/10 px-4 py-3 text-xs">
              <BellRing className="mt-0.5 h-4 w-4 shrink-0 text-amber-500"/>
              <div>
                <p className="font-bold text-amber-800 dark:text-amber-300">{al.titulo}</p>
                {al.descripcion&&<p className="mt-0.5 text-slate-700 dark:text-slate-200">{al.descripcion}</p>}
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Guía rápida visual para diferenciar Aguinaldo (SAC) vs Reserva adicional */}
      <div className="flex flex-wrap items-center gap-3 rounded-2xl border border-emerald-500/30 bg-emerald-500/[0.06] px-4 py-3 text-xs">
        <PiggyBank className="h-5 w-5 shrink-0 text-emerald-500"/>
        <p className="flex-1 text-slate-700 dark:text-slate-200">
          <strong className="text-emerald-700 dark:text-emerald-300">Qué guardar cada día:</strong>{' '}
          Aguinaldo (verde), cargas patronales (azul) y vacaciones de caja (violeta) son metas distintas. La reserva adicional del cálculo de costos no incluye nuevamente la liquidez vacacional.
        </p>
      </div>

      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-5">
        {[
          {
            title:'Sueldos a pagar en el mes',
            value:result.costos.bruto,
            detail:'Calendario de pagos de cada legajo',
            tipTitle:'Masa Salarial Mensual',
            tipText:'Suma de pagos programados de los trabajadores activos incluidos en el filtro. No es liquidación histórica ni remuneración devengada.',
            align:'left' as const,
          },
          {
            title:'Aguinaldo (SAC) / día',
            value:result.provisiones.sac.diario,
            detail:`Solo aguinaldo · ${formatARS(result.provisiones.sac.mensual)} / mes (${data.dias_mes}d)`,
            tipTitle:'Ahorro diario solo para Aguinaldo (SAC)',
            tipText:`Referencia SAC mensual (${formatARS(result.provisiones.sac.mensual)}) / ${data.dias_mes} días corridos. El ahorro real necesario puede variar por ajustes semestrales.`,
            highlight:true,
            align:'center' as const,
          },
          {
            title:'Cargas patronales / día',
            value:result.provisiones.cargas_sociales.diario,
            detail:`Estimación · ${formatARS(result.provisiones.cargas_sociales.mensual)} / mes`,
            tipTitle:'Ahorro diario para contribuciones patronales',
            tipText:'Importe estimado a partir de bases documentadas y provisionales, separado del aguinaldo.',
            align:'center' as const,
          },
          {
            title:'Reserva adicional / día',
            value:result.provisiones.reserva_adicional.diario,
            detail:`SAC + Patronal + ART + Plus (${data.dias_mes}d)`,
            tipTitle:'¿Qué incluye Reserva adicional / día?',
            tipText:'No es solo aguinaldo: suma Aguinaldo (SAC) + Contribuciones patronales (tasa configurada) + ART informada + Plus vacacional, dividido los días corridos del mes.',
            align:'center' as const,
          },
          {
            title:'Costo laboral estimado / mes',
            value:result.costos.costo_total_mensual,
            detail:`Sueldos + Reserva adicional (${formatARS(result.provisiones.reserva_adicional.mensual)})`,
            tipTitle:'Costo Laboral Total Mensual',
            tipText:'Suma del salario mensual de referencia más toda la Reserva adicional mensual (SAC + Contribuciones patronales + ART + Plus vacacional).',
            align:'right' as const,
          },
        ].map(c=><Card key={c.title} className={'p-4 '+(c.highlight?'border-emerald-500/40 bg-emerald-500/[0.04]':'')}>
          <div className="flex items-center justify-between gap-1">
            <p className={'text-xs font-semibold '+(c.highlight?'text-emerald-700 dark:text-emerald-300':'text-slate-500')}>{c.title}</p>
            <InfoTip title={c.tipTitle} text={c.tipText} align={c.align} position="bottom"/>
          </div>
          <p className={'mt-1 text-xl font-bold tabular-nums '+(c.highlight?'text-emerald-600 dark:text-emerald-400':'text-blue-600 dark:text-blue-400')}>{formatARS(c.value)}</p>
          <p className="mt-1 text-xs text-slate-500">{c.detail}</p>
        </Card>)}
      </div>
      <Card className="p-4 text-xs text-amber-700 dark:text-amber-300">
        <b>Estimación parcial:</b> {result.sin_salario} sin salario positivo · {result.sin_art} sin tasa ART · {result.sin_dias_vacaciones} sin días de vacaciones de referencia · {result.sin_empleador} sin empleador identificado. Base remunerativa documentada: {result.con_base_remunerativa??0} · bruto sin desglose: {result.con_bruto_sin_desglose??0} · sueldo total provisional: {result.con_base_total_provisional??0}. Sin desembolso patronal previsto: {result.sin_desembolso_patronal_previsto??0} ({result.sin_desembolso_patronal_excel??0} según padrón Excel pendiente de confirmar). Criterio de caja, no exención legal. El período elegido distribuye la referencia actual, no reconstruye sueldos históricos.
      </Card>
      <Card className="p-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="flex items-center gap-2 font-bold">
            <Wallet className="h-4 w-4 text-blue-500"/> Objetivo de provisión por concepto
            <InfoTip
              title="Cómo leer esta tabla"
              text={`Cada fila separa un concepto distinto. La columna "Día" divide el monto mensual por ${data.dias_mes} días corridos del mes elegido. Si querés separar solo el aguinaldo, mirá la primera fila en verde.`}
              align="left"
              position="bottom"
            />
          </h3>
          <span className="text-xs text-slate-500">Base: {data.dias_mes} días corridos en {month}</span>
        </div>
        <div className="mt-3 overflow-x-auto"><table className="w-full min-w-[660px] text-left text-sm">
          <thead className="text-xs text-slate-500"><tr><th className="p-2">Concepto</th>{periods.map(p=><th key={p} className="p-2 text-right">{labelPeriod[p]}</th>)}</tr></thead>
          <tbody>{concepts.map(c=>{
            const isSac=c.key==='sac';
            const isTotal=c.key==='reserva_adicional';
            return <tr key={c.key} className={'border-t border-slate-200 dark:border-slate-800 '+(isSac?'bg-emerald-500/[0.06]':isTotal?'bg-amber-500/[0.04]':'')}>
              <td className="p-2.5">
                <div className="flex flex-wrap items-center gap-1.5">
                  <p className={'font-semibold '+(isSac?'text-emerald-700 dark:text-emerald-300':'')}>{c.label}</p>
                  <InfoTip title={c.tipTitle} text={c.tipText} align="left"/>
                  {c.tag&&<Badge variant={c.tag.variant} className="text-[10px] py-0">{c.tag.label}</Badge>}
                </div>
                <p className="text-xs text-slate-500">{c.detail}</p>
              </td>
              {periods.map(p=><td key={p} className={'p-2.5 text-right font-mono '+(isSac?'font-bold text-emerald-700 dark:text-emerald-300':isTotal?'font-bold':'')}>{formatARS(result.provisiones[c.key][p])}</td>)}
            </tr>;
          })}</tbody>
        </table></div>
        <p className="mt-3 text-xs text-slate-500">Día = mensual / {data.dias_mes}. Semana = 7 días del mes seleccionado. La liquidez vacacional usa el sueldo habitual por día de vacaciones y el plazo de ahorro de cada trabajador; solo el plus y sus cargas aumentan el costo laboral.</p>
      </Card>
      <details className="rounded-xl border border-slate-200 p-3 text-xs dark:border-slate-800">
        <summary className="cursor-pointer font-semibold">Cómo se calculan las bases de las cargas patronales</summary>
        <p className="mt-2 text-slate-500">La vista principal usa el remunerativo de recibo cuando se conoce; si falta desglose, usa el bruto como aproximación, y si no hay base de recibo usa el sueldo previsto como referencia provisional, salvo personal identificado no registrado sin base de recibo: se presupuestan $0 de desembolso patronal. La antigua comparación consideraba todo el sueldo informado como remunerativo para estimar un escenario alternativo: se retira de la vista y no se suma. Las bases pendientes deben validarse con el contador.</p>
      </details>
      <Card className="p-5">
        <h3 className="font-bold">Resumen por empleador legal</h3>
        <div className="mt-3 grid gap-3 md:grid-cols-2">
          {data.por_empleador.map(g=><div key={g.empleador} className="rounded-xl border border-slate-200 p-3 dark:border-slate-800">
            <p className="font-semibold">{g.empleador} · {g.trabajadores} trabajadores asignados</p>
            <ReceiptCoverage summary={g}/>
            <p className="mt-2 text-xs">Con base remunerativa de recibo: <b>{g.con_patronal_documentada??'—'}</b></p>
            <p className="text-xs text-slate-500">Sólo se cuenta como recibo registrado si hay un importe mensual de recibo y período identificado; no certifica la situación registral.</p>
            <p className="mt-2 text-sm font-bold text-blue-600 dark:text-blue-400">Patronal estimada / mes: {formatARS(g.provisiones.cargas_sociales.mensual)}</p>
            <p className="text-xs text-slate-500">Pagos del mes: {formatARS(g.costos.bruto)} · Costo estimado: {formatARS(g.costos.costo_total_mensual)}</p>
            <p className="mt-1 text-sm font-bold text-blue-600 dark:text-blue-400">Reserva adicional mensual: {formatARS(g.provisiones.reserva_adicional.mensual)}</p>
            <details className="mt-2 text-xs">
              <summary className="cursor-pointer text-blue-600 dark:text-blue-400">Ver trabajadores con recibo mensual registrado</summary>
              <ul className="mt-2 space-y-1">{data.items.filter(r=>(r.empleador_calculo||'Sin identificar')===g.empleador&&hasMonthlyReceipt(r.costo)).map(r=><li key={r.employee_id}>{r.nombre} · {r.costo.periodo_base_declarada}</li>)}</ul>
              {!g.con_recibo_registrado&&<p className="text-slate-500">No se encontraron importes de recibo mensual con período identificado en este grupo.</p>}
            </details>
          </div>)}
        </div>
      </Card>
      <Card className="p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h3 className="flex items-center gap-2 font-bold">
              <CalendarDays className="h-4 w-4 text-blue-500"/> Provisiones por sucursal
              <InfoTip
                title="Tarjetas diferenciadas por sucursal"
                text="Cada tarjeta muestra la suma por sucursal. Verde: SAC. Azul: cargas patronales estimadas. Los importes se expresan en el período seleccionado."
                align="left"
                position="bottom"
              />
            </h3>
            <p className="text-xs text-slate-500">Azul: Misión (Entrada, Savio) · Naranja: Il Comendatori (Ruta 26, Colectora)</p>
          </div>
          <div className="inline-flex items-center gap-1 rounded-xl border border-slate-200 bg-slate-50 p-1 dark:border-slate-800 dark:bg-slate-900">
            {periods.map(p=>(
              <button
                key={p}
                type="button"
                onClick={()=>setPeriod(p)}
                className={'rounded-lg px-3 py-1 text-xs font-semibold transition-colors cursor-pointer '+(period===p?'bg-blue-600 text-white shadow-xs':'text-slate-600 hover:text-slate-900 dark:text-slate-300 dark:hover:text-white')}
              >
                {labelPeriod[p]}
              </button>
            ))}
          </div>
        </div>
        <div className="mt-4"><BranchProvisionCards data={data} period={period}/></div>
        <div className="mt-4 flex flex-wrap items-center justify-between gap-2">
          <div><h4 className="text-base font-bold">Detalle por trabajador</h4><p className="text-xs text-slate-500">Sueldos y bases siempre mensuales o por pago; las dos columnas de ahorro siguen el período seleccionado.</p></div>
          <label className="text-xs text-slate-500">Buscar trabajador <input className={control+' ml-2'} value={search} onChange={e=>setSearch(e.target.value)}/></label>
          <span className="text-xs text-slate-500">{rows.length} de {data.items.length}</span>
        </div>
        <div className="mt-3 overflow-x-auto"><table className="min-w-[1050px] w-full text-left text-xs">
          <thead className="text-slate-500"><tr>{['Trabajador','Pago semanal','Pagos del mes','Sueldo previsto del mes','Base habitual y extras (SAC)','SAC a reservar / '+periodLabel[period],'Base patronal mensual','Patronal a reservar / '+periodLabel[period]].map(x=><th key={x} className="p-2 align-bottom">{x}</th>)}</tr></thead>
          <tbody>{rows.map(r=>{
            const c=r.costo,p=c.calendario_pago,sac=c.sac_plan;
            const receipt=hasMonthlyReceipt(c);
            const excluded=c.patronal_excluida_caja===true;
            const documented=receipt&&c.fuente_base_patronal==='remunerativo_declarado';
            const baseLabel=excluded?(c.fuente_exclusion_patronal==='padron_excel_provisional'?'Sin desembolso previsto · padrón Excel':'Sin desembolso previsto · no registrado'):documented?'Remunerativo de recibo':c.fuente_base_patronal==='bruto_declarado_sin_desglose'?'Bruto sin desglose · provisional':'Base provisional';
            const best=sac?.meses.find(m=>m.mes===sac.mes_mayor);
            const selected=sac?.meses.find(m=>m.mes===data.mes);
            return <React.Fragment key={r.employee_id}>
              <tr className="border-t border-slate-200 align-top dark:border-slate-800">
                <td className="p-2"><div className="font-semibold">{r.nombre}</div><div className="text-slate-500">{r.local} · {r.empleador_calculo||'Sin empleador identificado'}</div><div className={receipt?'text-emerald-600 dark:text-emerald-300':'text-amber-700 dark:text-amber-300'}>{receipt?'Recibo mensual registrado':'Sin recibo mensual confirmado'}</div></td>
                <td className="p-2 font-semibold tabular-nums">{provisionARS(p?.semanal_ars)}{p?.fuente_importe==='mensual_dividido_4'&&<p className="font-normal text-slate-500">Estimado (ficha / 4)</p>}</td>
                <td className="p-2"><b>{p?.cantidad_pagos??'—'} {p?.cantidad_pagos===1?'pago':'pagos'}</b>{p?.frecuencia!=='mensual'&&p&&<p className="text-slate-500">{p.dia_nombre}</p>}{p?.frecuencia==='quincenal'&&<p className="text-slate-500">{provisionARS(p.quincenal_ars)} / quincena (referencia)</p>}</td>
                <td className="p-2 font-semibold tabular-nums">{provisionARS(c.bruto)}<p className="font-normal text-slate-500">{data.mes}</p></td>
                <td className="p-2 font-semibold tabular-nums">{provisionARS(c.base_sac_ars)}<p className="font-normal text-slate-500">{sac?.mes_mayor??'—'}{best?' · '+best.estado.toLowerCase():''}</p></td>
                <td className="p-2 font-bold tabular-nums text-emerald-700 dark:text-emerald-300">{provisionARS(r.provisiones.sac[period])}<p className="font-normal">Por {periodLabel[period]}</p></td>
                <td className="p-2 font-semibold tabular-nums">{provisionARS(c.base_patronal_ars)}<p className={'font-normal '+(documented?'text-slate-500':'text-amber-700 dark:text-amber-300')}>{baseLabel}{c.periodo_base_declarada?' · '+c.periodo_base_declarada:''}</p></td>
                <td className="p-2 font-bold tabular-nums text-blue-700 dark:text-blue-300">{provisionARS(r.provisiones.cargas_sociales[period])}<p className="font-normal">Por {periodLabel[period]}{c.patronal_pct!=null?' · '+c.patronal_pct+'%':''}</p>{excluded?<p className="font-normal text-slate-500">Flujo de caja</p>:!documented&&<p className="font-normal text-amber-700 dark:text-amber-300">Provisional</p>}</td>
              </tr>
              <tr><td colSpan={8} className="px-2 pb-2">
                <details className="rounded-lg border border-slate-200 p-2 dark:border-slate-800">
                  <summary className="cursor-pointer font-medium text-blue-600 dark:text-blue-400">Ver cálculo y desglose de {r.nombre}</summary>
                  <div className="mt-3 grid gap-4 lg:grid-cols-2">
                    <div className="space-y-2">
                      <h5 className="font-bold">Sueldo y aguinaldo</h5>
                      <dl className="grid grid-cols-[1fr_auto] gap-x-4 gap-y-1.5">
                        {p?.frecuencia==='semanal'&&p.semanal_ars!=null&&<>
                          <dt>Mes con 4 pagos (semanal × 4)</dt><dd className="text-right tabular-nums">{provisionARS(p.semanal_ars*4)}</dd>
                          <dt>Mes con 5 pagos (semanal × 5)</dt><dd className="text-right tabular-nums">{provisionARS(p.semanal_ars*5)}</dd>
                        </>}
                        <dt>Fechas previstas de pago ({data.mes})</dt><dd className="text-right">{p?.fechas_pago?.map(d=>d.slice(8)+'/'+d.slice(5,7)).join(', ')||'—'}</dd>
                        <dt>Sueldo previsto de este mes</dt><dd className="text-right font-semibold tabular-nums">{provisionARS(c.bruto)}</dd>
                        <dt>Remuneración registrada del mes {selected?' · '+selected.estado.toLowerCase():''}</dt><dd className="text-right tabular-nums">{provisionARS(selected?.real_ars)}</dd>
                        <dt>Base de ahorro SAC (habitual + extras)</dt><dd className="text-right tabular-nums">{provisionARS(c.base_sac_ars)}</dd>
                        <dt>SAC objetivo de caja del semestre (50% de la base)</dt><dd className="text-right font-semibold tabular-nums">{provisionARS(c.provision_sac_semestral)}</dd>
                        <dt>Provisión mensual SAC (meta / 6)</dt><dd className="text-right tabular-nums">{provisionARS(r.provisiones.sac.mensual)}</dd>
                        <dt>Meses cerrados del semestre</dt><dd className="text-right">{sac?.meses_cerrados??'—'} / 6</dd>
                      </dl>
                      <p className="text-slate-500">La meta habitual no cambia por un quinto viernes. Consultá Aguinaldo para ver las referencias fijas y por fechas de pago; Seguimiento muestra el ajuste por aportes reales.</p>
                    </div>
                    <div className="space-y-2">
                      <h5 className="font-bold">Base y componentes patronales · mes</h5>
                      <dl className="grid grid-cols-[1fr_auto] gap-x-4 gap-y-1.5">
                        <dt>Bruto mensual de recibo ({c.periodo_base_declarada||'sin período'})</dt><dd className="text-right tabular-nums">{provisionARS(c.bruto_declarado_ars)}</dd>
                        <dt>Remunerativo de recibo</dt><dd className="text-right tabular-nums">{provisionARS(c.remunerativo_declarado_ars)}</dd>
                        <dt>Base usada ({baseLabel})</dt><dd className="text-right tabular-nums">{provisionARS(c.base_patronal_ars)}</dd>
                        <dt>Contribución sobre sueldo (tasa {c.patronal_pct??'—'}%)</dt><dd className="text-right tabular-nums">{provisionARS(c.cargas_patronales)}</dd>
                        <dt>Previsión de contribución sobre SAC de esa base</dt><dd className="text-right tabular-nums">{provisionARS(c.cargas_sac)}</dd>
                        <dt>Previsión de contribución sobre plus</dt><dd className="text-right tabular-nums">{provisionARS(c.cargas_plus)}</dd>
                        <dt>Total patronal estimado al mes</dt><dd className="text-right font-bold tabular-nums">{provisionARS(r.provisiones.cargas_sociales.mensual)}</dd>
                        <dt>Fecha de antigüedad / vacaciones</dt><dd className="text-right">{c.fecha_base_antiguedad||'Sin registrar'} · {c.dias_vacaciones_referencia??'—'} días</dd>
                        {c.vacation_cash_plan&&<><dt>Meta de caja vacacional</dt><dd className="text-right tabular-nums">{provisionARS(c.vacation_cash_plan.objetivo_ars)}</dd>
                        <dt>Plazo de ahorro</dt><dd className="text-right">{c.vacation_cash_plan.meses_ahorro} meses</dd>
                        <dt>Ahorro diario ({c.vacation_cash_plan.dias_mes} días)</dt><dd className="text-right tabular-nums">{provisionARS(c.vacation_cash_plan.diario_ars)}</dd></>}
                      </dl>
                      {excluded?<p className="text-slate-500">Sin desembolso patronal previsto según situación registral/padrón. No modifica obligaciones ni registros.</p>:!documented&&<p className="text-amber-700 dark:text-amber-300">La base requiere validación. No se presume que la falta de recibo elimina contribuciones.</p>}
                    </div>
                  </div>
                  <table className="mt-3 w-full text-left text-xs">
                    <thead className="text-slate-500"><tr><th className="p-2">Concepto</th>{periods.map(p=><th key={p} className="p-2 text-right">{labelPeriod[p]}</th>)}</tr></thead>
                    <tbody>{concepts.map(k=><tr key={k.key} className="border-t border-slate-200 dark:border-slate-800"><td className="p-2">{k.label}</td>{periods.map(p=><td key={p} className="p-2 text-right tabular-nums">{provisionARS(r.provisiones[k.key][p])}</td>)}</tr>)}</tbody>
                  </table>
                  <p className="mt-1 font-bold">Costo mensual estimado (sueldo previsto + reserva adicional): {provisionARS(c.costo_total_mensual)}</p>
                  <p className="mt-1 text-slate-500">Importes pendientes (—) no equivalen a cero. La liquidez vacacional no se suma nuevamente al costo.</p>
                </details>
              </td></tr>
            </React.Fragment>;
          })}</tbody>
        </table>{!rows.length&&<p className="p-4 text-sm text-slate-500">No hay trabajadores que coincidan.</p>}</div>
      </Card>
      <Card className="p-4 text-xs text-slate-500">No conectado a Mercado Pago. Los objetivos de ahorro no reflejan depósitos ni saldos reales. Las bases documentadas y provisionales están identificadas. Los importes pendientes no son cero. La liquidación, conceptos no remunerativos, ART y F.931 requieren validación contable.</Card>
    </>}
  </div>;
}
