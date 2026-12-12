import React, { useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import { Activity, AlertTriangle, CheckCircle2, Clock, EyeOff, FileWarning, ShieldCheck } from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api } from '../lib/api';
import { formatDateAR } from '../lib/utils';
import type { GlobalFilters } from '../types/rrhh';
import { Badge, Card, Skeleton } from '../components/ui/primitives';

export function MonitorPage({
  filters,
  anonymize,
}: {
  filters: GlobalFilters;
  anonymize: boolean;
}) {
  const [absenteeism, setAbsenteeism] = useState<any>(null);
  const [sanitary, setSanitary] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    Promise.all([
      api.getAbsenteeismMonitor(filters, anonymize),
      api.getSanitaryMonitor(filters, anonymize),
    ])
      .then(([a, s]) => {
        setAbsenteeism(a);
        setSanitary(s);
      })
      .finally(() => setLoading(false));
  }, [filters.razon_social, filters.local, anonymize]);

  if (loading || !absenteeism || !sanitary) {
    return (
      <div className="space-y-5">
        <Skeleton className="h-8 w-72" />
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
          {Array.from({ length: 5 }).map((_, i) => (
            <Skeleton key={i} className="h-24 w-full" />
          ))}
        </div>
        <div className="grid gap-4 lg:grid-cols-2">
          <Skeleton className="h-72 w-full" />
          <Skeleton className="h-72 w-full" />
        </div>
      </div>
    );
  }

  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant="primary">Monitor Gerencial V4</Badge>
            <Badge variant="outline">Misión (Azul) · Il Comendatori (Naranja)</Badge>
            {anonymize && (
              <Badge variant="warning">
                <EyeOff className="h-3 w-3" /> Modo Privacidad Activo
              </Badge>
            )}
          </div>
          <h1 className="mt-2 text-2xl font-extrabold tracking-tight text-slate-900 dark:text-white">
            Ausentismo, ETC y Libretas Sanitarias
          </h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            Ranking Top 10 de inasistencias separado de Enfermedad y ART, tendencia mensual y control de vencimientos sanitarios.
          </p>
        </div>
      </div>

      {/* KPIs de Ausentismo */}
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
        <Card className="p-4">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">Inasistencias</div>
          <div className="mt-1 font-mono text-2xl font-bold text-blue-600 dark:text-blue-400">
            {absenteeism.resumen.dias_inasistencia}d
          </div>
          <div className="text-[11px] text-slate-500">Sin mezclar Enfermedad/ART</div>
        </Card>
        <Card className="p-4">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">Enfermedad</div>
          <div className="mt-1 font-mono text-2xl font-bold text-amber-500">
            {absenteeism.resumen.dias_enfermedad}d
          </div>
          <div className="text-[11px] text-slate-500">Licencias médicas</div>
        </Card>
        <Card className="p-4">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">Licencia ART</div>
          <div className="mt-1 font-mono text-2xl font-bold text-rose-500">
            {absenteeism.resumen.dias_art}d
          </div>
          <div className="text-[11px] text-slate-500">Riesgos del trabajo</div>
        </Card>
        <Card className="p-4">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">Horas Estimadas</div>
          <div className="mt-1 font-mono text-2xl font-bold text-slate-900 dark:text-white">
            {absenteeism.resumen.horas_estimadas}h
          </div>
          <div className="text-[11px] text-slate-500">Base jornada conocida</div>
        </Card>
        <Card className="p-4">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">Equivalente (ETC)</div>
          <div className="mt-1 font-mono text-2xl font-bold text-violet-500">
            {absenteeism.resumen.etc_equivalente}
          </div>
          <div className="text-[11px] text-slate-500">Referencia anual orientativa</div>
        </Card>
      </div>

      {/* Gráficos */}
      <div className="grid gap-4 lg:grid-cols-2">
        <Card className="p-5">
          <div className="mb-3 flex items-center justify-between">
            <div>
              <h3 className="text-sm font-bold text-slate-900 dark:text-white">
                Top 10 Inasistencias por Razón Social
              </h3>
              <p className="text-xs text-slate-500">Azul: Misión · Naranja: Il Comendatori</p>
            </div>
            <Activity className="h-4 w-4 text-blue-500" />
          </div>
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={absenteeism.top10}
                layout="vertical"
                margin={{ top: 4, right: 16, left: 28, bottom: 0 }}
              >
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.15)" />
                <XAxis type="number" tick={{ fontSize: 11, fill: '#94a3b8' }} />
                <YAxis dataKey="nombre" type="category" width={125} tick={{ fontSize: 11, fill: '#94a3b8' }} />
                <Tooltip
                  cursor={{ fill: 'rgba(148, 163, 184, 0.12)' }}
                  contentStyle={{
                    backgroundColor: '#0f172a',
                    border: '1px solid #1e293b',
                    borderRadius: '12px',
                    color: '#f8fafc',
                    fontSize: '12px',
                  }}
                  labelStyle={{ color: '#f8fafc', fontWeight: 700 }}
                  itemStyle={{ color: '#60a5fa', fontWeight: 600 }}
                />
                <Bar dataKey="dias" name="Días inasistencia" radius={[0, 8, 8, 0]}>
                  {absenteeism.top10.map((entry: any, i: number) => (
                    <Cell
                      key={i}
                      fill={entry.razon_social === 'Misión' ? '#2563EB' : '#EA580C'}
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card className="p-5">
          <div className="mb-3 flex items-center justify-between">
            <div>
              <h3 className="text-sm font-bold text-slate-900 dark:text-white">
                Tendencia Mensual (Separada por Tipo)
              </h3>
              <p className="text-xs text-slate-500">Días-persona por mes: Inasistencia vs. Enfermedad vs. ART</p>
            </div>
            <Clock className="h-4 w-4 text-slate-400" />
          </div>
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={absenteeism.tendencia_mensual} margin={{ top: 8, right: 12, left: -12, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.15)" />
                <XAxis dataKey="mes" tick={{ fontSize: 11, fill: '#94a3b8' }} />
                <YAxis tick={{ fontSize: 11, fill: '#94a3b8' }} />
                <Tooltip
                  cursor={{ fill: 'rgba(148, 163, 184, 0.12)' }}
                  contentStyle={{
                    backgroundColor: '#0f172a',
                    border: '1px solid #1e293b',
                    borderRadius: '12px',
                    color: '#f8fafc',
                    fontSize: '12px',
                  }}
                />
                <Legend wrapperStyle={{ fontSize: '11px' }} />
                <Bar dataKey="Inasistencia" fill="#2563EB" radius={[4, 4, 0, 0]} />
                <Bar dataKey="Enfermedad" fill="#F59E0B" radius={[4, 4, 0, 0]} />
                <Bar dataKey="ART" fill="#EF4444" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      {/* Vencimientos de Libretas Sanitarias */}
      <Card className="overflow-hidden">
        <div className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-200 px-5 py-4 dark:border-slate-800">
          <div className="flex items-center gap-2.5">
            <ShieldCheck className="h-5 w-5 text-emerald-500" />
            <div>
              <h3 className="text-sm font-bold text-slate-900 dark:text-white">
                Control de Libretas Sanitarias
              </h3>
              <p className="text-xs text-slate-500">
                Vencidas, próximas a vencer (≤30 días) y vigentes — persistido en base de datos SQL.
              </p>
            </div>
          </div>
          <div className="flex flex-wrap gap-2">
            <Badge variant="danger">
              <FileWarning className="h-3 w-3" /> Vencidas: {sanitary.resumen.vencidas}
            </Badge>
            <Badge variant="warning">
              <AlertTriangle className="h-3 w-3" /> Próximas 30d: {sanitary.resumen.proximas_30d}
            </Badge>
            <Badge variant="success">
              <CheckCircle2 className="h-3 w-3" /> Vigentes: {sanitary.resumen.vigentes}
            </Badge>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50/80 uppercase text-slate-500 dark:bg-slate-900/60">
              <tr>
                <th className="px-4 py-3">Trabajador</th>
                <th className="px-4 py-3">Razón Social / Sucursal</th>
                <th className="px-4 py-3">Unidad</th>
                <th className="px-4 py-3">Vencimiento</th>
                <th className="px-4 py-3 text-right">Estado</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200/70 dark:divide-slate-800/70">
              {sanitary.items.slice(0, 25).map((item: any) => (
                <tr key={item.employee_id} className="hover:bg-slate-50/60 dark:hover:bg-slate-900/40">
                  <td className="px-4 py-2.5 font-semibold text-slate-900 dark:text-white">
                    {item.nombre}{' '}
                    <span className="font-mono text-[11px] font-normal text-slate-400">
                      {item.employee_id}
                    </span>
                  </td>
                  <td className="px-4 py-2.5 text-slate-600 dark:text-slate-300">
                    {item.razon_social} · {item.local}
                  </td>
                  <td className="px-4 py-2.5 text-slate-500">{item.unidad_negocio}</td>
                  <td className="px-4 py-2.5 font-mono">{formatDateAR(item.fecha_vencimiento)}</td>
                  <td className="px-4 py-2.5 text-right">
                    <Badge
                      variant={
                        item.estado === 'Vencida'
                          ? 'danger'
                          : item.estado.startsWith('Próxima')
                          ? 'warning'
                          : 'success'
                      }
                    >
                      {item.estado}
                    </Badge>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </motion.div>
  );
}
