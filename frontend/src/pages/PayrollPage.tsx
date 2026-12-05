import React, { useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import { AlertTriangle, Check, CreditCard, Plus } from 'lucide-react';
import { toast } from 'sonner';
import { api } from '../lib/api';
import { formatARS, formatDateAR } from '../lib/utils';
import type { AdvanceItem, Employee, GlobalFilters } from '../types/rrhh';
import { Badge, Button, Card, Input, Select } from '../components/ui/primitives';

export function PayrollPage({
  filters,
  employees,
}: {
  filters: GlobalFilters;
  employees: Employee[];
}) {
  const [advances, setAdvances] = useState<AdvanceItem[]>([]);
  const [empId, setEmpId] = useState('');
  const [monto, setMonto] = useState('150000');
  const [fechaPago, setFechaPago] = useState(() => new Date().toISOString().slice(0, 10));
  const [motivo, setMotivo] = useState('');

  const load = () => {
    api.getAdvances(filters.local).then((res) => setAdvances(res.items));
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
      const created = await api.createAdvance({
        employee_id: empId,
        monto: Number(monto),
        fecha_pago_prevista: fechaPago,
        motivo,
        rol: filters.role,
      });
      if (created.supera_tope_30) {
        toast.warning(`Anticipo creado (${created.porcentaje_sueldo}% del sueldo): supera el tope sugerido del 30%.`);
      } else {
        toast.success('Solicitud de anticipo registrada');
      }
      setMotivo('');
      load();
    } catch (err: any) {
      toast.error(err.message || 'Error al registrar anticipo');
    }
  };

  const handleStatus = async (id: string, estado: string) => {
    try {
      await api.resolveAdvance(id, { estado, rol: filters.role });
      toast.success(`Anticipo ${id} actualizado a ${estado}`);
      load();
    } catch (err: any) {
      toast.error(err.message || 'No se pudo actualizar');
    }
  };

  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="space-y-6">
      <div>
        <Badge variant="primary">Gestión Salarial & Tesorería</Badge>
        <h1 className="mt-2 text-2xl font-extrabold tracking-tight text-slate-900 dark:text-white">
          Remuneraciones, Anticipos & Costo Laboral
        </h1>
        <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
          Control de anticipos con validación automática de tope del 30%, saldos pendientes y provisión de SAC.
        </p>
      </div>

      <Card className="p-5">
        <h3 className="mb-3 flex items-center gap-2 text-sm font-bold text-slate-900 dark:text-white">
          <Plus className="h-4 w-4 text-blue-500" /> Solicitar Anticipo de Sueldo
        </h3>
        <form onSubmit={handleCreate} className="grid gap-3 md:grid-cols-5">
          <div className="md:col-span-2">
            <label className="mb-1 block text-xs text-slate-500">Empleado</label>
            <Select value={empId} onChange={(e) => setEmpId(e.target.value)} className="w-full">
              {employees.map((e) => (
                <option key={e.id} value={e.id}>
                  {e.id} · {e.nombre} ({formatARS(e.mensual_ars)})
                </option>
              ))}
            </Select>
          </div>
          <div>
            <label className="mb-1 block text-xs text-slate-500">Monto (ARS)</label>
            <Input type="number" min={1000} step={1000} value={monto} onChange={(e) => setMonto(e.target.value)} required />
          </div>
          <div>
            <label className="mb-1 block text-xs text-slate-500">Fecha Pago Prevista</label>
            <Input type="date" value={fechaPago} onChange={(e) => setFechaPago(e.target.value)} required />
          </div>
          <div className="flex items-end">
            <Button type="submit" className="w-full">
              Registrar
            </Button>
          </div>
        </form>
      </Card>

      <Card className="p-5">
        <h3 className="mb-3 text-sm font-bold text-slate-900 dark:text-white">
          Anticipos en Gestión ({advances.length})
        </h3>
        {advances.length === 0 ? (
          <div className="flex items-center gap-2 rounded-xl border border-dashed border-slate-200 p-6 text-sm text-slate-500 dark:border-slate-800">
            <CreditCard className="h-4 w-4" /> Sin anticipos registrados aún.
          </div>
        ) : (
          <div className="space-y-2.5">
            {advances.map((a) => (
              <div
                key={a.id}
                className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200/80 p-3.5 dark:border-slate-800"
              >
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-xs font-bold text-blue-600 dark:text-blue-400">{a.id}</span>
                    <span className="font-semibold text-slate-900 dark:text-white">{a.nombre}</span>
                    <span className="font-mono text-sm font-bold tabular-nums">{formatARS(a.monto)}</span>
                    <Badge variant={a.estado === 'Pagado' || a.estado === 'Aprobado' ? 'success' : 'warning'}>
                      {a.estado}
                    </Badge>
                    {a.supera_tope_30 && (
                      <Badge variant="danger">
                        <AlertTriangle className="h-3 w-3" /> {a.porcentaje_sueldo}% (&gt;30%)
                      </Badge>
                    )}
                  </div>
                  <div className="mt-1 text-xs text-slate-500">
                    {a.local} · Pago previsto: {formatDateAR(a.fecha_pago_prevista)} · Saldo pendiente:{' '}
                    <span className="font-mono">{formatARS(a.saldo_pendiente)}</span>
                  </div>
                </div>
                <div className="flex gap-2">
                  {a.estado === 'Solicitado' && (
                    <Button size="sm" onClick={() => handleStatus(a.id, 'Aprobado')}>
                      <Check className="h-3.5 w-3.5" /> Aprobar
                    </Button>
                  )}
                  {a.estado === 'Aprobado' && (
                    <Button size="sm" variant="secondary" onClick={() => handleStatus(a.id, 'Pagado')}>
                      Marcar Pagado
                    </Button>
                  )}
                  {a.estado === 'Pagado' && (
                    <Button size="sm" variant="outline" onClick={() => handleStatus(a.id, 'Descontado')}>
                      Marcar Descontado
                    </Button>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>
    </motion.div>
  );
}
