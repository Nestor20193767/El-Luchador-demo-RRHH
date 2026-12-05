import React, { useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import { Check, Plus, Umbrella, X } from 'lucide-react';
import { toast } from 'sonner';
import { api } from '../lib/api';
import { formatARS, formatDateAR } from '../lib/utils';
import type { Employee, GlobalFilters, VacationBalance, VacationRequest } from '../types/rrhh';
import { Badge, Button, Card, Input, Select, Skeleton } from '../components/ui/primitives';

export function VacationsPage({
  filters,
  employees,
}: {
  filters: GlobalFilters;
  employees: Employee[];
}) {
  const [solicitudes, setSolicitudes] = useState<VacationRequest[]>([]);
  const [saldos, setSaldos] = useState<VacationBalance[]>([]);
  const [loading, setLoading] = useState(true);
  const [empId, setEmpId] = useState('');
  const [tipo, setTipo] = useState('Vacaciones LCT');
  const [inicio, setInicio] = useState(() => new Date().toISOString().slice(0, 10));
  const [fin, setFin] = useState(() => {
    const d = new Date();
    d.setDate(d.getDate() + 13);
    return d.toISOString().slice(0, 10);
  });
  const [obs, setObs] = useState('');

  const load = () => {
    setLoading(true);
    api
      .getVacations(filters.local)
      .then((res) => {
        setSolicitudes(res.solicitudes);
        setSaldos(res.saldos);
      })
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
  }, [filters.local]);

  useEffect(() => {
    if (!empId && employees.length > 0) setEmpId(employees[0].id);
  }, [employees]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!empId) return;
    try {
      await api.createVacation({
        employee_id: empId,
        tipo,
        inicio,
        fin,
        observacion: obs,
        rol: filters.role,
      });
      toast.success('Solicitud de vacaciones registrada');
      setObs('');
      load();
    } catch (err: any) {
      toast.error(err.message || 'Error al crear solicitud');
    }
  };

  const handleResolve = async (id: string, estado: 'Aprobada' | 'Rechazada') => {
    try {
      await api.resolveVacation(id, { estado, rol: filters.role });
      toast.success(`Solicitud ${id} marcada como ${estado}`);
      load();
    } catch (err: any) {
      toast.error(err.message || 'No se pudo actualizar');
    }
  };

  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="space-y-6">
      <div>
        <Badge variant="primary">Ley de Contrato de Trabajo N° 20.744</Badge>
        <h1 className="mt-2 text-2xl font-extrabold tracking-tight text-slate-900 dark:text-white">
          Vacaciones, Licencias y Plus Vacacional
        </h1>
        <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
          Escala legal automática (14 / 21 / 28 / 35 días), flujo de aprobación y cálculo estimado de plus vacacional (base 25).
        </p>
      </div>

      {/* Nueva solicitud */}
      <Card className="p-5">
        <h3 className="mb-3 flex items-center gap-2 text-sm font-bold text-slate-900 dark:text-white">
          <Plus className="h-4 w-4 text-blue-500" /> Registrar Nueva Solicitud
        </h3>
        <form onSubmit={handleCreate} className="grid gap-3 md:grid-cols-6">
          <div className="md:col-span-2">
            <label className="mb-1 block text-xs text-slate-500">Empleado</label>
            <Select value={empId} onChange={(e) => setEmpId(e.target.value)} className="w-full">
              {employees.map((e) => (
                <option key={e.id} value={e.id}>
                  {e.id} · {e.nombre} ({e.local})
                </option>
              ))}
            </Select>
          </div>
          <div>
            <label className="mb-1 block text-xs text-slate-500">Tipo</label>
            <Select value={tipo} onChange={(e) => setTipo(e.target.value)} className="w-full">
              <option value="Vacaciones LCT">Vacaciones LCT</option>
              <option value="Licencia Médica">Licencia Médica</option>
              <option value="Licencia ART">Licencia ART</option>
              <option value="Licencia Especial">Licencia Especial</option>
            </Select>
          </div>
          <div>
            <label className="mb-1 block text-xs text-slate-500">Desde</label>
            <Input type="date" value={inicio} onChange={(e) => setInicio(e.target.value)} required />
          </div>
          <div>
            <label className="mb-1 block text-xs text-slate-500">Hasta</label>
            <Input type="date" value={fin} onChange={(e) => setFin(e.target.value)} required />
          </div>
          <div className="flex items-end">
            <Button type="submit" className="w-full">
              Solicitar
            </Button>
          </div>
        </form>
      </Card>

      {/* Solicitudes activas */}
      <Card className="p-5">
        <h3 className="mb-3 text-sm font-bold text-slate-900 dark:text-white">
          Solicitudes Registradas ({solicitudes.length})
        </h3>
        {solicitudes.length === 0 ? (
          <div className="flex items-center gap-2 rounded-xl border border-dashed border-slate-200 p-6 text-sm text-slate-500 dark:border-slate-800">
            <Umbrella className="h-4 w-4" /> No hay solicitudes cargadas todavía. Crea una arriba para probar el flujo.
          </div>
        ) : (
          <div className="space-y-2">
            {solicitudes.map((s) => (
              <div
                key={s.id}
                className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200/80 p-3.5 dark:border-slate-800"
              >
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-xs font-bold text-blue-600 dark:text-blue-400">{s.id}</span>
                    <span className="font-semibold text-slate-900 dark:text-white">{s.nombre}</span>
                    <Badge
                      variant={
                        s.estado === 'Aprobada' ? 'success' : s.estado === 'Rechazada' ? 'danger' : 'warning'
                      }
                    >
                      {s.estado}
                    </Badge>
                  </div>
                  <div className="mt-1 text-xs text-slate-500">
                    {s.tipo} · {formatDateAR(s.inicio)} al {formatDateAR(s.fin)} ({s.dias} días) · {s.local}
                  </div>
                </div>
                {s.estado === 'Pendiente' && (
                  <div className="flex gap-2">
                    <Button size="sm" onClick={() => handleResolve(s.id, 'Aprobada')}>
                      <Check className="h-3.5 w-3.5" /> Aprobar
                    </Button>
                    <Button size="sm" variant="outline" onClick={() => handleResolve(s.id, 'Rechazada')}>
                      <X className="h-3.5 w-3.5" /> Rechazar
                    </Button>
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </Card>

      {/* Matriz de saldos LCT */}
      <Card className="overflow-hidden">
        <div className="border-b border-slate-200 px-5 py-3.5 dark:border-slate-800">
          <h3 className="text-sm font-bold text-slate-900 dark:text-white">
            Saldos LCT y Plus Vacacional Estimado
          </h3>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50/80 uppercase text-slate-500 dark:bg-slate-900/60">
              <tr>
                <th className="px-4 py-3">Empleado</th>
                <th className="px-4 py-3">Sucursal</th>
                <th className="px-4 py-3">Antigüedad</th>
                <th className="px-4 py-3 text-center">Escala LCT</th>
                <th className="px-4 py-3 text-center">Tomados</th>
                <th className="px-4 py-3 text-center">Saldo</th>
                <th className="px-4 py-3 text-right">Plus Est.</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200/70 dark:divide-slate-800/70">
              {loading
                ? Array.from({ length: 5 }).map((_, i) => (
                    <tr key={i}>
                      <td colSpan={7} className="px-4 py-3">
                        <Skeleton className="h-7 w-full" />
                      </td>
                    </tr>
                  ))
                : saldos.slice(0, 30).map((b) => (
                    <tr key={b.employee_id} className="hover:bg-slate-50/60 dark:hover:bg-slate-900/40">
                      <td className="px-4 py-2.5 font-semibold text-slate-900 dark:text-white">
                        {b.nombre}{' '}
                        <span className="font-mono text-[11px] font-normal text-slate-400">{b.employee_id}</span>
                      </td>
                      <td className="px-4 py-2.5 text-slate-600 dark:text-slate-300">{b.local}</td>
                      <td className="px-4 py-2.5 font-mono text-slate-500">{b.antiguedad_texto}</td>
                      <td className="px-4 py-2.5 text-center font-mono font-bold">{b.dias_lct}d</td>
                      <td className="px-4 py-2.5 text-center font-mono">{b.dias_tomados}d</td>
                      <td className="px-4 py-2.5 text-center">
                        <Badge variant="success">{b.saldo_disponible}d</Badge>
                      </td>
                      <td className="px-4 py-2.5 text-right font-mono font-semibold tabular-nums">
                        {formatARS(b.plus_vacacional_est)}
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
