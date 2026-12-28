import React, { useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import { AlertTriangle, ArrowRight, Check, CreditCard } from 'lucide-react';
import { toast } from 'sonner';
import { api } from '../lib/api';
import { SPRING_TAB } from '../lib/motion';
import { formatARS, formatDateAR } from '../lib/utils';
import type { AdvanceItem, GlobalFilters, ModuleId } from '../types/rrhh';
import { Badge, Button, Card } from '../components/ui/primitives';
import { LaborProvisionsPanel } from '../components/LaborProvisionsPanel';
import { SacBudgetPanel } from '../components/SacBudgetPanel';
import { ProvisionTrackingPanel } from '../components/ProvisionTrackingPanel';

export function PayrollPage({
  filters,
  onNavigate,
}: {
  filters: GlobalFilters;
  onNavigate: (m: ModuleId) => void;
}) {
  const [view,setView]=useState<'costos'|'seguimiento'|'sac'>('costos');
  const [advances, setAdvances] = useState<AdvanceItem[]>([]);

  const load = () => {
    api.getAdvances(filters.local).then((res) => setAdvances(res.items));
  };

  useEffect(() => {
    load();
  }, [filters.local]);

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
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <Badge variant="primary">Gestión Salarial & Tesorería</Badge>
          <h1 className="mt-2 text-2xl font-extrabold tracking-tight text-slate-900 dark:text-white">
            Costos laborales, provisiones y anticipos
          </h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            Proyección del costo por trabajador y sucursal. También puedes gestionar los anticipos aprobados.
          </p>
        </div>
        <Button size="sm" onClick={() => onNavigate('requests')}>
          Ir a Solicitudes <ArrowRight className="h-3.5 w-3.5" />
        </Button>
      </div>

      <div className="inline-flex flex-wrap gap-1 rounded-xl border border-slate-200 bg-slate-100/80 p-1 dark:border-slate-800 dark:bg-slate-900/70">
        {([
          { id: 'costos', label: 'Costos y provisiones' },
          { id: 'sac', label: 'Aguinaldo (SAC)' },
          { id: 'seguimiento', label: 'Seguimiento de ahorro' },
        ] as const).map((t) => {
          const active = view === t.id;
          return (
            <button
              key={t.id}
              type="button"
              aria-pressed={active}
              onClick={() => setView(t.id)}
              className={`relative rounded-lg px-3.5 py-1.5 text-xs font-semibold transition-colors cursor-pointer ${
                active ? 'text-white' : 'text-slate-600 hover:text-slate-900 dark:text-slate-300 dark:hover:text-white'
              }`}
            >
              {active && (
                <motion.span
                  layoutId="payroll-tab-pill"
                  transition={SPRING_TAB}
                  className="absolute inset-0 rounded-lg bg-blue-600 shadow-xs"
                />
              )}
              <span className="relative z-10">{t.label}</span>
            </button>
          );
        })}
      </div>
      {view==='sac'?<SacBudgetPanel filters={filters}/>:view==='seguimiento'?<ProvisionTrackingPanel filters={filters}/>:<>
      <LaborProvisionsPanel filters={filters} />

      <Card className="p-5">
        <h3 className="mb-3 text-sm font-bold text-slate-900 dark:text-white">
          Anticipos en Gestión ({advances.length})
        </h3>
        {advances.length === 0 ? (
          <div className="flex items-center gap-2 rounded-xl border border-dashed border-slate-200 p-6 text-sm text-slate-500 dark:border-slate-800">
            <CreditCard className="h-4 w-4" /> Sin anticipos aprobados aún. Cuando apruebes un Anticipo de Sueldo en Solicitudes aparecerá aquí para marcarlo como Pagado o Descontado.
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
                    <Badge
                      variant={
                        a.estado === 'Pagado' || a.estado === 'Aprobado' || a.estado === 'Descontado'
                          ? 'success'
                          : a.estado === 'Rechazado'
                          ? 'danger'
                          : 'warning'
                      }
                    >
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
      </>}
    </motion.div>
  );
}
