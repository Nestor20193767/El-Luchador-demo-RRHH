import React,{useState} from 'react';
import {toast} from 'sonner';
import {api} from '../lib/api';
import type {TrackingItem} from '../types/provisionTracking';
import {Badge,Button,Input} from './ui/primitives';

const money=(c:number|null|undefined)=>c==null?'—':new Intl.NumberFormat('es-AR',{style:'currency',currency:'ARS'}).format(c/100);
const dateAR=(s:string)=>s.split('-').reverse().join('/');

export function FinancialFundingReview({item,cutoff,canReconcile,onSaved}:{item:TrackingItem;cutoff:string;canReconcile:boolean;onSaved:()=>void}){
  const [external,setExternal]=useState('');
  const [note,setNote]=useState('');
  const [id,setId]=useState('');
  const [busy,setBusy]=useState(false);
  const p=item.plan_ajustado;
  const agenda=item.agenda_vacacional;
  const raw=external.trim().replace(',','.');
  const externalCents=/^\d+(\.\d{1,2})?$/.test(raw)?Math.round(Number(raw)*100):null;
  const valid=externalCents!=null&&Number.isSafeInteger(externalCents)&&externalCents<=1e14&&note.trim().length>0&&note.trim().length<=500;
  const delta=externalCents!=null&&Number.isSafeInteger(externalCents)?externalCents-item.saldo_reserva:null;
  const save=async()=>{
    if(!valid||!canReconcile||busy)return;
    const key=id||crypto.randomUUID();
    setId(key);setBusy(true);
    try{
      await api.saveProvisionReconciliation({id:key,local:item.local,concepto:item.concepto,fecha:cutoff,
        saldo_externo_ars:raw,saldo_sistema_centavos:item.saldo_reserva,nota:note.trim()});
      toast.success('Conciliación guardada sin modificar la reserva.');
      setExternal('');setNote('');setId('');onSaved();
    }catch(e){toast.error(e instanceof Error?e.message:'No se pudo guardar la conciliación');}
    finally{setBusy(false);}
  };
  return <div className="mt-4 space-y-3">
    {p&&<section className="rounded-xl border border-emerald-500/30 bg-emerald-500/[0.05] p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h4 className="font-semibold">Ahorro recalculado al {dateAR(cutoff)}</h4>
        {p.parcial&&<Badge variant="warning">Parcial · {p.sin_base} sin base</Badge>}
        {p.vencido&&<Badge variant="danger">Fecha objetivo vencida</Badge>}
      </div>
      <div className="mt-3 grid gap-3 sm:grid-cols-3">
        <div><p className="text-xs text-slate-500">Meta vigente del ciclo</p><p className="font-bold tabular-nums">{money(p.meta_ciclo_centavos)}</p></div>
        <div><p className="text-xs text-slate-500">Aportes netos del ciclo</p><p className="font-bold tabular-nums">{money(p.aportes_netos_ciclo_centavos)}</p></div>
        <div><p className="text-xs text-slate-500">Faltante de financiación</p><p className="font-bold tabular-nums">{money(p.faltante_centavos)}</p></div>
        <div><p className="text-xs text-slate-500">Cuota por mes restante ({p.meses_restantes})</p><p className="font-bold tabular-nums">{money(p.cuota_mes_centavos)}</p></div>
        <div><p className="text-xs text-slate-500">A apartar por día (quedan {p.dias_restantes_mes}, hoy incluido)</p><p className="font-bold tabular-nums text-emerald-600 dark:text-emerald-300">{money(p.cuota_diaria_centavos)}</p></div>
        <div><p className="text-xs text-slate-500">Fecha objetivo de ahorro</p><p className="font-bold">{dateAR(p.fecha_limite)}</p></div>
      </div>
      <p className="mt-2 text-xs text-slate-500">Se actualiza con el sueldo, extras registrados y movimientos del ciclo. Los pagos con reserva no descuentan dos veces lo que ya se aportó; un retiro sí reduce el aporte neto. Saldo de ciclos anteriores no asignado automáticamente: {money(p.saldo_anterior_no_asignado_centavos)}. No reemplaza las metas fijadas ni realiza transferencias.</p>
      {p.vencido&&<p className="mt-1 text-xs text-amber-700 dark:text-amber-300">Revisar el faltante mediante una nueva planificación; no se genera una cuota diaria retroactiva.</p>}
    </section>}
    {agenda&&<section className="rounded-xl border border-violet-500/30 bg-violet-500/[0.05] p-4">
      <h4 className="font-semibold">Previsión por vacaciones aprobadas · próximos 365 días</h4>
      <p className="mt-1 text-xs text-slate-500">Períodos futuros sin confirmación de pago, valorados con el sueldo habitual. Fecha objetivo de caja: día anterior al inicio (o hoy si ya es inmediato). No es liquidación legal.</p>
      <div className="mt-3 grid gap-3 sm:grid-cols-3">
        <div><p className="text-xs text-slate-500">Total programado conocido</p><p className="font-bold">{money(agenda.total_centavos)}</p></div>
        <div><p className="text-xs text-slate-500">Faltante si se usa todo el saldo registrado</p><p className="font-bold">{money(agenda.faltante_centavos)}</p></div>
        <div><p className="text-xs text-slate-500">Ahorro diario uniforme desde hoy</p><p className="font-bold text-violet-600 dark:text-violet-300">{money(agenda.diario_referencia_centavos)}</p></div>
      </div>
      <p className="mt-2 text-xs text-slate-500">Escenario sin asignación automática: supone que el saldo de esta bolsa está disponible para estos períodos. No incluye vacaciones sin fechas aprobadas; mantener también la referencia anual por legajo. {agenda.vencidos_por_verificar} períodos iniciados con pago sin confirmar · {agenda.sin_base} futuros sin base · {agenda.conflictos} solapamientos omitidos para revisión.</p>
      {!!agenda.periodos.length&&<div className="mt-3 max-h-64 overflow-auto"><table className="w-full text-left text-xs">
        <thead><tr><th>Trabajador</th><th>Objetivo de caja</th><th>Días</th><th>Importe</th></tr></thead>
        <tbody>{agenda.periodos.map(r=><tr key={r.employee_id+'|'+r.inicio+'|'+r.fin} className="border-t border-slate-200 dark:border-slate-800"><td className="py-2">{r.nombre}</td><td>{dateAR(r.fecha_objetivo)}</td><td>{r.dias}</td><td>{money(r.objetivo_centavos)}</td></tr>)}</tbody>
      </table></div>}
      {!agenda.periodos.length&&<p className="mt-2 text-sm text-slate-500">No hay períodos futuros aprobados sin confirmación de pago para esta sucursal.</p>}
    </section>}
    {canReconcile&&<section className="rounded-xl border border-slate-200 p-4 dark:border-slate-800">
      <h4 className="font-semibold">Conciliación manual con Mercado Pago</h4>
      <p className="mt-1 text-xs text-slate-500">Compará el saldo real de esta reserva y sucursal al {dateAR(cutoff)} con el saldo registrado. No incluye otras bolsas ni conecta con Mercado Pago.</p>
      <div className="mt-3 grid gap-3 sm:grid-cols-3">
        <div><p className="text-xs text-slate-500">Saldo del sistema</p><p className="font-bold tabular-nums">{money(item.saldo_reserva)}</p></div>
        <label className="text-xs text-slate-500">Saldo externo real (ARS)<Input className="mt-1 w-full" type="text" inputMode="decimal" value={external} onChange={e=>{setExternal(e.target.value);setId('');}} placeholder="0,00"/></label>
        <div><p className="text-xs text-slate-500">Diferencia (externo − sistema)</p><p className={'font-bold tabular-nums '+(delta===0?'text-emerald-600':delta!=null?'text-amber-600':'')}>{money(delta)}</p></div>
      </div>
      <div className="mt-3 flex flex-wrap items-end gap-2">
        <label className="min-w-48 flex-1 text-xs text-slate-500">Nota / referencia del extracto<Input className="mt-1 w-full" maxLength={500} value={note} onChange={e=>{setNote(e.target.value);setId('');}} placeholder="Ej. saldo de la bolsa SAC al cierre"/></label>
        <Button disabled={!valid||busy} onClick={save}>{busy?'Guardando…':'Guardar comparación'}</Button>
      </div>
      <p className="mt-2 text-xs text-slate-500">Guardar una comparación no crea ahorros, retiros ni pagos; si hay un movimiento faltante, registralo por separado con su fecha y comprobante.</p>
      {!!item.conciliaciones?.length&&<details className="mt-3 text-xs"><summary className="cursor-pointer font-semibold">Comparaciones guardadas ({item.conciliaciones.length})</summary><div className="max-h-72 overflow-auto">{item.conciliaciones.map(r=><div key={r.id} className="mt-2 border-t border-slate-200 pt-2 dark:border-slate-700">
        <p><b>{dateAR(r.fecha)}</b> · Externo {money(r.saldo_externo_centavos)} · Sistema {money(r.saldo_sistema_centavos)} · Diferencia {money(r.diferencia_centavos)}</p><p className="text-slate-500">{r.nota}</p>
      </div>)}</div></details>}
    </section>}
  </div>;
}
