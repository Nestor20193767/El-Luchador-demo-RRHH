import React, { useEffect, useState } from 'react';
import { BellRing, Calculator, CalendarDays, PiggyBank, Wallet } from 'lucide-react';
import { toast } from 'sonner';
import { api } from '../lib/api';

import type { GlobalFilters, LaborProvisionsResponse, LaborRates, ProvisionKey, ProvisionPeriod } from '../types/rrhh';
import { Badge, Button, Card, InfoTip } from './ui/primitives';

function currentMonthAR() {
  const parts = new Intl.DateTimeFormat('en-CA', {timeZone: 'America/Argentina/Buenos_Aires', year:'numeric', month:'2-digit'}).formatToParts(new Date());
  return parts.find(p=>p.type==='year')?.value+'-'+parts.find(p=>p.type==='month')?.value;
}
const BRANCH_COMPANY: Record<string, string> = {
  Entrada: 'Misión',
  Savio: 'Misión',
  'Ruta 26': 'Il Comendatori',
  Colectora: 'Il Comendatori',
};
const concepts: {key:ProvisionKey;label:string;detail:string;tipTitle:string;tipText:string;tag?:{label:string;variant:'success'|'warning'|'primary'|'outline'}}[] = [
  {
    key:'sac',
    label:'Aguinaldo (SAC)',
    detail:'1/12 del salario de referencia (8,33%)',
    tipTitle:'¿Cuánto apartar solo para el Aguinaldo?',
    tipText:'Es 1/12 de la masa salarial mensual (8,33%). Si ahorrás este monto cada día durante 6 meses, llegás exacto al medio aguinaldo de Junio o Diciembre. Usá esta fila para la reserva de Aguinaldo en Mercado Pago.',
    tag:{label:'Usar para Aguinaldo (MP)',variant:'success'},
  },
  {
    key:'cargas_sociales',
    label:'Contribuciones patronales',
    detail:'Sobre salario, SAC y plus estimado',
    tipTitle:'Contribuciones Patronales (F.931 / AFIP)',
    tipText:'Porcentaje patronal provisional (24% o 26,4%) aplicado sobre salario + SAC. No se paga en mano al empleado: corresponde a cargas sociales (confirmar base formal con el contador).',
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
    tipText:'Es la SUMA de todo lo extra por encima del sueldo base: SAC + Contribuciones patronales + ART (si hay tasa) + Plus vacacional. No es solo aguinaldo: hoy suma SAC + Patronal.',
    tag:{label:'Suma SAC + Cargas',variant:'warning'},
  },
  {
    key:'vacaciones_liquidez',
    label:'Vacaciones · liquidez',
    detail:'Pago bruto completo / 12; no sumar dos veces al costo',
    tipTitle:'Liquidez para pago adelantado de vacaciones',
    tipText:'Referencia de caja para tener disponible el pago completo al inicio de las vacaciones. Es solo informativa y no se suma dos veces al costo laboral.',
  },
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
        const filteredAl=(alRes?.items||[]).filter((a:any)=>/sac|aguinaldo|mercado pago|reserva|salario/i.test(`${a.titulo||''} ${a.categoria||''} ${a.descripcion||''}`));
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
          <strong className="text-emerald-700 dark:text-emerald-300">¿Solo querés calcular cuánto ahorrar por día en Mercado Pago para el Aguinaldo?</strong>{' '}
          Guiate únicamente por el valor destacado en verde <strong className="text-emerald-700 dark:text-emerald-300">Aguinaldo (SAC)</strong> de cada sucursal. La línea <strong>Reserva adicional</strong> suma además las <em>Contribuciones patronales</em> (pasa el cursor por los íconos <span className="font-bold text-blue-500">ⓘ</span> para ver cada fórmula).
        </p>
      </div>

      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {[
          {
            title:'Salario mensual de referencia',
            value:result.costos.bruto,
            detail:'Suma de sueldos mensuales cargados',
            tipTitle:'Masa Salarial Mensual',
            tipText:'Suma de los sueldos mensuales de referencia de todos los trabajadores activos incluidos en el filtro actual.',
            align:'left' as const,
          },
          {
            title:'Aguinaldo (SAC) / día',
            value:result.provisiones.sac.diario,
            detail:`Solo aguinaldo · ${formatARS(result.provisiones.sac.mensual)} / mes (${data.dias_mes}d)`,
            tipTitle:'Ahorro diario solo para Aguinaldo (SAC)',
            tipText:`Es el 8,33% mensual (${formatARS(result.provisiones.sac.mensual)}) dividido los ${data.dias_mes} días corridos del mes. Acumulado 6 meses cubre el medio aguinaldo completo de todas las sucursales filtradas.`,
            highlight:true,
            align:'center' as const,
          },
          {
            title:'Reserva adicional / día',
            value:result.provisiones.reserva_adicional.diario,
            detail:`SAC + Patronal + ART + Plus (${data.dias_mes}d)`,
            tipTitle:'¿Qué incluye Reserva adicional / día?',
            tipText:'No es solo aguinaldo: suma Aguinaldo (SAC) + Contribuciones patronales (24% prov.) + ART informada + Plus vacacional, dividido los días corridos del mes.',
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
        <b>Estimación parcial:</b> {result.sin_salario} sin salario positivo · {result.sin_art} sin tasa ART · {result.sin_dias_vacaciones} sin días de vacaciones de referencia · {result.sin_empleador} sin empleador identificado. No se presumen valores faltantes ni se excluyen legalmente obligaciones por un estado registral. El período elegido distribuye la referencia actual, no reconstruye sueldos históricos.
      </Card>
      <Card className="p-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="flex items-center gap-2 font-bold">
            <Wallet className="h-4 w-4 text-blue-500"/> Objetivo de provisión por concepto
            <InfoTip
              title="Cómo leer esta tabla"
              text={`Cada fila separa un concepto distinto. La columna "Día" divide el monto mensual por ${data.dias_mes} días corridos del mes elegido. Si querés ahorrar solo para Aguinaldo en Mercado Pago, mirá la primera fila resaltada en verde.`}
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
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h3 className="flex items-center gap-2 font-bold">
              <CalendarDays className="h-4 w-4 text-blue-500"/> Provisiones por sucursal y trabajador
              <InfoTip
                title="Tarjetas diferenciadas por sucursal"
                text="Cada tarjeta corresponde a una sucursal específica (Azul = Misión, Naranja = Il Comendatori). La caja verde siempre te muestra cuánto ahorrar POR DÍA para el aguinaldo de ESA sucursal."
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
        <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {groups.map(g=>{
            const companyName=BRANCH_COMPANY[g.local]||'Sucursal';
            const isMision=companyName==='Misión';
            const sacMes=g.provisiones.sac.mensual;
            const sacDia=g.provisiones.sac.diario;
            const sacDia26=sacMes!=null?sacMes/26:null;
            const sacSemestral=sacMes!=null?sacMes*6:null;
            return <div
              key={g.local}
              className={'rounded-2xl border bg-white p-3.5 shadow-sm dark:bg-[#0F172A] border-t-4 '+(isMision?'border-slate-200 border-t-blue-500 dark:border-slate-800 dark:border-t-blue-500':'border-slate-200 border-t-orange-500 dark:border-slate-800 dark:border-t-orange-500')}
            >
              <div className="flex items-start justify-between gap-2">
                <div>
                  <p className="text-base font-extrabold tracking-tight text-slate-900 dark:text-white">{g.local}</p>
                  <p className="text-[11px] text-slate-500">{g.trabajadores} trabajadores · Vista: {labelPeriod[period]}</p>
                </div>
                <Badge variant={isMision?'primary':'warning'} className="text-[10px]">{companyName}</Badge>
              </div>

              {/* Caja destacada SIEMPRE visible: Ahorro diario Aguinaldo (SAC) */}
              <div className="mt-3 rounded-xl border border-emerald-500/30 bg-emerald-500/[0.08] p-2.5">
                <div className="flex items-center justify-between gap-1">
                  <span className="text-[11px] font-bold uppercase tracking-wide text-emerald-700 dark:text-emerald-300">
                    Ahorro diario SAC (MP)
                  </span>
                  <InfoTip
                    title={`Aguinaldo (SAC) · ${g.local}`}
                    text={`Para juntar el medio aguinaldo de ${g.local} (${formatARS(sacSemestral)} cada 6 meses), guardá ${formatARS(sacDia)} por día corrido (${data.dias_mes} días en este mes). Si solo separás 26 días operativos al mes, son ${formatARS(sacDia26)} / día.`}
                    align="right"
                  />
                </div>
                <p className="mt-0.5 font-mono text-lg font-extrabold text-emerald-700 dark:text-emerald-300 tabular-nums">
                  {formatARS(sacDia)} <span className="text-xs font-semibold">/ día</span>
                </p>
                <p className="text-[10px] text-emerald-700/80 dark:text-emerald-300/80">
                  26 días oper.: {formatARS(sacDia26)}/día · 6 meses: {formatARS(sacSemestral)}
                </p>
              </div>

              {/* Desglose según período elegido (Día / Semana / Mes) */}
              <div className="mt-3 space-y-1.5 border-t border-slate-100 pt-2.5 text-xs dark:border-slate-800">
                <div className="flex items-center justify-between gap-2">
                  <span className="flex items-center gap-1 text-slate-500">
                    SAC ({labelPeriod[period]})
                    <InfoTip title="Solo Aguinaldo (SAC)" text="Equivale a 1/12 del sueldo mensual de esta sucursal. No incluye cargas sociales." align="left"/>
                  </span>
                  <b className="font-mono text-slate-900 dark:text-white">{formatARS(g.provisiones.sac[period])}</b>
                </div>
                <div className="flex items-center justify-between gap-2">
                  <span className="flex items-center gap-1 text-slate-500">
                    Patronal ({labelPeriod[period]})
                    <InfoTip title="Contribuciones patronales" text="Cargas sociales estimadas (24% provisional sobre sueldo + SAC). Confirmar base imponible con contador." align="left"/>
                  </span>
                  <b className="font-mono text-slate-700 dark:text-slate-300">{formatARS(g.provisiones.cargas_sociales[period])}</b>
                </div>
                <div className="flex items-center justify-between gap-2 border-t border-dashed border-slate-200 pt-1.5 dark:border-slate-800">
                  <span className="flex items-center gap-1 font-semibold text-amber-700 dark:text-amber-300">
                    Reserva adicional
                    <InfoTip title="¿Qué es Reserva adicional?" text={`Suma TODO lo extra al sueldo de ${g.local}: SAC (${formatARS(g.provisiones.sac[period])}) + Patronal (${formatARS(g.provisiones.cargas_sociales[period])}) + ART + Plus. No usar si solo querés apartar aguinaldo.`} align="left"/>
                  </span>
                  <b className="font-mono text-amber-700 dark:text-amber-300">{formatARS(g.provisiones.reserva_adicional[period])}</b>
                </div>
              </div>
            </div>;
          })}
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
