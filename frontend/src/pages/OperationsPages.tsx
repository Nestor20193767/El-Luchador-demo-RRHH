import React, { useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import { Bell, CheckCircle2, FileCheck2, MessageSquare, TrendingUp } from 'lucide-react';
import { toast } from 'sonner';
import { api } from '../lib/api';
import { formatARS } from '../lib/utils';
import type { AlertItem, AuditEntry, GlobalFilters } from '../types/rrhh';
import { Badge, Button, Card, Skeleton } from '../components/ui/primitives';

export function ProductivityPage({ filters }: { filters: GlobalFilters }) {
  const [items, setItems] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    api
      .getProductivity(filters.local)
      .then((res) => setItems(res.items))
      .finally(() => setLoading(false));
  }, [filters.local]);

  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="space-y-5">
      <div>
        <Badge variant="warning">Preparado para Etapa 2 (POS / Ventas)</Badge>
        <h1 className="mt-2 text-2xl font-extrabold tracking-tight text-slate-900 dark:text-white">
          Productividad Operativa por Empleado
        </h1>
        <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
          Estructura vinculada por <code className="font-mono text-xs">employee_id</code> lista para recibir transacciones reales desde Microsoft Fabric.
        </p>
      </div>

      <Card className="overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50/80 uppercase text-slate-500 dark:bg-slate-900/60">
              <tr>
                <th className="px-4 py-3">Empleado</th>
                <th className="px-4 py-3">Sucursal / Unidad</th>
                <th className="px-4 py-3 text-right">Ops / Turno (Est.)</th>
                <th className="px-4 py-3 text-right">Ticket Prom.</th>
                <th className="px-4 py-3 text-right">Volumen Est.</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200/70 dark:divide-slate-800/70">
              {loading
                ? Array.from({ length: 6 }).map((_, i) => (
                    <tr key={i}>
                      <td colSpan={5} className="px-4 py-3">
                        <Skeleton className="h-7 w-full" />
                      </td>
                    </tr>
                  ))
                : items.slice(0, 25).map((item) => (
                    <tr key={item.employee_id} className="hover:bg-slate-50/60 dark:hover:bg-slate-900/40">
                      <td className="px-4 py-3 font-semibold text-slate-900 dark:text-white">
                        {item.nombre}{' '}
                        <span className="font-mono text-[11px] font-normal text-slate-400">{item.employee_id}</span>
                      </td>
                      <td className="px-4 py-3 text-slate-600 dark:text-slate-300">
                        {item.local} · {item.unidad_negocio}
                      </td>
                      <td className="px-4 py-3 text-right font-mono font-bold">{item.operaciones_turno_est}</td>
                      <td className="px-4 py-3 text-right font-mono">{formatARS(item.ticket_promedio_est)}</td>
                      <td className="px-4 py-3 text-right font-mono font-semibold text-emerald-600 dark:text-emerald-400">
                        {formatARS(item.volumen_estimado_ars)}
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

export function AlertsPage({
  filters,
  onAlertsChanged,
}: {
  filters: GlobalFilters;
  onAlertsChanged: () => void;
}) {
  const [alerts, setAlerts] = useState<AlertItem[]>([]);
  const [loading, setLoading] = useState(true);

  const load = () => {
    setLoading(true);
    api
      .getAlerts(filters.local)
      .then((res) => setAlerts(res.items))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
  }, [filters.local]);

  const handleAction = async (id: string, estado: string, whatsapp: boolean) => {
    await api.resolveAlert(id, { estado, enviar_whatsapp: whatsapp, rol: filters.role });
    toast.success(whatsapp ? 'Notificación WhatsApp enviada (simulación)' : `Alerta marcada como ${estado}`);
    load();
    onAlertsChanged();
  };

  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="space-y-5">
      <div>
        <Badge variant="primary">Motor de Alertas & WhatsApp Business</Badge>
        <h1 className="mt-2 text-2xl font-extrabold tracking-tight text-slate-900 dark:text-white">
          Centro de Alertas Operativas
        </h1>
        <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
          Gestión centralizada de vencimientos, aprobaciones pendientes y notificaciones vía WhatsApp Cloud API.
        </p>
      </div>

      <div className="space-y-3">
        {loading
          ? Array.from({ length: 4 }).map((_, i) => <Skeleton key={i} className="h-24 w-full" />)
          : alerts.map((a) => (
              <Card key={a.id} className="flex flex-wrap items-center justify-between gap-4 p-4">
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge
                      variant={
                        a.prioridad === 'Alta' ? 'danger' : a.prioridad === 'Media' ? 'warning' : 'default'
                      }
                    >
                      {a.prioridad}
                    </Badge>
                    <Badge variant="outline">{a.tipo}</Badge>
                    <span className="text-xs font-semibold text-slate-700 dark:text-slate-200">{a.local}</span>
                    {a.enviada_whatsapp && (
                      <Badge variant="success">WhatsApp enviado</Badge>
                    )}
                  </div>
                  <p className="text-sm text-slate-800 dark:text-slate-100">{a.mensaje}</p>
                </div>
                <div className="flex gap-2">
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => handleAction(a.id, 'En_Proceso', true)}
                  >
                    <MessageSquare className="h-3.5 w-3.5 text-emerald-500" />
                    Enviar WhatsApp
                  </Button>
                  {a.estado !== 'Resuelto' && (
                    <Button size="sm" onClick={() => handleAction(a.id, 'Resuelto', false)}>
                      <CheckCircle2 className="h-3.5 w-3.5" />
                      Resolver
                    </Button>
                  )}
                </div>
              </Card>
            ))}
      </div>
    </motion.div>
  );
}

export function AuditPage() {
  const [entries, setEntries] = useState<AuditEntry[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .getAudit(100)
      .then((res) => setEntries(res.items))
      .finally(() => setLoading(false));
  }, []);

  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="space-y-5">
      <div>
        <Badge variant="primary">Trazabilidad Completa</Badge>
        <h1 className="mt-2 text-2xl font-extrabold tracking-tight text-slate-900 dark:text-white">
          Registro de Auditoría (Audit Log)
        </h1>
        <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
          Cada cambio en legajos, aprobaciones y ejecuciones de Agentes IA queda registrado con usuario, rol y marca temporal.
        </p>
      </div>

      <Card className="overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50/80 uppercase text-slate-500 dark:bg-slate-900/60">
              <tr>
                <th className="px-4 py-3">Fecha / Hora</th>
                <th className="px-4 py-3">Usuario / Rol</th>
                <th className="px-4 py-3">Acción</th>
                <th className="px-4 py-3">Entidad</th>
                <th className="px-4 py-3">Detalle</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200/70 dark:divide-slate-800/70">
              {loading
                ? Array.from({ length: 5 }).map((_, i) => (
                    <tr key={i}>
                      <td colSpan={5} className="px-4 py-3">
                        <Skeleton className="h-7 w-full" />
                      </td>
                    </tr>
                  ))
                : entries.map((e) => (
                    <tr key={e.id}>
                      <td className="px-4 py-2.5 font-mono text-slate-500">{e.timestamp}</td>
                      <td className="px-4 py-2.5">
                        <span className="font-semibold text-slate-900 dark:text-white">{e.usuario}</span>
                        <div className="text-[11px] text-slate-500">{e.rol}</div>
                      </td>
                      <td className="px-4 py-2.5">
                        <Badge variant="outline">{e.accion}</Badge>
                      </td>
                      <td className="px-4 py-2.5 font-mono text-blue-600 dark:text-blue-400">{e.entidad}</td>
                      <td className="px-4 py-2.5 text-slate-600 dark:text-slate-300">{e.detalle}</td>
                    </tr>
                  ))}
            </tbody>
          </table>
        </div>
      </Card>
    </motion.div>
  );
}
