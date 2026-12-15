import React, { useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import {
  AlertCircle,
  AlertTriangle,
  Building2,
  CalendarDays,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Clock,
  LayoutGrid,
  PlusCircle,
  RefreshCw,
  Sparkles,
  Umbrella,
  UserCheck,
  Users,
} from 'lucide-react';
import { toast } from 'sonner';
import { api } from '../lib/api';
import { formatDateAR } from '../lib/utils';
import type { Employee, GlobalFilters, ScheduleResponse } from '../types/rrhh';
import { Badge, Button, Card, Drawer, Input, Select, Skeleton } from '../components/ui/primitives';
import { AbsencesPanel, OvertimePanel } from '../components/ScheduleProductivityPanels';

const BRANCHES_BY_RAZON: Record<string, string[]> = {
  Misión: ['Entrada', 'Savio'],
  'Il Comendatori': ['Colectora', 'Ruta 26'],
};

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

const MESES_CAL = [
  'Enero', 'Febrero', 'Marzo', 'Abril', 'Mayo', 'Junio',
  'Julio', 'Agosto', 'Septiembre', 'Octubre', 'Noviembre', 'Diciembre',
];

const TIME_SLOTS = [
  { key: 'apertura', label: 'Apertura', hours: '07:00-15:00', color: 'border-blue-500/30 bg-blue-500/10 text-blue-700 dark:text-blue-300' },
  { key: 'cortado', label: 'Cortado', hours: '08:30-12:30 / 16:30-20:30', color: 'border-cyan-500/30 bg-cyan-500/10 text-cyan-700 dark:text-cyan-300' },
  { key: 'refuerzo', label: 'Refuerzo / Otro', hours: '10:00-18:00', color: 'border-violet-500/30 bg-violet-500/10 text-violet-700 dark:text-violet-300' },
  { key: 'cierre', label: 'Cierre', hours: '14:00-22:00', color: 'border-indigo-500/30 bg-indigo-500/10 text-indigo-700 dark:text-indigo-300' },
  { key: 'licencia', label: 'Vacaciones / Licencias', hours: 'LCT / Médica', color: 'border-amber-500/30 bg-amber-500/10 text-amber-700 dark:text-amber-300' },
  { key: 'descanso', label: 'Descanso', hours: 'Franco semanal', color: 'border-slate-300 bg-slate-100 text-slate-600 dark:border-slate-700 dark:bg-slate-800/70 dark:text-slate-400' },
];

function classifySlot(turno: string, tipo: string): string {
  if (tipo === 'licencia') return 'licencia';
  if (tipo === 'descanso' || turno.toLowerCase().includes('descanso')) return 'descanso';
  const t = turno.toLowerCase();
  if (t.includes('apertura') || t.includes('07:00')) return 'apertura';
  if (t.includes('cortado') || t.includes('08:30')) return 'cortado';
  if (t.includes('cierre') || t.includes('14:00')) return 'cierre';
  return 'refuerzo';
}

export function SchedulePage({
  filters,
  employees,
}: {
  filters: GlobalFilters;
  employees: Employee[];
}) {
  const [startDate, setStartDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [days, setDays] = useState(7);
  const [subTab, setSubTab] = useState<'turnos' | 'ausentismo' | 'horas_extra'>('turnos');
  const [viewMode, setViewMode] = useState<'hours' | 'employees'>('hours');
  const [data, setData] = useState<ScheduleResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [selectedShift, setSelectedShift] = useState<SelectedShift | null>(null);

  const currentYear = Number(startDate.slice(0, 4)) || 2026;
  const currentMonth = Number(startDate.slice(5, 7)) - 1;

  const shiftDays = (delta: number) => {
    const d = new Date(startDate + 'T12:00:00');
    d.setDate(d.getDate() + delta);
    setStartDate(d.toISOString().slice(0, 10));
  };

  const selectMonth = (year: number, monthIdx: number) => {
    const m = String(monthIdx + 1).padStart(2, '0');
    setStartDate(`${year}-${m}-01`);
  };

  // Global assignment panel state
  const [assignEmpId, setAssignEmpId] = useState('');
  const [assignBranch, setAssignBranch] = useState('');
  const [assignDate, setAssignDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [assignTurno, setAssignTurno] = useState('Apertura (07:00-15:00)');
  const [assignNote, setAssignNote] = useState('');
  const [checkData, setCheckData] = useState<any>(null);
  const [checking, setChecking] = useState(false);
  const [assigning, setAssigning] = useState(false);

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

  const employeeOptions =
    employees.length > 0
      ? employees.map((e) => ({
          id: e.id,
          nombre: e.nombre,
          local: e.local,
          unidad_negocio: e.unidad_negocio,
        }))
      : (data?.matrix || []).map((m) => ({
          id: m.employee_id,
          nombre: m.nombre,
          local: m.local,
          unidad_negocio: m.unidad_negocio,
        }));

  useEffect(() => {
    if (!assignEmpId && employeeOptions.length > 0) {
      setAssignEmpId(employeeOptions[0].id);
    }
  }, [employeeOptions.length, assignEmpId]);

  const selectedAssignEmp = employees.find((e) => e.id === assignEmpId);
  const allowedBranchesForEmp = selectedAssignEmp
    ? BRANCHES_BY_RAZON[selectedAssignEmp.razon_social] || [selectedAssignEmp.local]
    : ['Entrada', 'Savio', 'Colectora', 'Ruta 26'];

  useEffect(() => {
    if (selectedAssignEmp) {
      setAssignBranch(selectedAssignEmp.local);
    }
  }, [assignEmpId]);

  const runCheck = (empId: string, fecha: string, targetBranch?: string) => {
    if (!empId || !fecha) return;
    setChecking(true);
    api
      .checkSchedule(empId, fecha, targetBranch || undefined)
      .then(setCheckData)
      .catch(() => setCheckData(null))
      .finally(() => setChecking(false));
  };

  useEffect(() => {
    if (assignEmpId && assignDate) {
      runCheck(assignEmpId, assignDate, assignBranch);
    }
  }, [assignEmpId, assignDate, assignBranch]);

  useEffect(() => {
    if (selectedShift) {
      setNuevoTurno(selectedShift.turno);
      setReemplazoPor(selectedShift.reemplazo_por || '');
    }
  }, [selectedShift]);

  const handleGlobalAssign = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!assignEmpId) return;
    setAssigning(true);
    try {
      const transferTag =
        selectedAssignEmp && assignBranch && assignBranch !== selectedAssignEmp.local
          ? `Traslado a ${assignBranch} (${selectedAssignEmp.razon_social})`
          : '';
      const finalNote = [transferTag, assignNote].filter(Boolean).join(' · ') || 'Asignación global de horario';
      await api.createReplacement({
        fecha: assignDate,
        employee_id: assignEmpId,
        turno: assignTurno,
        reemplazo_por: finalNote,
        rol: filters.role,
      });
      toast.success(
        transferTag
          ? `Horario asignado con ${transferTag} (${formatDateAR(assignDate)})`
          : `Horario asignado para el ${formatDateAR(assignDate)}`
      );
      setAssignNote('');
      load();
      runCheck(assignEmpId, assignDate, assignBranch);
    } catch (err: any) {
      toast.error(err.message || 'No se pudo asignar el horario');
    } finally {
      setAssigning(false);
    }
  };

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
      if (assignEmpId && assignDate) runCheck(assignEmpId, assignDate);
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
            Asigna horarios de forma global cotejando vacaciones y compañeros, o haz clic en cualquier celda.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <div className="flex items-center rounded-xl border border-slate-200 bg-white p-0.5 dark:border-slate-800 dark:bg-slate-900">
            <button
              type="button"
              onClick={() => setViewMode('hours')}
              className={`rounded-lg px-2.5 py-1 text-xs font-semibold transition-colors cursor-pointer ${
                viewMode === 'hours'
                  ? 'bg-blue-600 text-white'
                  : 'text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white'
              }`}
            >
              <LayoutGrid className="mr-1 inline h-3.5 w-3.5" />
              Por Horario
            </button>
            <button
              type="button"
              onClick={() => setViewMode('employees')}
              className={`rounded-lg px-2.5 py-1 text-xs font-semibold transition-colors cursor-pointer ${
                viewMode === 'employees'
                  ? 'bg-blue-600 text-white'
                  : 'text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white'
              }`}
            >
              <Users className="mr-1 inline h-3.5 w-3.5" />
              Por Trabajador
            </button>
          </div>

          <div className="flex items-center gap-1">
            <Button type="button" variant="outline" size="sm" onClick={() => shiftDays(-days)} title="Período anterior">
              <ChevronLeft className="h-4 w-4" />
            </Button>
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => setStartDate(new Date().toISOString().slice(0, 10))}
            >
              Hoy
            </Button>
            <Button type="button" variant="outline" size="sm" onClick={() => shiftDays(days)} title="Período siguiente">
              <ChevronRight className="h-4 w-4" />
            </Button>
          </div>

          <Select
            value={currentMonth}
            onChange={(e) => selectMonth(currentYear, Number(e.target.value))}
            className="h-9 text-xs"
          >
            {MESES_CAL.map((m, idx) => (
              <option key={m} value={idx}>
                {m}
              </option>
            ))}
          </Select>

          <Select
            value={currentYear}
            onChange={(e) => selectMonth(Number(e.target.value), currentMonth)}
            className="h-9 text-xs"
          >
            <option value={2026}>2026</option>
            <option value={2027}>2027</option>
          </Select>

          <Input
            type="date"
            value={startDate}
            onChange={(e) => setStartDate(e.target.value)}
            className="w-36 text-xs"
          />

          <Select value={days} onChange={(e) => setDays(Number(e.target.value))} className="h-9 text-xs">
            <option value={7}>7 días</option>
            <option value={14}>14 días</option>
            <option value={31}>Mes completo</option>
          </Select>

          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => {
              if (!data) return;
              const win = window.open('', '_blank', 'width=1000,height=700');
              if (!win) return;
              const headers = data.fechas.map((f) => `<th>${f.dia_semana.slice(0, 3)} ${f.fecha.slice(5)}</th>`).join('');
              const rows = data.matrix
                .map(
                  (r) =>
                    `<tr><td><b>${r.nombre}</b><br/><small>${r.local} · ${r.unidad_negocio}</small></td>${r.cells
                      .map((c) => `<td>${c.turno}</td>`)
                      .join('')}</tr>`
                )
                .join('');
              win.document.write(`<!doctype html><html><head><title>Horarios El Luchador</title><style>body{font-family:Arial,sans-serif;padding:20px;color:#111}h2{margin:0 0 6px}table{width:100%;border-collapse:collapse;font-size:11px;margin-top:12px}th,td{border:1px solid #ccc;padding:6px;text-align:left}th{background:#f1f5f9}</style></head><body><h2>Grilla de Horarios — El Luchador RRHH</h2><p>Período desde ${startDate} (${days} días) · Filtro: ${filters.razon_social} / ${filters.local}</p><table><thead><tr><th>Trabajador</th>${headers}</tr></thead><tbody>${rows}</tbody></table></body></html>`);
              win.document.close();
              win.focus();
              win.print();
            }}
          >
            Exportar PDF
          </Button>
        </div>
      </div>

      {/* Sub-navegación de Turnos, Ausentismo y Horas Extra */}
      <div className="flex flex-wrap items-center gap-2 border-b border-slate-200 pb-3 dark:border-slate-800">
        {[
          { id: 'turnos', label: 'Planificador de Turnos' },
          { id: 'ausentismo', label: 'Ausentismo & Costo ARS' },
          { id: 'horas_extra', label: 'Horas Extra (LCT AR)' },
        ].map((t) => (
          <button
            key={t.id}
            type="button"
            onClick={() => setSubTab(t.id as any)}
            className={`rounded-xl px-3.5 py-2 text-xs font-semibold transition-all cursor-pointer ${
              subTab === t.id
                ? 'bg-blue-600 text-white shadow-sm shadow-blue-600/25'
                : 'border border-slate-200 bg-white text-slate-600 hover:bg-slate-50 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300'
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {subTab === 'ausentismo' && <AbsencesPanel filters={filters} employees={employees} />}
      {subTab === 'horas_extra' && <OvertimePanel filters={filters} employees={employees} />}

      {subTab === 'turnos' && (
        <>
      {/* Asignación Global de Horarios */}
      <Card className="p-5">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <PlusCircle className="h-4 w-4 text-blue-500" />
            <h2 className="text-sm font-bold text-slate-900 dark:text-white">
              Asignación Global de Horarios
            </h2>
          </div>
          <span className="text-xs text-slate-500 dark:text-slate-400">
            Cotejo automático de vacaciones LCT, feriados AR y equipo en sucursal (misma Razón Social)
          </span>
        </div>

        <form onSubmit={handleGlobalAssign} className="grid gap-3 md:grid-cols-12">
          <div className="md:col-span-3">
            <label className="mb-1 block text-xs font-medium text-slate-500">Trabajador</label>
            <Select
              value={assignEmpId}
              onChange={(e) => setAssignEmpId(e.target.value)}
              className="w-full text-xs"
            >
              {employeeOptions.length === 0 && <option value="">Cargando trabajadores...</option>}
              {employeeOptions.map((e) => (
                <option key={e.id} value={e.id}>
                  {e.id} · {e.nombre} ({e.local})
                </option>
              ))}
            </Select>
          </div>
          <div className="md:col-span-2">
            <label className="mb-1 block text-xs font-medium text-slate-500">
              Sucursal ({selectedAssignEmp?.razon_social || 'Razón Social'})
            </label>
            <Select
              value={assignBranch}
              onChange={(e) => setAssignBranch(e.target.value)}
              className="w-full text-xs"
            >
              {allowedBranchesForEmp.map((b) => (
                <option key={b} value={b}>
                  {b} {selectedAssignEmp && b !== selectedAssignEmp.local ? '(Traslado)' : '(Base)'}
                </option>
              ))}
            </Select>
          </div>
          <div className="md:col-span-2">
            <label className="mb-1 block text-xs font-medium text-slate-500">Día</label>
            <Input
              type="date"
              value={assignDate}
              onChange={(e) => setAssignDate(e.target.value)}
              className="text-xs"
              required
            />
          </div>
          <div className="md:col-span-2">
            <label className="mb-1 block text-xs font-medium text-slate-500">Horario</label>
            <Select
              value={assignTurno}
              onChange={(e) => setAssignTurno(e.target.value)}
              className="w-full text-xs"
            >
              <option value="Mañana (07:30-15:30)">Mañana (07:30-15:30)</option>
              <option value="Tarde (12:30-20:30)">Tarde (12:30-20:30)</option>
              <option value="Cortado / Refuerzo (07:30-12:00 / 17:00-20:30)">Cortado / Refuerzo (07:30-12:00 / 17:00-20:30)</option>
              <option value="Producción Mañana (05:00-13:00)">Producción Mañana (05:00-13:00)</option>
              <option value="Domingo / Feriado (07:30-13:30)">Domingo / Feriado (07:30-13:30)</option>
              <option value="Colectora Domingo (08:00-13:00)">Colectora Domingo (08:00-13:00)</option>
              <option value="Apertura (07:00-15:00)">Apertura (07:00-15:00)</option>
              <option value="Cierre (14:00-22:00)">Cierre (14:00-22:00)</option>
              <option value="Descanso">Descanso</option>
            </Select>
          </div>
          <div className="md:col-span-2">
            <label className="mb-1 block text-xs font-medium text-slate-500">Nota (opcional)</label>
            <Input
              value={assignNote}
              onChange={(e) => setAssignNote(e.target.value)}
              placeholder="Ej. Refuerzo feriado"
              className="text-xs"
            />
          </div>
          <div className="flex items-end md:col-span-1">
            <Button type="submit" className="w-full" disabled={assigning || !assignEmpId}>
              {assigning ? '...' : 'Asignar'}
            </Button>
          </div>
        </form>

        {/* Panel de cotejo en vivo */}
        <div className="mt-4 rounded-xl border border-slate-200/80 bg-slate-50/70 p-4 dark:border-slate-800 dark:bg-slate-900/50">
          {checking || !checkData ? (
            <Skeleton className="h-16 w-full" />
          ) : (
            <div className="grid gap-4 lg:grid-cols-2">
              {/* Estado de vacaciones y feriado */}
              <div className="space-y-2.5">
                <div className="flex flex-wrap items-center gap-2 text-xs font-semibold text-slate-700 dark:text-slate-200">
                  <CalendarDays className="h-4 w-4 text-blue-500" />
                  <span>
                    {checkData.dia_semana} {formatDateAR(checkData.fecha)} · {checkData.employee.local} ({checkData.employee.unidad_negocio})
                  </span>
                  {checkData.es_feriado && (
                    <Badge variant="warning">Feriado AR: {checkData.feriado_nombre}</Badge>
                  )}
                </div>

                {checkData.vacaciones_conflicto.length > 0 ? (
                  <div className="flex items-start gap-2 rounded-lg border border-rose-500/30 bg-rose-500/10 p-2.5 text-xs text-rose-700 dark:text-rose-300">
                    <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
                    <div>
                      <span className="font-bold">Conflicto de vacaciones / licencia:</span>{' '}
                      {checkData.vacaciones_conflicto
                        .map((v: any) => `${v.tipo} (${v.estado}, ${formatDateAR(v.inicio)} al ${formatDateAR(v.fin)})`)
                        .join('; ')}
                    </div>
                  </div>
                ) : (
                  <div className="flex items-center gap-2 rounded-lg border border-emerald-500/25 bg-emerald-500/10 px-3 py-2 text-xs text-emerald-700 dark:text-emerald-300">
                    <Umbrella className="h-3.5 w-3.5" />
                    Sin vacaciones ni licencias programadas para esta fecha.
                  </div>
                )}

                <div className="text-xs text-slate-500 dark:text-slate-400">
                  Turno actual registrado:{' '}
                  <span className="font-semibold text-slate-800 dark:text-slate-200">
                    {checkData.turno_actual.turno}
                  </span>{' '}
                  · Cobertura en {checkData.employee.unidad_negocio}:{' '}
                  <span className="font-mono font-bold">
                    {checkData.activos_misma_unidad}/{checkData.minimo_unidad}
                  </span>{' '}
                  compañeros activos.
                </div>
              </div>

              {/* Compañeros asignados ese día */}
              <div>
                <div className="mb-2 flex items-center justify-between text-xs font-semibold text-slate-700 dark:text-slate-200">
                  <span className="flex items-center gap-1.5">
                    <Users className="h-3.5 w-3.5 text-blue-500" />
                    Con quiénes más le tocaría ese día ({checkData.companeros_dia.length})
                  </span>
                </div>
                {checkData.companeros_dia.length === 0 ? (
                  <div className="rounded-lg border border-dashed border-slate-300 p-3 text-xs text-slate-500 dark:border-slate-700">
                    Aún no hay otros trabajadores asignados ese día en {checkData.employee.local}.
                  </div>
                ) : (
                  <div className="flex max-h-28 flex-wrap gap-1.5 overflow-y-auto pr-1">
                    {checkData.companeros_dia.map((c: any) => (
                      <span
                        key={c.employee_id}
                        title={`${c.rol} · ${c.turno}`}
                        className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-[11px] dark:border-slate-700 dark:bg-slate-800/80"
                      >
                        <span className="font-semibold text-slate-800 dark:text-slate-100">{c.nombre}</span>
                        <span className="text-slate-400">·</span>
                        <span className="text-blue-600 dark:text-blue-400">{c.unidad_negocio}</span>
                        <span className="font-mono text-[10px] text-slate-500">({parseTurnoLabel(c.turno).title})</span>
                      </span>
                    ))}
                  </div>
                )}
              </div>
            </div>
          )}
        </div>
      </Card>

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

      {/* Matriz / Calendario */}
      <Card className="overflow-hidden">
        {loading || !data ? (
          <div className="space-y-3 p-5">
            {Array.from({ length: 6 }).map((_, i) => (
              <Skeleton key={i} className="h-10 w-full" />
            ))}
          </div>
        ) : viewMode === 'hours' ? (
          <>
            {/* Vista Mobile: Agenda vertical por día */}
            <div className="space-y-3 p-3 md:hidden">
              {data.fechas.map((f, fIdx) => (
                <div
                  key={f.fecha}
                  className="rounded-xl border border-slate-200/80 bg-slate-50/70 p-3 dark:border-slate-800 dark:bg-slate-900/50"
                >
                  <div className="mb-2.5 flex items-center justify-between border-b border-slate-200/70 pb-2 dark:border-slate-800">
                    <div className="text-xs font-bold text-slate-900 dark:text-white">
                      {f.dia_semana} {f.fecha.slice(8, 10)}/{f.fecha.slice(5, 7)}
                    </div>
                    {f.es_feriado && (
                      <Badge variant="warning" className="text-[10px]">
                        Feriado AR
                      </Badge>
                    )}
                  </div>
                  <div className="space-y-2.5">
                    {TIME_SLOTS.map((slot) => {
                      const assigned = data.matrix
                        .map((row) => ({ row, cell: row.cells[fIdx] }))
                        .filter(({ cell }) => cell && classifySlot(cell.turno, cell.tipo) === slot.key);
                      if (assigned.length === 0) return null;
                      return (
                        <div key={slot.key}>
                          <div className="mb-1 text-[11px] font-semibold text-slate-500">
                            {slot.label} <span className="font-mono text-[10px]">({slot.hours})</span>
                          </div>
                          <div className="flex flex-wrap gap-1.5">
                            {assigned.map(({ row, cell }) => (
                              <button
                                key={row.employee_id}
                                type="button"
                                onClick={() =>
                                  setSelectedShift({
                                    employee_id: row.employee_id,
                                    nombre: row.nombre,
                                    local: row.local,
                                    unidad_negocio: row.unidad_negocio,
                                    rol: row.rol,
                                    fecha: cell.fecha,
                                    dia_semana: f.dia_semana,
                                    es_feriado: cell.es_feriado,
                                    feriado_nombre: cell.feriado_nombre,
                                    turno: cell.turno,
                                    tipo: cell.tipo,
                                    reemplazo_por: cell.reemplazo_por,
                                  })
                                }
                                className={`rounded-lg border px-2.5 py-1.5 text-left text-[11px] font-semibold cursor-pointer ${slot.color}`}
                              >
                                {row.nombre}
                              </button>
                            ))}
                          </div>
                        </div>
                      );
                    })}
                  </div>
                </div>
              ))}
            </div>

            {/* Vista Desktop: Tabla por Franja Horaria */}
            <div className="hidden overflow-x-auto md:block">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-200 bg-slate-50/80 dark:border-slate-800 dark:bg-slate-900/60">
                <tr>
                  <th className="sticky left-0 z-10 min-w-[175px] bg-slate-50 px-4 py-3 font-semibold text-slate-600 dark:bg-slate-900 dark:text-slate-300">
                    Franja Horaria
                  </th>
                  {data.fechas.map((f) => (
                    <th key={f.fecha} className="min-w-[155px] px-2.5 py-3 text-center">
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
                {TIME_SLOTS.map((slot) => (
                  <tr key={slot.key} className="align-top">
                    <td className="sticky left-0 z-10 bg-white px-4 py-3 dark:bg-[#111623]">
                      <div className="font-bold text-slate-900 dark:text-white">{slot.label}</div>
                      <div className="mt-0.5 font-mono text-[11px] text-slate-500">{slot.hours}</div>
                    </td>
                    {data.fechas.map((f, fIdx) => {
                      const assigned = data.matrix
                        .map((row) => ({ row, cell: row.cells[fIdx] }))
                        .filter(({ cell }) => cell && classifySlot(cell.turno, cell.tipo) === slot.key);
                      return (
                        <td key={f.fecha} className="p-2">
                          <div className="flex flex-col gap-1.5">
                            {assigned.length === 0 ? (
                              <span className="py-2 text-center text-[11px] text-slate-400">—</span>
                            ) : (
                              assigned.map(({ row, cell }) => (
                                <button
                                  key={row.employee_id}
                                  type="button"
                                  onClick={() =>
                                    setSelectedShift({
                                      employee_id: row.employee_id,
                                      nombre: row.nombre,
                                      local: row.local,
                                      unidad_negocio: row.unidad_negocio,
                                      rol: row.rol,
                                      fecha: cell.fecha,
                                      dia_semana: f.dia_semana,
                                      es_feriado: cell.es_feriado,
                                      feriado_nombre: cell.feriado_nombre,
                                      turno: cell.turno,
                                      tipo: cell.tipo,
                                      reemplazo_por: cell.reemplazo_por,
                                    })
                                  }
                                  className={`w-full rounded-lg border px-2.5 py-1.5 text-left transition-all hover:scale-[1.02] hover:shadow-xs cursor-pointer ${slot.color}`}
                                >
                                  <div className="truncate text-[11px] font-bold leading-tight">
                                    {row.nombre}
                                  </div>
                                  <div className="truncate text-[10px] opacity-80">
                                    {row.local} · {row.unidad_negocio}
                                  </div>
                                </button>
                              ))
                            )}
                          </div>
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          </>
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
        </>
      )}
    </motion.div>
  );
}
