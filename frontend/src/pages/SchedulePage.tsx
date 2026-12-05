import React, { useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import {
  AlertCircle,
  Building2,
  CalendarDays,
  CheckCircle2,
  Clock,
  RefreshCw,
  Sparkles,
  UserCheck,
} from 'lucide-react';
import { toast } from 'sonner';
import { api } from '../lib/api';
import { formatDateAR } from '../lib/utils';
import type { GlobalFilters, ScheduleResponse } from '../types/rrhh';
import { Badge, Button, Card, Drawer, Input, Select, Skeleton } from '../components/ui/primitives';

type SelectedShift = {
  employee_id: string;
  nombre: string;
  local: string;
  unidad_negocio: string;
  rol: string;
  fecha: string;
  dia_semana: string;
  es_feriado: boolean;
  feriado_nombre: string | null;
  turno: string;
  tipo: 'laboral' | 'descanso' | 'licencia' | 'reemplazo';
  reemplazo_por: string;
};

function parseTurnoLabel(turno: string): { title: string; hours: string } {
  const match = turno.match(/^([^(]+)\((.+)\)$/);
  if (match) {
    return { title: match[1].trim(), hours: match[2].trim() };
  }
  return { title: turno, hours: '' };
}

export function SchedulePage({ filters }: { filters: GlobalFilters }) {
  const [startDate, setStartDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [days, setDays] = useState(7);
  const [data, setData] = useState<ScheduleResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [selectedShift, setSelectedShift] = useState<SelectedShift | null>(null);

  // Form state for quick reassignment / replacement inside Drawer
  const [nuevoTurno, setNuevoTurno] = useState('Apertura (07:00-15:00)');
  const [reemplazoPor, setReemplazoPor] = useState('');
  const [saving, setSaving] = useState(false);

  const load = () => {
    setLoading(true);
    api
      .getSchedule({ ...filters, start_date: startDate, days })
      .then(setData)
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
  }, [filters.razon_social, filters.local, filters.unidad, startDate, days]);

  useEffect(() => {
    if (selectedShift) {
      setNuevoTurno(selectedShift.turno);
      setReemplazoPor(selectedShift.reemplazo_por || '');
    }
  }, [selectedShift]);

  const handleSaveReplacement = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedShift) return;
    setSaving(true);
    try {
      await api.createReplacement({
        fecha: selectedShift.fecha,
        employee_id: selectedShift.employee_id,
        turno: nuevoTurno,
        reemplazo_por: reemplazoPor,
        rol: filters.role,
      });
      toast.success(`Turno actualizado para ${selectedShift.nombre} (${formatDateAR(selectedShift.fecha)})`);
      setSelectedShift(null);
      load();
    } catch (err: any) {
      toast.error(err.message || 'No se pudo actualizar el turno');
    } finally {
      setSaving(false);
    }
  };

  const cellStyle = (tipo: string) => {
    switch (tipo) {
      case 'licencia':
        return 'bg-amber-500/15 text-amber-700 border-amber-500/30 hover:border-amber-500 dark:text-amber-300';
      case 'reemplazo':
        return 'bg-violet-500/15 text-violet-700 border-violet-500/30 hover:border-violet-500 dark:text-violet-300';
      case 'descanso':
        return 'bg-slate-100 text-slate-600 border-slate-200 hover:border-slate-400 dark:bg-slate-800/60 dark:text-slate-400 dark:border-slate-700/60';
      default:
        return 'bg-blue-500/10 text-blue-700 border-blue-500/20 hover:border-blue-500 dark:text-blue-300';
    }
  };

  const tipoBadgeVariant = (tipo: string): 'primary' | 'warning' | 'default' | 'success' => {
    if (tipo === 'licencia') return 'warning';
    if (tipo === 'reemplazo') return 'success';
    if (tipo === 'descanso') return 'default';
    return 'primary';
  };

  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <Badge variant="primary">Calendario Laboral Argentino</Badge>
          <h1 className="mt-2 text-2xl font-extrabold tracking-tight text-slate-900 dark:text-white">
            Planificador de Turnos & Cobertura Mínima
          </h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            Haz clic en cualquier turno para ver el horario completo, detalle de feriado o asignar un reemplazo.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Input
            type="date"
            value={startDate}
            onChange={(e) => setStartDate(e.target.value)}
            className="w-40"
          />
          <Select value={days} onChange={(e) => setDays(Number(e.target.value))}>
            <option value={7}>Vista 7 días</option>
            <option value={14}>Vista 14 días</option>
          </Select>
        </div>
      </div>

      {/* Cobertura Mínima */}
      {data && data.cobertura.length > 0 && (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {data.cobertura.slice(0, 8).map((c, i) => (
            <Card key={i} className="flex items-center justify-between p-3.5">
              <div>
                <div className="text-xs font-bold text-slate-900 dark:text-white">{c.unidad}</div>
                <div className="text-[11px] text-slate-500">{c.local}</div>
              </div>
              <div className="flex items-center gap-2">
                <span className="font-mono text-xs font-bold">
                  {c.activos}/{c.minimo}
                </span>
                {c.cumple ? (
                  <CheckCircle2 className="h-4 w-4 text-emerald-500" />
                ) : (
                  <AlertCircle className="h-4 w-4 text-rose-500" />
                )}
              </div>
            </Card>
          ))}
        </div>
      )}

      {/* Matriz */}
      <Card className="overflow-hidden">
        {loading || !data ? (
          <div className="space-y-3 p-5">
            {Array.from({ length: 6 }).map((_, i) => (
              <Skeleton key={i} className="h-10 w-full" />
            ))}
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-200 bg-slate-50/80 dark:border-slate-800 dark:bg-slate-900/60">
                <tr>
                  <th className="sticky left-0 z-10 min-w-[180px] bg-slate-50 px-4 py-3 font-semibold text-slate-600 dark:bg-slate-900 dark:text-slate-300">
                    Trabajador
                  </th>
                  {data.fechas.map((f) => (
                    <th key={f.fecha} className="min-w-[132px] px-2.5 py-3 text-center">
                      <div className="font-semibold text-slate-800 dark:text-slate-200">
                        {f.dia_semana.slice(0, 3)} {f.fecha.slice(8, 10)}/{f.fecha.slice(5, 7)}
                      </div>
                      {f.es_feriado && (
                        <span
                          title={f.feriado_nombre || 'Feriado Nacional'}
                          className="mt-0.5 inline-block rounded bg-orange-500/15 px-1.5 py-0.5 text-[10px] font-semibold text-orange-600 dark:text-orange-400"
                        >
                          Feriado AR
                        </span>
                      )}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200/70 dark:divide-slate-800/70">
                {data.matrix.slice(0, 35).map((row) => (
                  <tr key={row.employee_id} className="hover:bg-slate-50/60 dark:hover:bg-slate-900/40">
                    <td className="sticky left-0 z-10 bg-white px-4 py-2.5 dark:bg-[#111623]">
                      <div className="font-semibold text-slate-900 dark:text-white">{row.nombre}</div>
                      <div className="text-[11px] text-slate-500">
                        {row.local} · {row.unidad_negocio}
                      </div>
                    </td>
                    {row.cells.map((cell, idx) => {
                      const fechaMeta = data.fechas[idx];
                      const parsed = parseTurnoLabel(cell.turno);
                      return (
                        <td key={cell.fecha} className="p-1.5 text-center">
                          <button
                            type="button"
                            onClick={() =>
                              setSelectedShift({
                                employee_id: row.employee_id,
                                nombre: row.nombre,
                                local: row.local,
                                unidad_negocio: row.unidad_negocio,
                                rol: row.rol,
                                fecha: cell.fecha,
                                dia_semana: fechaMeta?.dia_semana || '',
                                es_feriado: cell.es_feriado,
                                feriado_nombre: cell.feriado_nombre,
                                turno: cell.turno,
                                tipo: cell.tipo,
                                reemplazo_por: cell.reemplazo_por,
                              })
                            }
                            className={`w-full rounded-xl border px-2.5 py-1.5 text-center transition-all hover:scale-[1.02] hover:shadow-xs active:scale-[0.99] cursor-pointer ${cellStyle(
                              cell.tipo
                            )}`}
                          >
                            <div className="truncate text-[11px] font-semibold leading-tight">
                              {parsed.title}
                            </div>
                            {parsed.hours && (
                              <div className="mt-0.5 truncate font-mono text-[10px] opacity-80">
                                {parsed.hours}
                              </div>
                            )}
                          </button>
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {/* Drawer de Detalle y Reasignación de Turno */}
      <Drawer
        open={Boolean(selectedShift)}
        onClose={() => setSelectedShift(null)}
        title={selectedShift?.nombre || ''}
        subtitle={
          selectedShift
            ? `${selectedShift.employee_id} · ${selectedShift.rol} · ${selectedShift.local}`
            : ''
        }
      >
        {selectedShift && (
          <div className="space-y-6">
            {/* Fecha y Feriado */}
            <div className="rounded-2xl border border-slate-200 bg-slate-50/80 p-4 dark:border-slate-800 dark:bg-slate-900/60">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2 text-sm font-bold text-slate-900 dark:text-white">
                  <CalendarDays className="h-4 w-4 text-blue-500" />
                  {selectedShift.dia_semana} {formatDateAR(selectedShift.fecha)}
                </div>
                <Badge variant={tipoBadgeVariant(selectedShift.tipo)}>
                  {selectedShift.tipo.toUpperCase()}
                </Badge>
              </div>

              {selectedShift.es_feriado && (
                <div className="mt-3 flex items-start gap-2 rounded-xl border border-orange-500/30 bg-orange-500/10 p-3 text-xs text-orange-700 dark:text-orange-300">
                  <Sparkles className="mt-0.5 h-4 w-4 shrink-0" />
                  <div>
                    <div className="font-bold">Feriado Nacional Argentino</div>
                    <div className="mt-0.5">{selectedShift.feriado_nombre || 'Día no laborable oficial'}</div>
                  </div>
                </div>
              )}
            </div>

            {/* Horario completo */}
            <div className="space-y-3">
              <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-slate-500">
                <Clock className="h-3.5 w-3.5" /> Detalle del Turno Asignado
              </div>
              <div className="rounded-xl border border-slate-200 p-4 dark:border-slate-800">
                <div className="text-base font-bold text-slate-900 dark:text-white">
                  {selectedShift.turno}
                </div>
                <div className="mt-2 flex flex-wrap gap-2 text-xs text-slate-500 dark:text-slate-400">
                  <span className="inline-flex items-center gap-1">
                    <Building2 className="h-3.5 w-3.5" /> {selectedShift.local} ({selectedShift.unidad_negocio})
                  </span>
                </div>
                {selectedShift.reemplazo_por && (
                  <div className="mt-3 flex items-center gap-2 rounded-lg bg-violet-500/10 px-3 py-2 text-xs font-medium text-violet-700 dark:text-violet-300">
                    <UserCheck className="h-4 w-4" />
                    Reemplazo / Observación: {selectedShift.reemplazo_por}
                  </div>
                )}
              </div>
            </div>

            {/* Reasignación rápida / Reemplazo */}
            <form onSubmit={handleSaveReplacement} className="space-y-4 border-t border-slate-200 pt-5 dark:border-slate-800">
              <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-slate-500">
                <RefreshCw className="h-3.5 w-3.5" /> Modificar Turno o Asignar Reemplazo
              </div>

              <div>
                <label className="mb-1 block text-xs font-medium text-slate-500">Nuevo turno para este día</label>
                <Select
                  value={nuevoTurno}
                  onChange={(e) => setNuevoTurno(e.target.value)}
                  className="w-full"
                >
                  <option value="Apertura (07:00-15:00)">Apertura (07:00-15:00)</option>
                  <option value="Cierre (14:00-22:00)">Cierre (14:00-22:00)</option>
                  <option value="Cortado (08:30-12:30 / 16:30-20:30)">Cortado (08:30-12:30 / 16:30-20:30)</option>
                  <option value="Refuerzo (10:00-18:00)">Refuerzo (10:00-18:00)</option>
                  <option value="Descanso">Descanso</option>
                  <option value="Ausente con reemplazo">Ausente con reemplazo</option>
                </Select>
              </div>

              <div>
                <label className="mb-1 block text-xs font-medium text-slate-500">
                  Reemplazo o traslado desde otra sucursal (opcional)
                </label>
                <Input
                  value={reemplazoPor}
                  onChange={(e) => setReemplazoPor(e.target.value)}
                  placeholder="Ej. Cubre Juan Pérez (Suc. Savio)"
                />
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <Button type="button" variant="outline" onClick={() => setSelectedShift(null)}>
                  Cerrar
                </Button>
                <Button type="submit" disabled={saving}>
                  {saving ? 'Guardando...' : 'Guardar Cambio de Turno'}
                </Button>
              </div>
            </form>
          </div>
        )}
      </Drawer>
    </motion.div>
  );
}
