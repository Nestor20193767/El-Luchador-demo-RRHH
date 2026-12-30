import type { PatronalDetail } from '../types/rrhh';

const money = (n:number|null|undefined) => n == null ? '—' : new Intl.NumberFormat('es-AR',{style:'currency',currency:'ARS',minimumFractionDigits:2}).format(n);

export function PatronalDetailTable({detail}:{detail:PatronalDetail}) {
  const groups=['ordinaria','adicional','art'];
  return <div className="space-y-2 text-xs">
    <p className="text-slate-500">{detail.empleador} · {detail.estado_base==='recibo_confirmado'?'Recibo del mes':'Proyección con perfil vigente'} {detail.periodo_perfil}</p>
    <div className="overflow-x-auto">
      <table className="w-full text-left tabular-nums">
        <thead className="text-slate-500"><tr><th className="p-2">Concepto</th><th className="p-2 text-right">Tasa</th><th className="p-2 text-right">Base</th><th className="p-2 text-right">Importe ARS</th></tr></thead>
        <tbody>
          {groups.map(group=><Group key={group} detail={detail} group={group}/>)}
          <tr className="border-t border-slate-300 font-bold dark:border-slate-600"><td className="p-2" colSpan={3}>Total cargas sociales (incl. ART)</td><td className="p-2 text-right">{money(detail.total_base_ars)}</td></tr>
        </tbody>
      </table>
    </div>
    <div className="rounded-lg border border-blue-500/25 bg-blue-500/5 p-3">
      <div className="flex justify-between gap-2"><span>Previsión sobre SAC</span><b>{money(detail.no_art_sac_ars==null&&detail.art_sac_ars==null?null:(detail.no_art_sac_ars??0)+(detail.art_sac_ars??0))}</b></div>
      <div className="flex justify-between gap-2"><span>Previsión sobre plus vacacional</span><b>{money(detail.no_art_plus_ars==null&&detail.art_plus_ars==null?null:(detail.no_art_plus_ars??0)+(detail.art_plus_ars??0))}</b></div>
      <div className="flex justify-between gap-2 border-t border-blue-500/20 pt-2 mt-2 font-bold"><span>Reserva mensual estimada</span><span>{money(detail.total_reserva_ars)}</span></div>
    </div>
    <p className="text-slate-500">Los importes fijos se contabilizan una sola vez. Las previsiones sobre SAC y plus son estimaciones, no importes liquidados.</p>
    {detail.no_informados.length>0&&<p className="text-amber-600 dark:text-amber-300">Hay {detail.no_informados.length} conceptos no informados; no se interpretan como cero ni exención. Revisar en Legajos.</p>}
  </div>;
}

import React from 'react';
function Group({detail,group}:{detail:PatronalDetail;group:string}) {
  const rows=detail.conceptos.filter(r=>r.grupo===group);
  return <React.Fragment>
    {rows.map(r=><tr className="border-t border-slate-200 dark:border-slate-800" key={r.codigo}>
      <td className="p-2">{r.concepto}{Math.abs(r.ajuste_formula_ars)>0.02&&<span className="block text-slate-500">Importe informado; diferencia por tasa impresa: {money(r.ajuste_formula_ars)}</span>}</td>
      <td className="p-2 text-right">{r.tipo==='fijo'?'Fijo':r.tasa_pct?.toLocaleString('es-AR')+' %'}</td><td className="p-2 text-right">{money(r.base_ars)}</td><td className="p-2 text-right">{money(r.importe_ars)}</td>
    </tr>)}
    {group==='ordinaria'&&rows.length>0&&<tr className="bg-slate-500/10 font-semibold">
      <td className="p-2">Subtotal ordinario{rows.length<5?' (parcial)':''}</td><td className="p-2 text-right">{detail.subtotal_ordinario_pct==null?'—':detail.subtotal_ordinario_pct+'% nominal'}</td><td></td><td className="p-2 text-right">{money(detail.subtotal_ordinario_ars)}</td>
    </tr>}
  </React.Fragment>;
}
