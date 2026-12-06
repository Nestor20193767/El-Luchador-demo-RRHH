import React, { useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import {
  AlertTriangle,
  Check,
  CheckCircle2,
  Copy,
  ExternalLink,
  Inbox,
  Mail,
  MessageSquareOff,
  Users,
  X,
} from 'lucide-react';
import { toast } from 'sonner';
import { api } from '../lib/api';
import { formatDateAR } from '../lib/utils';
import type { GlobalFilters } from '../types/rrhh';
import { Badge, Button, Card, Skeleton } from '../components/ui/primitives';

export function RequestsInboxPage({
  filters,
  onCountChanged,
}: {
  filters: GlobalFilters;
  onCountChanged?: () => void;
}) {
  const [items, setItems] = useState<any[]>([]);
  const [config, setConfig] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  const load = () => {
    setLoading(true);
    Promise.all([api.getRequests(filters.local), api.getRequestsConfig()])
      .then(([reqRes, cfg]) => {
        setItems(reqRes.items || []);
        setConfig(cfg);
      })
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
  }, [filters.local]);

  const publicUrl = `${window.location.origin}/solicitar`;

  const handleCopy = () => {
    navigator.clipboard.writeText(publicUrl);
    toast.success('Enlace /solicitar copiado para compartir con empleados');
  };

  const handleResolve = async (id: string, estado: 'Aprobada' | 'Rechazada') => {
    try {
      await api.resolveRequest(id, { estado, rol: filters.role });
      toast.success(
        estado === 'Aprobada'
          ? `Solicitud ${id} aprobada y reflejada en Turnos & Feriados`
          : `Solicitud ${id} rechazada`
      );
      load();
      onCountChanged?.();
    } catch (err: any) {
      toast.error(err.message || 'No se pudo resolver la solicitud');
    }
  };

  const emails = config?.notifications?.email?.recipients || ['nestor.allende@outlook.com'];
  const whatsappEnabled = config?.notifications?.whatsapp?.enabled || false;

  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <Badge variant="primary">Bandeja de Aprobación & Job</Badge>
          <h1 className="mt-2 text-2xl font-extrabold tracking-tight text-slate-900 dark:text-white">
            Solicitudes de Personal (Feriados y Horarios)
          </h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            Revisa el resumen ejecutivo de cobertura y quiénes más trabajan ese día antes de aceptar o rechazar.
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <Button variant="outline" size="sm" onClick={handleCopy}>
            <Copy className="h-3.5 w-3.5" /> Copiar link /solicitar
          </Button>
          <a href="/solicitar" target="_blank" rel="noreferrer">
            <Button size="sm">
              <ExternalLink className="h-3.5 w-3.5" /> Abrir Formulario
            </Button>
          </a>
        </div>
      </div>

      {/* Config YAML activa */}
      <Card className="flex flex-wrap items-center justify-between gap-3 p-4">
        <div className="flex flex-wrap items-center gap-3 text-xs">
          <span className="inline-flex items-center gap-1.5 font-semibold text-slate-700 dark:text-slate-200">
            <Mail className="h-4 w-4 text-blue-500" />
            Correo de notificaciones (YAML):
          </span>
          <span className="font-mono text-blue-600 dark:text-blue-400">{emails.join(', ')}</span>
        </div>
        <div className="flex items-center gap-2 text-xs">
          <Badge variant={whatsappEnabled ? 'success' : 'default'}>
            <MessageSquareOff className="h-3 w-3" />
            WhatsApp: {whatsappEnabled ? 'Activo' : 'Inactivo (solo correo)'}
          </Badge>
          <Badge variant="outline">SLA Job: {config?.job?.sla_hours_warning ?? 24}h</Badge>
        </div>
      </Card>

      {/* Lista de solicitudes */}
      {loading ? (
        <div className="space-y-3">
          {Array.from({ length: 3 }).map((_, i) => (
            <Skeleton key={i} className="h-36 w-full" />
          ))}
        </div>
      ) : items.length === 0 ? (
        <Card className="flex flex-col items-center justify-center p-10 text-center">
          <Inbox className="h-8 w-8 text-slate-400" />
          <div className="mt-2 text-sm font-bold text-slate-900 dark:text-white">
            Aún no hay solicitudes recibidas
          </div>
          <p className="mt-1 max-w-md text-xs text-slate-500">
            Comparte el enlace <span className="font-mono text-blue-500">/solicitar</span> con los empleados o haz clic en &ldquo;Abrir Formulario&rdquo; arriba para enviar una prueba (puedes usar el código <span className="font-mono">S1-E01</span>).
          </p>
        </Card>
      ) : (
        <div className="space-y-4">
          {items.map((req) => {
            const a = req.analisis;
            return (
              <Card key={req.id} className="p-5 space-y-4">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-xs font-bold text-blue-600 dark:text-blue-400">
                        {req.id}
                      </span>
                      <span className="text-base font-bold text-slate-900 dark:text-white">
                        {req.nombre}
                      </span>
                      <Badge variant="outline">{req.tipo}</Badge>
                      <Badge
                        variant={
                          req.estado === 'Aprobada'
                            ? 'success'
                            : req.estado === 'Rechazada'
                            ? 'danger'
                            : 'warning'
                        }
                      >
                        {req.estado}
                      </Badge>
                    </div>
                    <div className="mt-1 text-xs text-slate-500">
                      {req.local} · {req.unidad_negocio} ({req.rol}) · Fecha solicitada:{' '}
                      <span className="font-semibold text-slate-800 dark:text-slate-200">
                        {a.dia_semana} {formatDateAR(req.fecha)}
                      </span>
                      {req.horario_solicitado && ` · Horario: ${req.horario_solicitado}`}
                      {req.monto_solicitado && ` · Monto: $ ${Number(req.monto_solicitado).toLocaleString('es-AR')}`}
                    </div>
                    {req.motivo && (
                      <p className="mt-1.5 text-xs italic text-slate-600 dark:text-slate-300">
                        &ldquo;{req.motivo}&rdquo;
                      </p>
                    )}
                  </div>

                  {req.estado === 'Pendiente' && (
                    <div className="flex gap-2">
                      <Button size="sm" onClick={() => handleResolve(req.id, 'Aprobada')}>
                        <Check className="h-3.5 w-3.5" /> Aceptar
                      </Button>
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => handleResolve(req.id, 'Rechazada')}
                      >
                        <X className="h-3.5 w-3.5" /> Rechazar
                      </Button>
                    </div>
                  )}
                </div>

                {/* Resumen Ejecutivo */}
                <div
                  className={`flex items-start gap-2.5 rounded-xl border p-3.5 text-xs ${
                    a.riesgo_cobertura
                      ? 'border-rose-500/30 bg-rose-500/10 text-rose-700 dark:text-rose-300'
                      : 'border-emerald-500/30 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300'
                  }`}
                >
                  {a.riesgo_cobertura ? (
                    <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
                  ) : (
                    <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />
                  )}
                  <div>
                    <div className="font-bold uppercase tracking-wider text-[11px]">
                      Resumen Ejecutivo · {a.recomendacion}
                    </div>
                    <p className="mt-0.5">{a.resumen_ejecutivo}</p>
                  </div>
                </div>

                {/* Compañeros ese día (solo para turnos/feriados/vacaciones) */}
                {req.tipo !== 'Anticipo de Sueldo' && (
                <div>
                  <div className="mb-1.5 flex items-center gap-1.5 text-xs font-semibold text-slate-600 dark:text-slate-300">
                    <Users className="h-3.5 w-3.5 text-blue-500" />
                    Quiénes más están ese día en {req.local} ({a.companeros_dia.length}):
                  </div>
                  {a.companeros_dia.length === 0 ? (
                    <div className="text-xs text-slate-500">
                      No hay otros trabajadores asignados ese día en esta sucursal.
                    </div>
                  ) : (
                    <div className="flex flex-wrap gap-1.5">
                      {a.companeros_dia.map((c: any) => (
                        <span
                          key={c.employee_id}
                          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 text-[11px] dark:border-slate-700 dark:bg-slate-800/70"
                        >
                          <span className="font-semibold text-slate-800 dark:text-slate-100">
                            {c.nombre}
                          </span>
                          <span className="text-slate-400">·</span>
                          <span className="text-blue-600 dark:text-blue-400">{c.rol}</span>
                          <span className="font-mono text-[10px] text-slate-500">({c.unidad_negocio})</span>
                        </span>
                      ))}
                    </div>
                  )}
                </div>
                )}
              </Card>
            );
          })}
        </div>
      )}
    </motion.div>
  );
}
