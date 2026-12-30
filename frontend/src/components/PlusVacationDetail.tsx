import type {CostoLaboral} from '../types/rrhh';
const ars=(n:number|null|undefined)=>n==null?'—':n.toLocaleString('es-AR',{style:'currency',currency:'ARS',minimumFractionDigits:2,maximumFractionDigits:2});
export function PlusVacationDetail({cost}:{cost:CostoLaboral}) {
  const p=cost.plus_vacacional_plan,v=cost.vacation_reserve_status;
  if(!p)return null;
  return <details className="my-3 rounded-xl border border-violet-500/30 bg-violet-500/5 p-3 text-xs">
    <summary className="cursor-pointer font-semibold text-violet-600 dark:text-violet-300">Ver cálculo de plus vacacional y días · {ars(p.reserva_mensual_ars)}/mes</summary>
    <dl className="mt-3 grid grid-cols-[1fr_auto] gap-x-3 gap-y-2">
      <dt>Sueldo mensual habitual</dt><dd className="text-right tabular-nums">{ars(p.base_mensual_ars)}</dd>
      <dt>Días de vacaciones de referencia</dt><dd className="text-right">{p.dias??'Pendiente'}</dd>
      <dt>Día vacacional (sueldo / 25)</dt><dd className="text-right tabular-nums">{ars(p.dia_vacacional_ars)}</dd>
      <dt>Día habitual (sueldo / 30)</dt><dd className="text-right tabular-nums">{ars(p.dia_habitual_ars)}</dd>
      <dt>Pago vacacional (sueldo / 25 × días)</dt><dd className="text-right tabular-nums">{ars(p.importe_vacacional_ars)}</dd>
      <dt>Pago habitual (sueldo / 30 × días)</dt><dd className="text-right tabular-nums">{ars(p.importe_habitual_ars)}</dd>
      <dt className="font-bold">Plus vacacional (diferencia)</dt><dd className="text-right font-bold tabular-nums">{ars(p.plus_total_ars)}</dd>
      <dt>Reserva mensual (plus / 12)</dt><dd className="text-right font-semibold tabular-nums">{ars(p.reserva_mensual_ars)}</dd>
    </dl>
    {v&&<div className="mt-3 border-t border-violet-500/20 pt-3">
      <p className="font-semibold">Vacaciones del período {v.anio}</p>
      <p className="text-slate-500">Antigüedad: {v.antiguedad_texto} · {v.fecha_base_antiguedad??'Sin fecha confirmada'}</p>
      <div className="mt-2 grid grid-cols-2 gap-2 sm:grid-cols-4">
        {[['Derecho',v.dias_derecho],['Imputados',v.dias_imputados],['Tomados confirmados',v.dias_tomados_confirmados],['Saldo por imputar',v.saldo_periodo]].map(([k,n])=><div key={k} className="rounded-md bg-slate-500/10 p-2"><div className="text-slate-500">{k}</div><b className="text-base">{n??'—'}</b></div>)}
      </div>
      <p className="mt-2 text-slate-500">Pagados confirmados: {v.dias_pagados_confirmados} días · {v.criterio}.</p>
      {v.dias_calendario_sin_periodo>0&&<p className="text-amber-600 dark:text-amber-300">{v.dias_calendario_sin_periodo} días del calendario sin período imputado; conciliar antes de cerrar saldo.</p>}
    </div>}
    <p className="mt-3 text-slate-500">El plus es el costo adicional. La liquidez y las contribuciones estimadas sobre el plus se muestran por separado; el ahorro no se reduce automáticamente por una solicitud aprobada.</p>
  </details>;
}
