import React, { useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import {
  AlertTriangle,
  BellRing,
  Bot,
  Building2,
  Cake,
  CalendarCheck2,
  CalendarDays,
  PiggyBank,
  ShieldAlert,
  TrendingUp,
  Users,
  Wallet,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api } from '../lib/api';
import { formatARS, formatMillions } from '../lib/utils';
import type { GlobalFilters, KpiResponse, ModuleId } from '../types/rrhh';
import { Badge, Button, Card, InfoTip, Skeleton } from '../components/ui/primitives';
import { PlannerCoverage } from '../components/PlannerCoverage';

const COLORS = ['#2563EB', '#EA580C', '#10B981', '#8B5CF6', '#06B6D4', '#F59E0B', '#EC4899'];

export function DashboardPage({
  filters,
  onNavigate,
  anonymize = false,
}: {
  filters: GlobalFilters;
  onNavigate: (m: ModuleId) => void;
  anonymize?: boolean;
}) {
  const [data, setData] = useState<KpiResponse | null>(null);
  const [prod, setProd] = useState<any>(null);
  const [sacDates, setSacDates] = useState<{
    year: number;
    current?: { junio: string; diciembre: string; confirmed?: boolean };
    pendiente_enero?: boolean;
    mp_accounts?: Record<string, string>;
  } | null>(null);
  const [alerts, setAlerts] = useState<any[]>([]);
  const [regFilter, setRegFilter] = useState('Todas');
  const [hoveredSemaforo, setHoveredSemaforo] = useState<'art' | 'libretas' | 'domicilio' | 'sac' | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    setLoading(true);
    Promise.all([
      api.getKpis({ ...filters, situacion_registral: regFilter }),
      api.getProductivitySummary(filters).catch(() => null),
      api.getSacDates().catch(() => null),
      api.getAlerts(filters.local).catch(() => ({ items: [] })),
    ])
      .then(([res, prodRes, sacRes, alertsRes]) => {
        if (active) {
          setData(res);
          setProd(prodRes);
          setSacDates(sacRes);
          setAlerts(alertsRes?.items || []);
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [filters.razon_social, filters.local, filters.unidad, regFilter]);

  if (loading || !data) {
    return (
      <div className="space-y-6">
        <div className="space-y-2">
          <Skeleton className="h-7 w-64" />
          <Skeleton className="h-4 w-96" />
        </div>
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <Skeleton key={i} className="h-32 w-full" />
          ))}
        </div>
        <div className="grid gap-4 lg:grid-cols-2">
          <Skeleton className="h-80 w-full" />
          <Skeleton className="h-80 w-full" />
        </div>
      </div>
    );
  }

  const kpiCards = [
    {
      label: 'Dotación Activa',
      value: String(data.headcount),
      sub: `Edad prom. ${data.edad_promedio ?? '—'} años · Ant. ${data.antiguedad_promedio ?? '—'}a`,
      tip: 'Cantidad total de trabajadores activos según los filtros seleccionados. Haz clic para abrir Legajos Digitales.',
      target: 'employees' as ModuleId,
      cta: 'Ver Legajos →',
      icon: Users,
      accent: 'text-blue-600 bg-blue-500/10 dark:text-blue-400',
    },
    {
      label: 'Masa Salarial Mensual',
      value: formatMillions(data.masa_salarial_mensual),
      sub: `Semanal eq. ${formatARS(data.masa_salarial_semanal)}`,
      tip: 'Suma de los salarios mensuales de referencia del personal activo filtrado. Haz clic para ver el desglose en Salarios & Anticipos.',
      target: 'payroll' as ModuleId,
      cta: 'Ver Salarios →',
      icon: Wallet,
      accent: 'text-orange-600 bg-orange-500/10 dark:text-orange-400',
    },
    {
      label: 'Costo laboral estimado / mes',
      value: formatMillions(data.costos_y_provisiones ? data.costos_y_provisiones.costos.costo_total_mensual : data.costo_laboral_mensual),
      sub: `SAC + patronal + plus; ART sin tasa: ${data.costos_y_provisiones?.sin_art ?? "—"} pers.`,
      tip: 'Incluye salarios de referencia + provisión SAC (sobre bruto declarado) + contribuciones patronales estimadas. Haz clic para revisar provisiones.',
      target: 'payroll' as ModuleId,
      cta: 'Ver Provisiones →',
      icon: TrendingUp,
      accent: 'text-emerald-600 bg-emerald-500/10 dark:text-emerald-400',
    },
    {
      label: 'Cobertura Operativa Hoy',
      value: `${data.cobertura_operativa_pct}%`,
      sub: `Confirmada ${(data as any).cobertura_confirmada_pct ?? data.cobertura_operativa_pct}% · Proyectada ${(data as any).cobertura_proyectada_pct ?? data.cobertura_operativa_pct}%`,
      tip: 'Porcentaje de franjas horarias de hoy que alcanzan el mínimo requerido por área. Haz clic para abrir Turnos & Feriados.',
      target: 'schedule' as ModuleId,
      cta: 'Ir a Turnos →',
      icon: CalendarCheck2,
      accent: 'text-violet-600 bg-violet-500/10 dark:text-violet-400',
    },
  ];

  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.25 }}
      className="space-y-6"
    >
      {/* Header */}
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <Badge variant="primary">Resumen Ejecutivo</Badge>
            <span className="text-xs text-slate-500 dark:text-slate-400">
              2 Razones Sociales · 4 Sucursales
            </span>
          </div>
          <h1 className="mt-2 text-2xl font-extrabold tracking-tight text-slate-900 dark:text-white">
            Panel de Control de Recursos Humanos
          </h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            Indicadores consolidados en tiempo real sobre dotación, masa salarial, cobertura y vencimientos.
          </p>
        </div>
        <div className="flex gap-2">
          <Button variant="outline" size="sm" onClick={() => onNavigate('payroll')}>Ver provisiones</Button>
          <Button variant="outline" size="sm" onClick={() => onNavigate('employees')}>
            Ver Legajos
          </Button>
          <Button size="sm" onClick={() => onNavigate('agents')}>
            <Bot className="h-4 w-4" />
            Consultale a Lucha
          </Button>
        </div>
      </div>

      <PlannerCoverage filters={filters} onNavigate={()=>onNavigate('schedule')} />
      {/* Semáforo de Cumplimiento y Vencimientos (Prioridad Superior) */}
      <Card className="relative z-[25] overflow-visible p-5">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-amber-500/15 text-amber-500">
              <ShieldAlert className="h-5 w-5" />
            </div>
            <div>
              <h3 className="text-sm font-bold text-slate-900 dark:text-white">
                Semáforo de Cumplimiento y Vencimientos
              </h3>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Pasa el cursor sobre cada indicador para ver el resumen real contrastado y haz clic para ir a su sección.
              </p>
            </div>
          </div>
          <Button variant="outline" size="sm" onClick={() => onNavigate('alerts')}>
            Ir al Centro de Alertas
          </Button>
        </div>

        <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {/* 1. Sin ART / Obra Social */}
          <div
            className="relative"
            onMouseEnter={() => setHoveredSemaforo('art')}
            onMouseLeave={() => setHoveredSemaforo((prev) => (prev === 'art' ? null : prev))}
          >
            <button
              type="button"
              onClick={() => onNavigate('employees')}
              className="flex w-full items-center justify-between rounded-xl border border-rose-200/70 bg-rose-50/50 p-3.5 text-left transition-all hover:border-rose-400 hover:shadow-md dark:border-rose-500/20 dark:bg-rose-500/5 dark:hover:border-rose-400/60 cursor-pointer"
            >
              <div>
                <div className="text-xs font-medium text-rose-700 dark:text-rose-300">Sin ART / Obra Social</div>
                <div className="mt-1 font-mono text-xl font-bold text-rose-600 dark:text-rose-400">
                  {data.semaforo.sin_art}
                </div>
                <div className="mt-0.5 text-[10px] text-rose-500/80">Ver en Legajos Digitales →</div>
              </div>
              <AlertTriangle className="h-5 w-5 text-rose-500" />
            </button>

            {hoveredSemaforo === 'art' && (
              <div className="absolute left-0 top-full z-40 w-80 max-w-[90vw] pt-2">
                <div className="rounded-2xl border border-rose-500/30 bg-white p-3.5 shadow-2xl dark:bg-[#0F172A]">
                  <div className="mb-2 flex items-center justify-between border-b border-slate-200 pb-2 dark:border-slate-800">
                    <span className="text-xs font-bold text-rose-600 dark:text-rose-400">
                      Sin ART / Obra Social ({data.semaforo.sin_art})
                    </span>
                    <span className="text-[10px] text-slate-400">Contrastado legajos</span>
                  </div>
                  {(((data.semaforo as any).sin_art_detalle || []) as any[]).length === 0 ? (
                    <p className="text-xs text-emerald-600 dark:text-emerald-400">
                      Todo el personal activo tiene ART / Obra Social registrada.
                    </p>
                  ) : (
                    <div className="max-h-52 space-y-1.5 overflow-y-auto pr-1 text-xs">
                      {(((data.semaforo as any).sin_art_detalle || []) as any[]).slice(0, 12).map((item) => (
                        <div key={item.id} className="flex items-center justify-between gap-2 rounded-lg bg-slate-50 px-2 py-1 dark:bg-slate-900/70">
                          <div className="min-w-0">
                            <div className="truncate font-semibold text-slate-800 dark:text-slate-100">{item.nombre}</div>
                            <div className="truncate text-[10px] text-slate-500">
                              {item.local} · {item.unidad_negocio}
                            </div>
                          </div>
                          <span className="shrink-0 rounded bg-rose-500/15 px-1.5 py-0.5 text-[10px] font-semibold text-rose-600 dark:text-rose-400">
                            Sin ART
                          </span>
                        </div>
                      ))}
                      {(((data.semaforo as any).sin_art_detalle || []) as any[]).length > 12 && (
                        <div className="pt-1 text-center text-[11px] font-medium text-slate-500">
                          + {(((data.semaforo as any).sin_art_detalle || []) as any[]).length - 12} trabajadores más...
                        </div>
                      )}
                    </div>
                  )}
                  <button
                    type="button"
                    onClick={() => onNavigate('employees')}
                    className="mt-2.5 w-full rounded-xl bg-rose-600 py-1.5 text-center text-xs font-semibold text-white hover:bg-rose-700 cursor-pointer"
                  >
                    Ver todos en Legajos Digitales →
                  </button>
                </div>
              </div>
            )}
          </div>

          {/* 2. Documentos vencidos / ≤30d */}
          <div
            className="relative"
            onMouseEnter={() => setHoveredSemaforo('libretas')}
            onMouseLeave={() => setHoveredSemaforo((prev) => (prev === 'libretas' ? null : prev))}
          >
            <button
              type="button"
              onClick={() => onNavigate('monitor')}
              className="flex w-full items-center justify-between rounded-xl border border-rose-200/70 bg-rose-50/50 p-3.5 text-left transition-all hover:border-rose-400 hover:shadow-md dark:border-rose-500/20 dark:bg-rose-500/5 dark:hover:border-rose-400/60 cursor-pointer"
            >
              <div>
                <div className="text-xs font-medium text-rose-700 dark:text-rose-300">
                  Documentos vencidos / ≤{(data.semaforo as any).alerta_vencimiento_dias ?? 30}d
                </div>
                <div className="mt-1 font-mono text-xl font-bold text-rose-600 dark:text-rose-400">
                  {(data.semaforo as any).documentos_error ? "Sin datos" : `${(data.semaforo as any).documentos_vencidos ?? 0} / ${(data.semaforo as any).documentos_proximos ?? 0}`}
                </div>
                <div className="mt-0.5 text-[10px] text-rose-500/80">{(data.semaforo as any).documentos_pendientes ?? 0} pendientes de datos · Ver documentación</div>
              </div>
              <AlertTriangle className="h-5 w-5 text-rose-500" />
            </button>

            {hoveredSemaforo === 'libretas' && (
              <div className="absolute left-0 top-full z-40 w-80 max-w-[90vw] pt-2">
                <div className="rounded-2xl border border-rose-500/30 bg-white p-3.5 shadow-2xl dark:bg-[#0F172A]">
                  <div className="mb-2 flex items-center justify-between border-b border-slate-200 pb-2 dark:border-slate-800">
                    <span className="text-xs font-bold text-rose-600 dark:text-rose-400">
                      Documentación y habilitaciones
                    </span>
                  </div>
                  <div className="max-h-56 space-y-2 overflow-y-auto pr-1 text-xs">
                    <div>
                      <div className="mb-1 text-[10px] font-bold uppercase text-rose-500">
                        Vencidas ({(data.semaforo as any).documentos_vencidos ?? 0})
                      </div>
                      {(((data.semaforo as any).documentos_vencidos_detalle || []) as any[]).length === 0 ? (
                        <div className="text-[11px] text-slate-500">Sin documentos vencidos registrados.</div>
                      ) : (
                        <div className="space-y-1">
                          {(((data.semaforo as any).documentos_vencidos_detalle || []) as any[]).map((l) => (
                            <div key={l.employee_id + l.categoria_key} className="flex items-center justify-between gap-2 rounded-lg bg-rose-500/10 px-2 py-1">
                              <div className="min-w-0">
                                <div className="truncate font-semibold text-slate-800 dark:text-slate-100">{anonymize ? `Trabajador ${l.employee_id}` : l.nombre}</div>
                                <div className="truncate text-[10px] text-slate-500">{l.local} · {l.categoria} · Venció {l.fecha_vencimiento}</div>
                              </div>
                              <span className="shrink-0 font-mono text-[10px] font-bold text-rose-600 dark:text-rose-400">
                                {l.dias_restantes}d
                              </span>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                    <div>
                      <div className="mb-1 text-[10px] font-bold uppercase text-amber-500">
                        Por vencer ≤{(data.semaforo as any).alerta_vencimiento_dias ?? 30}d ({(data.semaforo as any).documentos_proximos ?? 0})
                      </div>
                      {(((data.semaforo as any).documentos_proximos_detalle || []) as any[]).length === 0 ? (
                        <div className="text-[11px] text-slate-500">Sin vencimientos próximos.</div>
                      ) : (
                        <div className="space-y-1">
                          {(((data.semaforo as any).documentos_proximos_detalle || []) as any[]).map((l) => (
                            <div key={l.employee_id + l.categoria_key} className="flex items-center justify-between gap-2 rounded-lg bg-amber-500/10 px-2 py-1">
                              <div className="min-w-0">
                                <div className="truncate font-semibold text-slate-800 dark:text-slate-100">{anonymize ? `Trabajador ${l.employee_id}` : l.nombre}</div>
                                <div className="truncate text-[10px] text-slate-500">{l.local} · {l.categoria} · Vence {l.fecha_vencimiento}</div>
                              </div>
                              <span className="shrink-0 font-mono text-[10px] font-bold text-amber-600 dark:text-amber-400">
                                +{l.dias_restantes}d
                              </span>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => onNavigate('monitor')}
                    className="mt-2.5 w-full rounded-xl bg-rose-600 py-1.5 text-center text-xs font-semibold text-white hover:bg-rose-700 cursor-pointer"
                  >
                    Ver controles documentales →
                  </button>
                </div>
              </div>
            )}
          </div>

          {/* 3. Domicilio sin confirmar */}
          <div
            className="relative"
            onMouseEnter={() => setHoveredSemaforo('domicilio')}
            onMouseLeave={() => setHoveredSemaforo((prev) => (prev === 'domicilio' ? null : prev))}
          >
            <button
              type="button"
              onClick={() => onNavigate('employees')}
              className="flex w-full items-center justify-between rounded-xl border border-amber-200/70 bg-amber-50/50 p-3.5 text-left transition-all hover:border-amber-400 hover:shadow-md dark:border-amber-500/20 dark:bg-amber-500/5 dark:hover:border-amber-400/60 cursor-pointer"
            >
              <div>
                <div className="text-xs font-medium text-amber-700 dark:text-amber-300">Domicilio sin confirmar</div>
                <div className="mt-1 font-mono text-xl font-bold text-amber-600 dark:text-amber-400">
                  {data.semaforo.sin_domicilio_confirmado}
                </div>
                <div className="mt-0.5 text-[10px] text-amber-600/80 dark:text-amber-400/80">Ver en Legajos Digitales →</div>
              </div>
              <AlertTriangle className="h-5 w-5 text-amber-500" />
            </button>

            {hoveredSemaforo === 'domicilio' && (
              <div className="absolute right-0 top-full z-40 w-80 max-w-[90vw] pt-2 lg:left-0 lg:right-auto">
                <div className="rounded-2xl border border-amber-500/30 bg-white p-3.5 shadow-2xl dark:bg-[#0F172A]">
                  <div className="mb-2 flex items-center justify-between border-b border-slate-200 pb-2 dark:border-slate-800">
                    <span className="text-xs font-bold text-amber-600 dark:text-amber-400">
                      Domicilio sin confirmar ({data.semaforo.sin_domicilio_confirmado})
                    </span>
                  </div>
                  {(((data.semaforo as any).sin_domicilio_detalle || []) as any[]).length === 0 ? (
                    <p className="text-xs text-emerald-600 dark:text-emerald-400">
                      Todos los domicilios están confirmados.
                    </p>
                  ) : (
                    <div className="max-h-52 space-y-1.5 overflow-y-auto pr-1 text-xs">
                      {(((data.semaforo as any).sin_domicilio_detalle || []) as any[]).slice(0, 12).map((item) => (
                        <div key={item.id} className="rounded-lg bg-slate-50 px-2 py-1 dark:bg-slate-900/70">
                          <div className="flex items-center justify-between gap-2">
                            <span className="truncate font-semibold text-slate-800 dark:text-slate-100">{item.nombre}</span>
                            <span className="shrink-0 text-[10px] text-slate-500">{item.local}</span>
                          </div>
                          <div className="truncate text-[10px] text-amber-700 dark:text-amber-300">
                            {item.domicilio}
                          </div>
                        </div>
                      ))}
                      {(((data.semaforo as any).sin_domicilio_detalle || []) as any[]).length > 12 && (
                        <div className="pt-1 text-center text-[11px] font-medium text-slate-500">
                          + {(((data.semaforo as any).sin_domicilio_detalle || []) as any[]).length - 12} trabajadores más...
                        </div>
                      )}
                    </div>
                  )}
                  <button
                    type="button"
                    onClick={() => onNavigate('employees')}
                    className="mt-2.5 w-full rounded-xl bg-amber-600 py-1.5 text-center text-xs font-semibold text-white hover:bg-amber-700 cursor-pointer"
                  >
                    Actualizar en Legajos Digitales →
                  </button>
                </div>
              </div>
            )}
          </div>

          {/* 4. Provisión SAC Semestral */}
          <div
            className="relative"
            onMouseEnter={() => setHoveredSemaforo('sac')}
            onMouseLeave={() => setHoveredSemaforo((prev) => (prev === 'sac' ? null : prev))}
          >
            <button
              type="button"
              onClick={() => onNavigate('payroll')}
              className="flex w-full items-center justify-between rounded-xl border border-blue-200/70 bg-blue-50/50 p-3.5 text-left transition-all hover:border-blue-400 hover:shadow-md dark:border-blue-500/20 dark:bg-blue-500/5 dark:hover:border-blue-400/60 cursor-pointer"
            >
              <div>
                <div className="text-xs font-medium text-blue-700 dark:text-blue-300">Provisión SAC Semestral</div>
                <div className="mt-1 font-mono text-xl font-bold text-blue-600 dark:text-blue-400">
                  {formatMillions(data.provision_sac_semestral)}
                </div>
                <div className="mt-0.5 text-[10px] text-blue-600/80 dark:text-blue-400/80">Ver en Salarios & Anticipos →</div>
              </div>
              <Wallet className="h-5 w-5 text-blue-500" />
            </button>

            {hoveredSemaforo === 'sac' && (
              <div className="absolute right-0 top-full z-40 w-80 max-w-[90vw] pt-2">
                <div className="rounded-2xl border border-blue-500/30 bg-white p-3.5 shadow-2xl dark:bg-[#0F172A]">
                  <div className="mb-2 border-b border-slate-200 pb-2 dark:border-slate-800">
                    <div className="text-xs font-bold text-blue-600 dark:text-blue-400">
                      Meta estimada SAC (6 meses a salario de referencia)
                    </div>
                    <div className="text-[10px] text-slate-500">
                      Total estimado: {formatARS(data.provision_sac_semestral)}
                    </div>
                  </div>
                  <div className="space-y-1.5 text-xs">
                    {(data.por_sucursal || []).map((s) => (
                      <div key={s.local} className="flex items-center justify-between rounded-lg bg-slate-50 px-2.5 py-1.5 dark:bg-slate-900/70">
                        <div>
                          <span className="font-semibold text-slate-800 dark:text-slate-100">{s.local}</span>
                          <span className="ml-1.5 text-[10px] text-slate-500">({s.headcount} pers.)</span>
                        </div>
                        <span className="font-mono font-bold text-blue-600 dark:text-blue-400">
                          {formatARS(s.provision_sac_mensual == null ? null : s.provision_sac_mensual * 6)}
                        </span>
                      </div>
                    ))}
                  </div>
                  <button
                    type="button"
                    onClick={() => onNavigate('payroll')}
                    className="mt-2.5 w-full rounded-xl bg-blue-600 py-1.5 text-center text-xs font-semibold text-white hover:bg-blue-700 cursor-pointer"
                  >
                    Ir a Salarios & Anticipos →
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>
      </Card>

      {/* KPI Grid (Interactivos con micro-elevación, InfoTip y acción directa) */}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {kpiCards.map((kpi, idx) => {
          const Icon = kpi.icon;
          return (
            <motion.div
              key={kpi.label}
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: idx * 0.04, duration: 0.18 }}
            >
              <Card
                role="button"
                tabIndex={0}
                onClick={() => onNavigate(kpi.target)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' || e.key === ' ') {
                    e.preventDefault();
                    onNavigate(kpi.target);
                  }
                }}
                className="group h-full p-5 transition-all duration-150 hover:-translate-y-0.5 hover:border-blue-500/50 hover:shadow-lg active:scale-[0.99] cursor-pointer"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                    {kpi.label}
                    <InfoTip title={kpi.label} text={kpi.tip} align={idx === 3 ? 'right' : 'left'} position="bottom" />
                  </span>
                  <div className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-xl transition-transform duration-150 group-hover:scale-105 ${kpi.accent}`}>
                    <Icon className="h-4 w-4" />
                  </div>
                </div>
                <div className="mt-3 font-mono text-2xl font-bold tracking-tight text-slate-900 tabular-nums dark:text-white">
                  {kpi.value}
                </div>
                <div className="mt-1.5 flex items-center justify-between gap-2 text-xs text-slate-500 dark:text-slate-400">
                  <span className="truncate">{kpi.sub}</span>
                  <span className="shrink-0 font-semibold text-blue-600 opacity-80 transition-all duration-150 group-hover:translate-x-0.5 group-hover:opacity-100 dark:text-blue-400">
                    {kpi.cta}
                  </span>
                </div>
              </Card>
            </motion.div>
          );
        })}
      </div>

      {/* Charts */}
      <div className="grid gap-4 lg:grid-cols-2">
        <Card className="p-5">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h3 className="text-sm font-bold text-slate-900 dark:text-white">
                Dotación y Masa Salarial por Sucursal
              </h3>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Distribución multiempresa (Misión e Il Comendatori)
              </p>
            </div>
            <Building2 className="h-4 w-4 text-slate-400" />
          </div>
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.por_sucursal} margin={{ top: 8, right: 12, left: -12, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.15)" />
                <XAxis dataKey="local" tick={{ fontSize: 12, fill: '#94a3b8' }} />
                <YAxis tick={{ fontSize: 12, fill: '#94a3b8' }} />
                <Tooltip
                  cursor={{ fill: 'rgba(148, 163, 184, 0.12)' }}
                  contentStyle={{
                    backgroundColor: '#0f172a',
                    border: '1px solid #1e293b',
                    borderRadius: '12px',
                    color: '#f8fafc',
                    fontSize: '12px',
                  }}
                  labelStyle={{ color: '#f8fafc', fontWeight: 700, marginBottom: '2px' }}
                  itemStyle={{ color: '#60a5fa', fontWeight: 600 }}
                />
                <Bar dataKey="headcount" name="Empleados" radius={[8, 8, 0, 0]}>
                  {data.por_sucursal.map((_, i) => (
                    <Cell key={i} fill={COLORS[i % COLORS.length]} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card className="p-5">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h3 className="text-sm font-bold text-slate-900 dark:text-white">
                Personal por Unidad de Negocio
              </h3>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Carnicería, Verdulería, Cajas, Fiambrería, Almacén y más
              </p>
            </div>
            <Users className="h-4 w-4 text-slate-400" />
          </div>
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={data.por_unidad}
                layout="vertical"
                margin={{ top: 4, right: 16, left: 24, bottom: 0 }}
              >
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.15)" />
                <XAxis type="number" tick={{ fontSize: 12, fill: '#94a3b8' }} />
                <YAxis dataKey="unidad" type="category" width={120} tick={{ fontSize: 11, fill: '#94a3b8' }} />
                <Tooltip
                  cursor={{ fill: 'rgba(148, 163, 184, 0.12)' }}
                  contentStyle={{
                    backgroundColor: '#0f172a',
                    border: '1px solid #1e293b',
                    borderRadius: '12px',
                    color: '#f8fafc',
                    fontSize: '12px',
                  }}
                  labelStyle={{ color: '#f8fafc', fontWeight: 700, marginBottom: '2px' }}
                  itemStyle={{ color: '#60a5fa', fontWeight: 600 }}
                />
                <Bar dataKey="headcount" name="Empleados" fill="#2563EB" radius={[0, 8, 8, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      {/* Widget Cumpleaños del Mes */}
      {(() => {
        const birthdays: any[] = (data as any).cumpleanos_mes || [];
        const sinFn: number = (data as any).sin_fecha_nacimiento || 0;
        const mesActual = new Intl.DateTimeFormat('es-AR', { month: 'long' }).format(new Date());
        return (
          <Card className="p-5 border-violet-500/25 bg-gradient-to-r from-violet-500/[0.04] via-transparent to-pink-500/[0.04]">
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-violet-500/15 text-violet-500">
                  <Cake className="h-4 w-4" />
                </div>
                <div>
                  <h3 className="flex items-center gap-2 text-sm font-bold text-slate-900 dark:text-white">
                    Cumpleaños de {mesActual.charAt(0).toUpperCase() + mesActual.slice(1)} ({birthdays.length})
                    <InfoTip
                      title="Agenda de Cumpleaños del Mes"
                      text="Muestra automáticamente a los trabajadores activos que cumplen años este mes según su fecha de nacimiento en Legajos Digitales, resaltando los de HOY y los próximos 7 días."
                      align="left"
                      position="bottom"
                    />
                  </h3>
                  <p className="text-xs text-slate-500">
                    Para no olvidarte de saludar a nadie del equipo.
                    {sinFn > 0 ? ` (${sinFn} trabajador${sinFn === 1 ? '' : 'es'} sin fecha de nacimiento cargada)` : ''}
                  </p>
                </div>
              </div>
              <Button size="sm" variant="outline" onClick={() => onNavigate('employees')}>
                Completar fechas en Legajos →
              </Button>
            </div>

            {birthdays.length === 0 ? (
              <div className="rounded-xl border border-dashed border-slate-200 px-4 py-3 text-xs text-slate-500 dark:border-slate-800">
                No hay cumpleaños registrados para {mesActual} en los filtros seleccionados.
                {sinFn > 0 && ' Carga las fechas de nacimiento en Legajos Digitales → Personales para que aparezcan aquí.'}
              </div>
            ) : (
              <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-4">
                {birthdays.map((b) => {
                  const proximo = !b.es_hoy && b.dias_faltantes > 0 && b.dias_faltantes <= 7;
                  return (
                    <div
                      key={b.id}
                      className={`rounded-xl border p-3 text-xs ${
                        b.es_hoy
                          ? 'border-pink-500/50 bg-pink-500/10'
                          : proximo
                          ? 'border-violet-500/40 bg-violet-500/[0.06]'
                          : 'border-slate-200 bg-white/80 dark:border-slate-800 dark:bg-slate-900/60'
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-mono text-sm font-extrabold text-violet-600 dark:text-violet-400">
                          {String(b.dia).padStart(2, '0')}/{String(b.mes).padStart(2, '0')}
                        </span>
                        {b.es_hoy ? (
                          <Badge variant="danger">🎉 ¡HOY!</Badge>
                        ) : proximo ? (
                          <Badge variant="primary">En {b.dias_faltantes}d</Badge>
                        ) : b.dias_faltantes < 0 ? (
                          <Badge variant="outline">Pasó</Badge>
                        ) : (
                          <Badge variant="outline">En {b.dias_faltantes}d</Badge>
                        )}
                      </div>
                      <div className="mt-1.5 font-bold text-slate-900 dark:text-white">
                        {anonymize ? `Trabajador ${b.id}` : b.nombre}
                        {!anonymize && b.apodo ? ` (“${b.apodo}”)` : ''}
                      </div>
                      <div className="mt-0.5 text-[11px] text-slate-500">
                        {b.local} · {b.razon_social} {b.edad_que_cumple ? `· Cumple ${b.edad_que_cumple}` : ''}
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </Card>
        );
      })()}

      {/* Panel Macro: Provisión SAC, Fechas Oficiales & Guía Diaria de Reservas Mercado Pago */}
      {filters.role !== 'Supervisor de Área' && (() => {
        const sacAlerts = alerts.filter((a) => {
          const txt = `${a.titulo || ''} ${a.categoria || ''} ${a.descripcion || ''}`.toLowerCase();
          return /sac|aguinaldo|mercado pago|reserva|salario/.test(txt);
        });
        const formatShortDate = (iso?: string) => (iso ? iso.split('-').reverse().join('/') : 'Sin definir');
        const now = new Date();
        const daysInMonth = new Date(now.getFullYear(), now.getMonth() + 1, 0).getDate();
        const sacMensualTotal = data.provision_sac_mensual ?? (data.provision_sac_semestral / 6);
        const sacDiarioCorrido = sacMensualTotal / daysInMonth;
        const sacDiario26 = sacMensualTotal / 26;
        const cargasMensualTotal = data.costos_y_provisiones?.costos.provision_cargas_sociales ?? null;
        return (
          <Card className="p-5 border-blue-500/25 bg-gradient-to-br from-blue-500/[0.04] via-transparent to-emerald-500/[0.04]">
            <div className="mb-4 flex flex-wrap items-start justify-between gap-3">
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <Badge variant="primary">Panel Macro · Finanzas & SAC</Badge>
                  {sacDates?.pendiente_enero ? (
                    <Badge variant="warning">Pendiente fijar fechas SAC {sacDates.year}</Badge>
                  ) : (
                    <Badge variant="success">Calendario SAC {sacDates?.year ?? new Date().getFullYear()} activo</Badge>
                  )}
                </div>
                <h3 className="mt-1.5 flex items-center gap-2 text-base font-bold text-slate-900 dark:text-white">
                  <PiggyBank className="h-5 w-5 text-emerald-500" />
                  Provisión SAC, Fechas Oficiales y Guía Diaria Mercado Pago (4 Sucursales)
                  <InfoTip
                    title="Guía de Ahorro Diario para Aguinaldo (SAC)"
                    text={`Cada tarjeta te muestra cuánto apartar POR DÍA solo para el Aguinaldo (1/12 mensual ÷ ${daysInMonth} días corridos del mes actual) separado de las Contribuciones Patronales. Coincide exactamente con Salarios & Anticipos.`}
                    align="left"
                    position="bottom"
                  />
                </h3>
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  Cálculo macro de aguinaldo (SAC) y ahorro diario sugerido por cuenta de Mercado Pago ({daysInMonth} días corridos este mes · Azul: Misión / Naranja: Il Comendatori).
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <Button size="sm" variant="outline" onClick={() => onNavigate('alerts')}>
                  <BellRing className="h-3.5 w-3.5" /> Alertas ({sacAlerts.length})
                </Button>
                <Button size="sm" variant="primary" onClick={() => onNavigate('payroll')}>
                  Gestionar fechas y ahorros en Salarios →
                </Button>
              </div>
            </div>

            {/* Fechas oficiales de pago SAC + Resumen consolidado */}
            <div className="mb-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              <div className="rounded-xl border border-slate-200 bg-white/80 p-3 dark:border-slate-800 dark:bg-slate-900/60">
                <div className="flex items-center justify-between gap-1 text-[11px] font-semibold uppercase text-slate-500">
                  <span className="flex items-center gap-1.5">
                    <CalendarDays className="h-3.5 w-3.5 text-blue-500" /> 1ª Cuota SAC (Junio)
                  </span>
                  <InfoTip title="Primera cuota del Aguinaldo" text="Fecha oficial de pago de la 1ª cuota de SAC. Podés editarla en Salarios & Anticipos → Seguimiento de ahorro." align="left" position="bottom" />
                </div>
                <div className="mt-1 font-mono text-lg font-bold text-slate-900 dark:text-white">
                  {formatShortDate(sacDates?.current?.junio)}
                </div>
                <div className="text-[11px] text-slate-500">Configurable en Salarios → Seguimiento</div>
              </div>
              <div className="rounded-xl border border-slate-200 bg-white/80 p-3 dark:border-slate-800 dark:bg-slate-900/60">
                <div className="flex items-center justify-between gap-1 text-[11px] font-semibold uppercase text-slate-500">
                  <span className="flex items-center gap-1.5">
                    <CalendarDays className="h-3.5 w-3.5 text-orange-500" /> 2ª Cuota SAC (Diciembre)
                  </span>
                  <InfoTip title="Segunda cuota del Aguinaldo" text="Fecha oficial de pago de la 2ª cuota de SAC. Al iniciar enero el sistema alerta automáticamente para confirmar las fechas del año nuevo." align="center" position="bottom" />
                </div>
                <div className="mt-1 font-mono text-lg font-bold text-slate-900 dark:text-white">
                  {formatShortDate(sacDates?.current?.diciembre)}
                </div>
                <div className="text-[11px] text-slate-500">Dispara recordatorio anual en Enero</div>
              </div>
              <div className="rounded-xl border border-emerald-200/80 bg-emerald-50/50 p-3 dark:border-emerald-500/25 dark:bg-emerald-500/10">
                <div className="flex items-center justify-between gap-1 text-[11px] font-semibold uppercase text-emerald-700 dark:text-emerald-300">
                  <span>Solo Aguinaldo (SAC) Total</span>
                  <InfoTip
                    title="Provisión SAC Semestral y Diaria"
                    text={`Suma del aguinaldo de todas las sucursales filtradas. Mensual: ${formatARS(sacMensualTotal)} · Diario (${daysInMonth}d corridos): ${formatARS(sacDiarioCorrido)} · Si ahorrás 26 días operativos/mes: ${formatARS(sacDiario26)}/día.`}
                    align="center"
                    position="bottom"
                  />
                </div>
                <div className="mt-1 font-mono text-lg font-bold text-emerald-700 dark:text-emerald-300">
                  {formatARS(sacDiarioCorrido)} <span className="text-xs font-semibold">/ día</span>
                </div>
                <div className="text-[11px] text-emerald-700/80 dark:text-emerald-300/80">
                  Mes: {formatARS(sacMensualTotal)} · 6 meses: {formatARS(data.provision_sac_semestral)}
                </div>
              </div>
              <div className="rounded-xl border border-blue-200/80 bg-blue-50/50 p-3 dark:border-blue-500/20 dark:bg-blue-500/10">
                <div className="flex items-center justify-between gap-1 text-[11px] font-semibold uppercase text-blue-700 dark:text-blue-300">
                  <span>Cargas Patronales (Aparte)</span>
                  <InfoTip
                    title="Contribuciones Patronales (NO es Aguinaldo)"
                    text="Provisión estimada de cargas sociales (24% provisional sobre salario + SAC). Va separada del Aguinaldo para no mezclar cuentas de Mercado Pago."
                    align="right"
                    position="bottom"
                  />
                </div>
                <div className="mt-1 font-mono text-lg font-bold text-blue-700 dark:text-blue-300">
                  {formatARS(cargasMensualTotal)}
                </div>
                <div className="text-[11px] text-blue-600/80 dark:text-blue-400">
                  Diario ({daysInMonth}d): {cargasMensualTotal != null ? formatARS(cargasMensualTotal / daysInMonth) : '—'}
                </div>
              </div>
            </div>

            {/* Notificaciones activas de SAC / Recálculo Mercado Pago */}
            {sacAlerts.length > 0 ? (
              <div className="mb-4 space-y-2">
                {sacAlerts.slice(0, 3).map((al) => (
                  <div
                    key={al.id}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-amber-500/30 bg-amber-500/10 px-3.5 py-2.5 text-xs"
                  >
                    <div className="flex items-start gap-2">
                      <BellRing className="mt-0.5 h-4 w-4 shrink-0 text-amber-500" />
                      <div>
                        <span className="font-bold text-amber-800 dark:text-amber-300">{al.titulo}</span>
                        {al.descripcion && (
                          <p className="mt-0.5 text-slate-700 dark:text-slate-300">{al.descripcion}</p>
                        )}
                      </div>
                    </div>
                    <Button size="sm" variant="outline" onClick={() => onNavigate('payroll')}>
                      Ajustar reserva →
                    </Button>
                  </div>
                ))}
              </div>
            ) : (
              <div className="mb-4 flex items-center gap-2 rounded-xl border border-emerald-500/20 bg-emerald-500/5 px-3 py-2 text-xs text-emerald-700 dark:text-emerald-300">
                <BellRing className="h-3.5 w-3.5 shrink-0" />
                <span>
                  Notificaciones de SAC y Mercado Pago al día: cuando se modifique un salario o inicie enero, el sistema alertará aquí automáticamente para recalcular la reserva diaria.
                </span>
              </div>
            )}

            {/* Desglose por las 4 sucursales y su cuenta de Mercado Pago */}
            <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
              {(data.por_sucursal || []).map((s) => {
                const sacMes = s.provision_sac_mensual ?? (s.masa_mensual / 12);
                const sacSem = sacMes * 6;
                const sacDiaCorrido = sacMes / daysInMonth;
                const sacDia26 = sacMes / 26;
                const mpAccount = sacDates?.mp_accounts?.[s.local] || `Mercado Pago · ${s.local}`;
                const isMision = (s.razon_social || '').toLowerCase().includes('misi');
                return (
                  <div
                    key={s.local}
                    className={`rounded-2xl border bg-white p-3.5 shadow-sm dark:bg-[#0F172A] border-t-4 ${
                      isMision
                        ? 'border-slate-200 border-t-blue-500 dark:border-slate-800 dark:border-t-blue-500'
                        : 'border-slate-200 border-t-orange-500 dark:border-slate-800 dark:border-t-orange-500'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-base font-extrabold tracking-tight text-slate-900 dark:text-white">{s.local}</span>
                      <Badge variant={isMision ? 'primary' : 'warning'}>{s.razon_social}</Badge>
                    </div>
                    <div className="mt-1 truncate text-[11px] font-medium text-blue-600 dark:text-blue-400">
                      {mpAccount}
                    </div>

                    <div className="mt-2.5 rounded-xl border border-emerald-500/30 bg-emerald-500/[0.07] p-2.5">
                      <div className="flex items-center justify-between gap-1">
                        <span className="text-[10px] font-bold uppercase tracking-wide text-emerald-700 dark:text-emerald-300">
                          Ahorro diario SAC (MP)
                        </span>
                        <InfoTip
                          title={`Cálculo diario · ${s.local}`}
                          text={`SAC mensual de ${s.local} (${formatARS(sacMes)}) ÷ ${daysInMonth} días corridos = ${formatARS(sacDiaCorrido)}/día. Si solo apartás 26 días operativos/mes = ${formatARS(sacDia26)}/día. No incluye cargas patronales.`}
                          align="right"
                        />
                      </div>
                      <div className="mt-0.5 font-mono text-lg font-extrabold text-emerald-700 dark:text-emerald-300">
                        {formatARS(sacDiaCorrido)} <span className="text-xs font-semibold">/ día</span>
                      </div>
                      <div className="text-[10px] text-emerald-700/80 dark:text-emerald-300/80">
                        26 días oper.: {formatARS(sacDia26)}/día
                      </div>
                    </div>

                    <div className="mt-2.5 space-y-1.5 border-t border-slate-100 pt-2 text-xs dark:border-slate-800">
                      <div className="flex items-center justify-between">
                        <span className="text-slate-500">SAC mensual (1/12):</span>
                        <span className="font-mono font-semibold text-slate-800 dark:text-slate-200">
                          {formatARS(sacMes)}
                        </span>
                      </div>
                      <div className="flex items-center justify-between">
                        <span className="text-slate-500">Meta SAC Semestral:</span>
                        <span className="font-mono font-bold text-blue-600 dark:text-blue-400">
                          {formatARS(sacSem)}
                        </span>
                      </div>
                      <div className="flex items-center justify-between text-[11px] text-slate-400 pt-1">
                        <span>Dotación: {s.headcount} pers.</span>
                        <span>Masa: {formatMillions(s.masa_mensual)}</span>
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          </Card>
        );
      })()}

      {/* Widget Macro: Tendencia Mensual de Gasto en Horas Extra vs Pérdida por Ausentismo */}
      {prod && (
        <Card className="p-5">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
            <div>
              <div className="flex items-center gap-2">
                <Badge variant="primary">Tendencia Macro · Productividad</Badge>
              </div>
              <h3 className="mt-1.5 text-base font-bold text-slate-900 dark:text-white">
                Evolución Mensual: Horas Extra vs Pérdida por Ausentismo (ARS)
              </h3>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Filtrado por {filters.razon_social === 'Todas' ? 'todas las razones sociales' : filters.razon_social}
                {filters.local !== 'Todas' ? ` · ${filters.local}` : ''}
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-3">
              <div className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs dark:border-slate-800 dark:bg-slate-900/60">
                <span className="text-slate-500">Horas Extra: </span>
                <strong className="text-blue-600 dark:text-blue-400">
                  {formatARS(prod.macro?.costo_horas_extra_total_ars || 0)}
                </strong>
              </div>
              <div className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs dark:border-slate-800 dark:bg-slate-900/60">
                <span className="text-slate-500">Ausentismo: </span>
                <strong className="text-rose-600 dark:text-rose-400">
                  {formatARS(prod.macro?.costo_ausentismo_total_ars || 0)}
                </strong>
              </div>
              <Button size="sm" variant="outline" onClick={() => onNavigate('productivity')}>
                Ver análisis completo en Productividad POS →
              </Button>
            </div>
          </div>

          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={prod.tendencia_mensual || []} margin={{ top: 8, right: 16, left: 8, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.15)" />
                <XAxis dataKey="mes" tick={{ fontSize: 12, fill: '#94a3b8' }} />
                <YAxis
                  tick={{ fontSize: 11, fill: '#94a3b8' }}
                  tickFormatter={(v) => `$${Math.round(Number(v) / 1000)}k`}
                />
                <Tooltip
                  cursor={{ fill: 'rgba(148, 163, 184, 0.12)' }}
                  formatter={(value: any) => formatARS(Number(value || 0))}
                  contentStyle={{
                    backgroundColor: '#0f172a',
                    border: '1px solid #1e293b',
                    borderRadius: '12px',
                    color: '#f8fafc',
                    fontSize: '12px',
                  }}
                  labelStyle={{ color: '#f8fafc', fontWeight: 700 }}
                />
                <Bar dataKey="costo_horas_extra_ars" name="Gasto Horas Extra (ARS)" fill="#2563EB" radius={[6, 6, 0, 0]} />
                <Bar dataKey="costo_ausentismo_ars" name="Pérdida Ausentismo (ARS)" fill="#F43F5E" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      )}

      {/* Filtro y Gráficas de Situación Registral (En Blanco / En Negro / Mixto) + Brechas de Cobertura */}
      {filters.role !== 'Supervisor de Área' && (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="text-xs font-bold uppercase tracking-wider text-slate-500">
              Filtrar KPIs y Gráficas por Situación Registral (Ley Argentina)
            </div>
            <div className="flex flex-wrap gap-1.5">
              {[
                { id: 'Todas', label: 'Todos' },
                { id: 'Formal (En blanco)', label: 'En blanco registrado' },
                { id: 'Blanco (provisional Excel)', label: 'Blanco (Excel)' },
                { id: 'Informal (En negro)', label: 'En negro registrado' },
                { id: 'Negro (provisional Excel)', label: 'Negro (Excel)' },
                { id: 'Mixto (Recibo + Adicional)', label: 'Mixto' },
                { id: 'Pendiente de confirmar', label: 'Pendiente' },
              ].map((opt) => (
                <button
                  key={opt.id}
                  type="button"
                  onClick={() => setRegFilter(opt.id)}
                  className={`rounded-xl px-3 py-1 text-xs font-semibold transition-colors cursor-pointer ${
                    regFilter === opt.id
                      ? 'bg-blue-600 text-white'
                      : 'border border-slate-200 bg-white text-slate-600 hover:bg-slate-50 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300'
                  }`}
                >
                  {opt.label}
                </button>
              ))}
            </div>
          </div>

          <div className="grid gap-5 lg:grid-cols-2">
            <Card className="p-5">
              <div className="mb-3 flex items-center justify-between">
                <div>
                  <h3 className="text-sm font-bold text-slate-900 dark:text-white">
                    Situación Registral (En Blanco / En Negro / Mixto)
                  </h3>
                  <p className="text-xs text-slate-500">
                    Provisión patronal estimada sobre remuneración total: {formatARS(data.costos_y_provisiones?.costos.provision_cargas_sociales)}
                  </p>
                </div>
                <Badge variant="outline">Ley Argentina</Badge>
              </div>
              <div className="h-56 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={(data as any).por_registracion || []} margin={{ top: 6, right: 12, left: -12, bottom: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.15)" />
                    <XAxis dataKey="situacion" tick={{ fontSize: 10, fill: '#94a3b8' }} />
                    <YAxis tick={{ fontSize: 11, fill: '#94a3b8' }} />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: '#0f172a',
                        border: '1px solid #1e293b',
                        borderRadius: '12px',
                        color: '#f8fafc',
                        fontSize: '12px',
                      }}
                    />
                    <Bar dataKey="headcount" name="Trabajadores" fill="#10B981" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Card>

            <Card className="p-5">
              <div className="mb-3 flex items-center justify-between">
                <div>
                  <h3 className="text-sm font-bold text-slate-900 dark:text-white">
                    Dotación de referencia y legajos validados por sucursal
                  </h3>
                  <p className="text-xs text-slate-500">
                    Referencia de plantilla, no cobertura simultánea. Consultar el monitor de horarios para ver déficit por hora.
                  </p>
                </div>
                <Badge variant="outline">Validación de plantilla</Badge>
              </div>
              <div className="h-56 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={(data as any).brechas_cobertura || []} margin={{ top: 6, right: 12, left: -12, bottom: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.15)" />
                    <XAxis dataKey="local" tick={{ fontSize: 11, fill: '#94a3b8' }} />
                    <YAxis tick={{ fontSize: 11, fill: '#94a3b8' }} />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: '#0f172a',
                        border: '1px solid #1e293b',
                        borderRadius: '12px',
                        color: '#f8fafc',
                        fontSize: '12px',
                      }}
                    />
                    <Bar dataKey="requerido" name="Requerido (Excel)" fill="#64748B" radius={[6, 6, 0, 0]} />
                    <Bar dataKey="validados" name="Validados" fill="#2563EB" radius={[6, 6, 0, 0]} />
                    <Bar dataKey="brecha" name="Brecha / Faltante" fill="#F43F5E" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Card>
          </div>
        </div>
      )}
    </motion.div>
  );
}
