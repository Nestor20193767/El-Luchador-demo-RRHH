import type {ReactNode} from 'react';
import {Cell,Pie,PieChart,ResponsiveContainer,Tooltip} from 'recharts';
import {ChevronDown} from 'lucide-react';
import type {LaborProvisionRow,LaborSummary,ProvisionPeriod,PatronalConcept} from '../types/rrhh';
import {Badge} from './ui/primitives';
import {PatronalDetailTable} from './PatronalDetailTable';
import {PlusVacationDetail} from './PlusVacationDetail';
const ars=(v:number|null|undefined)=>v==null?'—':v.toLocaleString('es-AR',{style:'currency',currency:'ARS',minimumFractionDigits:2,maximumFractionDigits:2});
export const knownSum=(values:(number|null|undefined)[])=>{
  const known=values.filter((v):v is number=>v!=null&&Number.isFinite(v));
  return known.length?Math.round(known.reduce((n,v)=>n+v,0)*100)/100:null;
};
export const patronalTotal=(g:LaborSummary|LaborProvisionRow,period:ProvisionPeriod)=>knownSum([g.provisiones.cargas_sociales[period],g.provisiones.art[period]]);
const palette=['#3b82f6','#14b8a6','#a78bfa','#22c55e','#f59e0b','#ef4444','#64748b','#f97316','#ec4899','#06b6d4','#6366f1','#84cc16','#d97706','#94a3b8'];
function Distribution({items,title}:{items:{label:string;value:number|null}[];title:string}) {
  const rows=items.filter((r):r is {label:string;value:number}=>r.value!=null&&r.value>0);
  const total=knownSum(rows.map(r=>r.value));
  if(!total)return <p className="text-slate-500 text-xs">Sin importes positivos informados para distribuir.</p>;
  return <div className="rounded-xl border border-slate-200 dark:border-slate-800 p-3">
    <h4 className="font-semibold text-sm">{title}</h4>
    <div className="grid gap-2 sm:grid-cols-[minmax(160px,1fr)_1fr] items-center">
      <div className="relative h-52 min-w-0"><ResponsiveContainer width="100%" height="100%"><PieChart><Pie data={rows} dataKey="value" nameKey="label" innerRadius="53%" outerRadius="85%" paddingAngle={1}>{rows.map((r,i)=><Cell key={r.label} fill={palette[i%palette.length]} stroke="transparent"/>)}</Pie><Tooltip formatter={(v:number)=>ars(v)} /></PieChart></ResponsiveContainer><div className="pointer-events-none absolute inset-0 flex flex-col justify-center items-center text-xs"><b>{ars(total)}</b><span className="text-slate-500">Importes conocidos</span></div></div>
      <div className="space-y-1.5 text-xs">{rows.map((r,i)=><div className="grid grid-cols-[12px_1fr_auto] gap-2 items-center" key={r.label}><span className="h-3 w-3 rounded-sm" style={{backgroundColor:palette[i%palette.length]}}/><span>{r.label}</span><b className="tabular-nums">{(100*r.value/total).toLocaleString('es-AR',{maximumFractionDigits:1})}%</b></div>)}</div>
    </div>
  </div>;
}
export function CostDistribution({summary}:{summary:LaborSummary}) {
  const d=summary.desglose_costo_mensual;
  if(!d)return null;
  return <Distribution title="Distribución del costo laboral mensual conocido" items={[
    {label:'Sueldos',value:d.bruto},{label:'SAC',value:d.provision_sac},
    {label:'Cargas sociales (incl. ART)',value:knownSum([d.provision_cargas_sociales,d.provision_art])},
    {label:'Plus vacacional',value:d.provision_plus_vacacional}
  ]}/>;
}
export function PatronalAggregate({rows,summary}:{rows:LaborProvisionRow[];summary:LaborSummary}) {
  const profiles=rows.filter(r=>!!r.costo.patronal_detalle);
  const groups=new Map<string,{concepto:PatronalConcept;items:PatronalConcept[]}>();
  for(const r of profiles)for(const c of r.costo.patronal_detalle!.conceptos){
    const g=groups.get(c.codigo);if(g)g.items.push(c);else groups.set(c.codigo,{concepto:c,items:[c]});
  }
  const codes=['jubilacion','pami','fne','aaff','obra_social','diferencial_os','diferencial_os_nr','osecac','art_variable','art_fija','seguro_vida'];
  const terms=[...groups.values()].sort((a,b)=>codes.indexOf(a.concepto.codigo)-codes.indexOf(b.concepto.codigo));
  const ordinary=knownSum(terms.filter(t=>t.concepto.grupo==='ordinaria').flatMap(t=>t.items.map(r=>r.importe_ars)));
  const sac=knownSum(profiles.flatMap(r=>r.costo.patronal_detalle!.conceptos.map(c=>c.sobre_sac_ars)));
  const plus=knownSum(profiles.flatMap(r=>r.costo.patronal_detalle!.conceptos.map(c=>c.sobre_plus_ars)));
  const other=rows.filter(r=>!r.costo.patronal_detalle&&!r.costo.patronal_excluida_caja);
  const provisional=knownSum(other.map(r=>patronalTotal(r,'mensual')));
  const excluded=rows.filter(r=>r.costo.patronal_excluida_caja).length;
  const total=patronalTotal(summary,'mensual');
  const slices=[...terms.map(t=>({label:t.concepto.concepto,value:knownSum(t.items.map(c=>c.importe_ars))})),{label:'Previsión sobre SAC',value:sac},{label:'Previsión sobre plus',value:plus},{label:'Estimaciones sin perfil',value:provisional}];
  const row=(label:string,value:number|null,style='')=><tr className={'border-t border-slate-200 dark:border-slate-800 '+style} key={label}><td className="p-2" colSpan={3}>{label}</td><td className="p-2 text-right tabular-nums">{ars(value)}</td></tr>;
  return <div className="space-y-3 text-xs">
    <div className="flex flex-wrap gap-2"><Badge variant="success">{profiles.length} perfiles</Badge><Badge variant="warning">{other.length} sin perfil / pendientes</Badge><Badge variant="outline">{excluded} sin desembolso previsto</Badge></div>
    <div className="overflow-x-auto"><table className="w-full text-left"><thead className="text-slate-500"><tr><th className="p-2">Concepto</th><th className="p-2">Tasa</th><th className="p-2 text-right">Registrados</th><th className="p-2 text-right">Importe mensual</th></tr></thead><tbody>
      {<Group terms={terms.filter(t=>t.concepto.grupo==='ordinaria')}/>}
      {row('Subtotal ordinario (incluido arriba, no se suma nuevamente)',ordinary,'bg-slate-500/10 font-semibold')}
      {<Group terms={terms.filter(t=>t.concepto.grupo!=='ordinaria')}/>}
      {row('Previsión sobre SAC de perfiles',sac)}
      {row('Previsión sobre plus de perfiles',plus)}
      {row('Estimaciones sin perfil (incluyen ART informada)',provisional)}
      {row('Total conocido del empleador (incl. ART)',total,'font-bold text-blue-600 dark:text-blue-300')}
    </tbody></table></div>
    <p className="text-slate-500">Importes según perfiles individuales y referencias provisionales. Las tasas pueden usar bases distintas; no se presume cero para conceptos ausentes. Los subtotales no se suman nuevamente.</p>
    <Distribution title="Distribución de cargas sociales y previsiones" items={slices}/>
  </div>;
}
function Group({terms}:{terms:{concepto:PatronalConcept;items:PatronalConcept[]}[]}) {
  return <>{terms.map(t=>{const rates=[...new Set(t.items.map(r=>r.tasa_pct))];return <tr key={t.concepto.codigo} className="border-t border-slate-200 dark:border-slate-800"><td className="p-2">{t.concepto.concepto}</td><td className="p-2">{t.concepto.tipo==='fijo'?'Fijo':rates.length===1?rates[0]+' %':'Variable por trabajador'}</td><td className="p-2 text-right">{t.items.length}</td><td className="p-2 text-right tabular-nums">{ars(knownSum(t.items.map(c=>c.importe_ars)))}</td></tr>})}</>;
}
export function WorkerReserveDetail({row:r,month,period}:{row:LaborProvisionRow;month:string;period:ProvisionPeriod}) {
  const c=r.costo,p=c.calendario_pago,s=c.sac_plan,m=s?.meses.find(m=>m.mes===month),v=c.vacation_cash_plan;
  const source=c.patronal_detalle?'Perfil individual':c.patronal_excluida_caja?'Sin desembolso previsto':'Pendiente / estimación';
  const line=(label:string,value:ReactNode,strong=false)=><div className={'flex justify-between gap-3 '+(strong?'font-bold':'')} key={label}><span className="text-slate-500">{label}</span><span className="text-right tabular-nums">{value}</span></div>;
  return <details className="rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/30">
    <summary className="cursor-pointer list-none px-3 py-3 flex gap-3 items-center flex-wrap"><ChevronDown className="h-4 w-4 text-slate-500"/><div className="flex-1 min-w-[140px]"><b>{r.nombre}</b><p className="text-xs text-slate-500">{r.empleador_calculo??'Sin empleador'} · {r.unidad_negocio}</p></div><Badge variant={c.patronal_detalle?'success':c.patronal_excluida_caja?'outline':'warning'}>{source}</Badge><div className="min-w-[115px] text-xs text-right"><p className="text-slate-500">Sueldo mes</p><b>{ars(c.bruto)}</b></div><div className="min-w-[105px] text-xs text-right"><p className="text-slate-500">Reserva SAC</p><b className="text-emerald-500">{ars(r.provisiones.sac[period])}</b></div><div className="min-w-[105px] text-xs text-right"><p className="text-slate-500">Cargas sociales (incl. ART)</p><b className="text-blue-500">{ars(patronalTotal(r,period))}</b></div></summary>
    <div className="p-3 border-t dark:border-slate-800 space-y-3 text-xs">
      <div className="grid gap-3 md:grid-cols-2"><div className="rounded-lg border dark:border-slate-700 p-3 space-y-2">
        <h5 className="font-bold text-sm">Sueldo y aguinaldo</h5>
        {line('Sueldo habitual mensual',ars(s?.ahorro_base_habitual_ars??p?.mensual_ficha_ars))}
        {line('Pago semanal',ars(p?.semanal_ars))}
        {line('Ordinario registrado',ars(m?.registrado?.ordinario_ars))}
        {line('Horas extras / adicionales registrados',ars(m?.registrado?.extras_ars))}
        {line('Sueldo mensual registrado',ars(m?.real_ars))}
        {line('Sueldo previsto del mes',ars(c.bruto))}
        {line('Mayor mes del semestre',s?.ahorro_mes_mayor?(s.ahorro_mes_mayor+' · '+(s.ahorro_estado_mayor??'')):'—')}
        {line('Base SAC',ars(c.base_sac_ars))}
        {line('SAC objetivo · 50%',ars(c.provision_sac_semestral),true)}
        {line('Ahorro mensual SAC · meta / 6',ars(r.provisiones.sac.mensual),true)}
        {line('Ahorro diario SAC',ars(r.provisiones.sac.diario))}
      </div><div className="rounded-lg border dark:border-slate-700 p-3 space-y-2">
        <h5 className="font-bold text-sm">Ahorro de vacaciones (liquidez)</h5>
        {v?.fecha_objetivo?<>{line('Fecha de ingreso',v.fecha_ingreso??'Sin registrar')}
          {line('Antigüedad usada',v.fecha_base_antiguedad??'Sin registrar')}
          {line('Fecha objetivo',v.fecha_objetivo)}
          {line('Días de vacaciones del período',v.dias_vacaciones??'Pendiente')}
          {line('Días con pago confirmado',v.dias_pagados_confirmados)}
          {line('Días a financiar',v.dias_a_financiar??'Pendiente')}
          {line('Meta completa',ars(v.total_ars))}
          {line('Meta pendiente de pago',ars(v.objetivo_ars),true)}
          {line('Cálculo',ars(v.base_ars)+' / '+v.divisor_base+' × '+(v.dias_a_financiar??'—')+' días')}
          {line('Inicio de ahorro / meses',v.inicio_ahorro?(v.inicio_ahorro+' · '+v.meses_ahorro):'—')}
          {v.pendiente&&<p className="text-amber-600 dark:text-amber-300">{v.pendiente}</p>}
          <p className="text-slate-500">{v.criterio}</p>
        </>:<>{line('Ingreso / antigüedad',c.fecha_base_antiguedad??'Sin registrar')}
          {line('Días de referencia',c.dias_vacaciones_referencia??'Pendiente')}
          {line('Saldo por imputar',c.vacation_reserve_status?.saldo_periodo??'Pendiente')}
          {line('Meta de caja',ars(v?.objetivo_ars))}
        </>}
        {line('Ahorro mensual',ars(r.provisiones.vacaciones_liquidez.mensual))}
        {line('Ahorro diario',ars(r.provisiones.vacaciones_liquidez.diario))}
        <PlusVacationDetail cost={c}/>
      </div></div>
      <details className="rounded-lg border border-blue-500/30 p-3"><summary className="cursor-pointer font-semibold text-blue-500">Cargas sociales (incl. ART) · {ars(patronalTotal(r,'mensual'))}/mes</summary>
        <div className="mt-2">{c.patronal_detalle?<PatronalDetailTable detail={c.patronal_detalle}/>:<p className="text-amber-600 dark:text-amber-300">{c.patronal_excluida_caja?'Sin desembolso previsto según clasificación disponible; no es una exención.':'Sin perfil detallado. Importe provisional; falta validar el recibo y los conceptos aplicables.'}</p>}</div>
      </details>
      <table className="w-full text-left"><thead className="text-slate-500"><tr><th>Concepto</th><th className="text-right">Día</th><th className="text-right">Semana</th><th className="text-right">Mes</th></tr></thead><tbody>
        {(['sac','cargas_sociales','plus_vacacional','reserva_adicional','vacaciones_liquidez'] as const).map(k=><tr className="border-t dark:border-slate-800" key={k}><td className="py-2">{{sac:'SAC',cargas_sociales:'Cargas sociales (incl. ART)',plus_vacacional:'Plus vacacional',reserva_adicional:'Reserva adicional',vacaciones_liquidez:'Vacaciones · liquidez'}[k]}</td>{(['diario','semanal','mensual'] as const).map(p=><td className="text-right tabular-nums" key={p}>{ars(k==='cargas_sociales'?patronalTotal(r,p):r.provisiones[k][p])}</td>)}</tr>)}
      </tbody></table><p className="font-semibold">Costo mensual estimado: {ars(c.costo_total_mensual)}</p>
    </div>
  </details>;
}
