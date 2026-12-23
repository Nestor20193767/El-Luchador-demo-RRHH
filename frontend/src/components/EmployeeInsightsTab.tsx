import React, { useEffect, useState } from 'react';
import { Activity, Clock, DollarSign, FileText, History, ShieldCheck, Wallet } from 'lucide-react';
import { api } from '../lib/api';
import { formatARS } from '../lib/utils';
import { Badge, Skeleton } from './ui/primitives';

export function EmployeeInsightsTab({
  employeeId,
  role,
}: {
  employeeId: string;
  role: string;
}) {
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [catFilter, setCatFilter] = useState('Todos');

  useEffect(() => {
    let active = true;
    setLoading(true);
    api
      .getEmployeeInsights(employeeId, role)
      .then((res) => {
        if (active) setData(res);
      })
      .catch(() => {
        if (active) setData(null);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [employeeId, role]);

  if (loading) {
    return (
      <div className="space-y-3">
        <div className="grid gap-3 sm:grid-cols-2">
          <Skeleton className="h-24" />
          <Skeleton className="h-24" />
        </div>
        <Skeleton className="h-40" />
      </div>
    );
  }

  if (!data) {
    return <div className="text-xs text-slate-500">No se pudieron cargar los indicadores del trabajador.</div>;
  }

  const costos = data.costos;
  const metricas = data.metricas || {};
  const aus = metricas.ausentismo_por_tipo || {};
  const timeline: any[] = Array.isArray(data.timeline) ? data.timeline : [];
  const filteredTimeline = catFilter === 'Todos' ? timeline : timeline.filter((t) => t.categoria === catFilter);

  return (
    <div className="space-y-4">
      {/* Tarjetas de Costos Micro (ocultas para Supervisor de Área por RBAC) */}
      {costos ? (
        <div className="grid gap-3 sm:grid-cols-2">
          <div className="rounded-xl border border-blue-500/25 bg-blue-500/[0.04] p-3.5">
            <div className="flex items-center justify-between text-[11px] font-semibold uppercase text-blue-600 dark:text-blue-400">
              <span>Costo Empresa / Valor Hora</span>
              <DollarSign className="h-4 w-4" />
            </div>
            <div className="mt-1 font-mono text-lg font-bold text-slate-900 dark:text-white">
              {formatARS(costos.costo_empresa_mensual_ars)} <span className="text-xs font-normal text-slate-500">/mes</span>
            </div>
            <div className="mt-1 text-[11px] text-slate-500">
              Diario: <strong>{formatARS(costos.costo_diario_ars)}</strong> · Hora normal:{' '}
              <strong>{formatARS(costos.valor_hora_normal_ars)}</strong>
            </div>
          </div>

          <div className="rounded-xl border border-orange-500/25 bg-orange-500/[0.04] p-3.5">
            <div className="flex items-center justify-between text-[11px] font-semibold uppercase text-orange-600 dark:text-orange-400">
              <span>Hora Extra LCT (Art. 201)</span>
              <Clock className="h-4 w-4" />
            </div>
            <div className="mt-1 flex items-baseline gap-3 font-mono text-sm font-bold text-slate-900 dark:text-white">
              <span>+50%: {formatARS(costos.valor_hora_extra_50_ars)}</span>
              <span>+100%: {formatARS(costos.valor_hora_extra_100_ars)}</span>
            </div>
            <div className="mt-1 text-[11px] text-slate-500">
              Acumulado HE: <strong>{metricas.horas_extra_totales || 0}h</strong> ({formatARS(costos.costo_horas_extra_acumulado_ars)})
            </div>
          </div>

          <div className="rounded-xl border border-emerald-500/25 bg-emerald-500/[0.04] p-3.5">
            <div className="flex items-center justify-between text-[11px] font-semibold uppercase text-emerald-600 dark:text-emerald-400">
              <span>Aporte Diario Mercado Pago</span>
              <Wallet className="h-4 w-4" />
            </div>
            <div className="mt-1 font-mono text-base font-bold text-slate-900 dark:text-white">
              SAC: {formatARS(costos.aporte_sac_diario_mp_ars)}/día
            </div>
            <div className="mt-1 text-[11px] text-slate-500">
              Cargas: <strong>{formatARS(costos.aporte_cargas_diario_mp_ars)}/día</strong> · Anticipos saldo:{' '}
              <strong>{formatARS(costos.anticipos_saldo_ars)}</strong>
            </div>
          </div>

          <div className="rounded-xl border border-rose-500/25 bg-rose-500/[0.04] p-3.5">
            <div className="flex items-center justify-between text-[11px] font-semibold uppercase text-rose-600 dark:text-rose-400">
              <span>Ausentismo y Pérdida Estimada</span>
              <Activity className="h-4 w-4" />
            </div>
            <div className="mt-1 font-mono text-base font-bold text-rose-600 dark:text-rose-400">
              {formatARS(costos.costo_perdido_ausentismo_ars)}
            </div>
            <div className="mt-1 text-[11px] text-slate-500">
              Inasist: <strong>{aus.Inasistencia || 0}d</strong> · Enf: <strong>{aus.Enfermedad || 0}d</strong> · ART:{' '}
              <strong>{aus.ART || 0}d</strong> ({metricas.ausentismo_horas_totales || 0}h)
            </div>
          </div>
        </div>
      ) : (
        <div className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs text-slate-500 dark:border-slate-800 dark:bg-slate-900/50">
          Los montos salariales y costos están ocultos para el rol <strong>{role}</strong>.
        </div>
      )}

      {/* Indicadores Operativos Micro */}
      <div className="flex flex-wrap items-center gap-2 rounded-xl border border-slate-200 p-3 text-xs dark:border-slate-800">
        <Badge variant="primary">
          <ShieldCheck className="mr-1 h-3 w-3" /> Turno: {metricas.turno_preferido}
        </Badge>
        <Badge variant="outline">Horas Extra: {metricas.disponible_horas_extra}</Badge>
        <Badge variant="outline">Vacaciones LCT: {metricas.dias_vacaciones_lct ?? '—'} días</Badge>
        <Badge variant="outline">
          <FileText className="mr-1 h-3 w-3" /> {metricas.documentos_subidos || 0} doc(s) subidos
        </Badge>
      </div>

      {/* Historial Cronológico Unificado */}
      <div className="space-y-2.5 rounded-xl border border-slate-200 p-4 dark:border-slate-800">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-1.5 text-xs font-bold text-slate-900 dark:text-white">
            <History className="h-4 w-4 text-blue-500" />
            Historial Micro del Trabajador ({filteredTimeline.length})
          </div>
          <div className="flex flex-wrap gap-1">
            {['Todos', 'Licencias', 'Horas Extra', 'Traslados', 'Eventos', 'Uniformes'].map((c) => (
              <button
                key={c}
                type="button"
                onClick={() => setCatFilter(c)}
                className={`rounded-lg px-2 py-0.5 text-[11px] font-semibold cursor-pointer ${
                  catFilter === c
                    ? 'bg-blue-600 text-white'
                    : 'bg-slate-100 text-slate-600 hover:bg-slate-200 dark:bg-slate-800 dark:text-slate-300'
                }`}
              >
                {c}
              </button>
            ))}
          </div>
        </div>

        {filteredTimeline.length === 0 ? (
          <div className="py-4 text-center text-xs text-slate-500">
            Sin eventos registrados para esta categoría todavía.
          </div>
        ) : (
          <div className="max-h-64 space-y-2 overflow-y-auto pr-1">
            {filteredTimeline.map((item, idx) => (
              <div
                key={`${item.fecha}-${idx}`}
                className="flex items-start justify-between gap-3 rounded-lg border border-slate-200/70 bg-slate-50/70 px-3 py-2 text-xs dark:border-slate-800 dark:bg-slate-900/50"
              >
                <div className="min-w-0">
                  <div className="font-semibold text-slate-800 dark:text-slate-100">{item.titulo}</div>
                  {item.detalle && <div className="mt-0.5 text-[11px] text-slate-500">{item.detalle}</div>}
                </div>
                <div className="shrink-0 text-right">
                  <Badge variant="outline" className="text-[10px]">
                    {item.categoria}
                  </Badge>
                  <div className="mt-0.5 font-mono text-[10px] text-slate-400">{item.fecha || '—'}</div>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
