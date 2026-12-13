import React, { useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import { Bell, CheckCircle2, FileCheck2, Mail, MessageSquare, Plus, Send, TrendingUp } from 'lucide-react';
import { toast } from 'sonner';
import { api } from '../lib/api';
import { formatARS } from '../lib/utils';
import type { AlertItem, AuditEntry, Employee, GlobalFilters } from '../types/rrhh';
import { Badge, Button, Card, Input, Select, Skeleton } from '../components/ui/primitives';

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
  employees = [],
  onAlertsChanged,
}: {
  filters: GlobalFilters;
  employees?: Employee[];
  onAlertsChanged: () => void;
}) {
  const [alerts, setAlerts] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [tipoFiltro, setTipoFiltro] = useState('Todas');

  // Form para crear nueva alerta/notificación
  const [nuevoTipo, setNuevoTipo] = useState('Comunicado');
  const [nuevaSucursal, setNuevaSucursal] = useState('Todas');
  const [canal, setCanal] = useState('correo');
  const [destinatarioTipo, setDestinatarioTipo] = useState<'todos' | 'empleado' | 'manual'>('todos');
  const [destinatarioValor, setDestinatarioValor] = useState('');
  const [mensaje, setMensaje] = useState('');
  const [sending, setSending] = useState(false);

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

  const handleCreateCustom = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!mensaje.trim()) return;
    setSending(true);
    try {
      const created = await api.createCustomAlert({
        tipo: nuevoTipo,
        local: nuevaSucursal,
        canal,
        destinatario_tipo: destinatarioTipo,
        destinatario_valor: destinatarioValor,
        mensaje: mensaje.trim(),
        rol: filters.role,
      });
      if (created.enviada_correo) {
        toast.success('Correo real enviado vía Azure Communication Services');
      } else if (canal === 'whatsapp') {
        toast.success('Notificación WhatsApp registrada');
      } else {
        toast.warning(created.email_detalle?.reason || 'Alerta registrada (correo pendiente de configuración ACS)');
      }
      setMensaje('');
      load();
      onAlertsChanged();
    } catch (err: any) {
      toast.error(err.message || 'No se pudo enviar la notificación');
    } finally {
      setSending(false);
    }
  };

  const handleAction = async (id: string, estado: string, whatsapp: boolean) => {
    await api.resolveAlert(id, { estado, enviar_whatsapp: whatsapp, rol: filters.role });
    toast.success(whatsapp ? 'Notificación WhatsApp enviada (simulación)' : `Alerta marcada como ${estado}`);
    load();
    onAlertsChanged();
  };

  const tiposDisponibles = ['Todas', ...Array.from(new Set(alerts.map((a) => a.tipo)))];
  const filtered = tipoFiltro === 'Todas' ? alerts : alerts.filter((a) => a.tipo === tipoFiltro);

  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <Badge variant="primary">Motor de Alertas · Correo & WhatsApp</Badge>
          <h1 className="mt-2 text-2xl font-extrabold tracking-tight text-slate-900 dark:text-white">
            Centro de Alertas Operativas
          </h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            Centraliza notificaciones de vencimientos (Libretas Sanitarias, ART, domicilios), solicitudes y envíos por Correo o WhatsApp.
          </p>
        </div>
        <Button
          size="sm"
          variant="outline"
          onClick={async () => {
            const res = await api.dispatchAlertsDigest();
            if (res.sent) toast.success(`Resumen de ${res.count} alertas enviado a ${res.recipients?.join(', ')}`);
            else toast.warning(res.reason || 'No se pudo enviar el resumen');
          }}
        >
          <Mail className="h-3.5 w-3.5 text-blue-500" /> Enviar Resumen por Correo (YAML)
        </Button>
      </div>

      {/* Crear y enviar nueva notificación */}
      <Card className="p-5">
        <h3 className="mb-3 flex items-center gap-2 text-sm font-bold text-slate-900 dark:text-white">
          <Plus className="h-4 w-4 text-blue-500" /> Crear y Enviar Nueva Notificación / Aviso
        </h3>
        <form onSubmit={handleCreateCustom} className="grid gap-3 md:grid-cols-12">
          <div className="md:col-span-2">
            <label className="mb-1 block text-xs text-slate-500">Tipo</label>
            <Select value={nuevoTipo} onChange={(e) => setNuevoTipo(e.target.value)} className="w-full">
              <option value="Comunicado">Comunicado</option>
              <option value="Solicitud de Feriado">Feriado</option>
              <option value="Cambio de Horario">Horario</option>
              <option value="Anticipo de Sueldo">Anticipo</option>
              <option value="Cobertura">Cobertura</option>
            </Select>
          </div>
          <div className="md:col-span-2">
            <label className="mb-1 block text-xs text-slate-500">Sucursal</label>
            <Select value={nuevaSucursal} onChange={(e) => setNuevaSucursal(e.target.value)} className="w-full">
              <option value="Todas">Todas</option>
              <option value="Entrada">Entrada</option>
              <option value="Ruta 26">Ruta 26</option>
              <option value="Colectora">Colectora</option>
              <option value="Savio">Savio</option>
            </Select>
          </div>
          <div className="md:col-span-2">
            <label className="mb-1 block text-xs text-slate-500">Canal de envío</label>
            <Select value={canal} onChange={(e) => setCanal(e.target.value)} className="w-full">
              <option value="correo">Solo Correo</option>
              <option value="whatsapp">Solo WhatsApp</option>
              <option value="ambos">Correo + WhatsApp</option>
            </Select>
          </div>
          <div className="md:col-span-2">
            <label className="mb-1 block text-xs text-slate-500">Destinatario</label>
            <Select
              value={destinatarioTipo}
              onChange={(e) => {
                setDestinatarioTipo(e.target.value as any);
                setDestinatarioValor('');
              }}
              className="w-full"
            >
              <option value="todos">Todos (YAML)</option>
              <option value="empleado">Empleado específico</option>
              <option value="manual">Correo / Nro. manual</option>
            </Select>
          </div>
          {destinatarioTipo === 'empleado' && (
            <div className="md:col-span-4">
              <label className="mb-1 block text-xs text-slate-500">Seleccionar empleado</label>
              <Select
                value={destinatarioValor}
                onChange={(e) => setDestinatarioValor(e.target.value)}
                className="w-full"
                required
              >
                <option value="">Elegir trabajador...</option>
                {employees.map((emp) => (
                  <option key={emp.id} value={emp.id}>
                    {emp.id} · {emp.nombre} ({emp.local})
                  </option>
                ))}
              </Select>
            </div>
          )}
          {destinatarioTipo === 'manual' && (
            <div className="md:col-span-4">
              <label className="mb-1 block text-xs text-slate-500">Correo o número de WhatsApp</label>
              <Input
                value={destinatarioValor}
                onChange={(e) => setDestinatarioValor(e.target.value)}
                placeholder="Ej. correo@ejemplo.com o +54 9 11..."
                required
              />
            </div>
          )}
          <div className={destinatarioTipo === 'todos' ? 'md:col-span-4' : 'md:col-span-10'}>
            <label className="mb-1 block text-xs text-slate-500">Mensaje</label>
            <Input
              value={mensaje}
              onChange={(e) => setMensaje(e.target.value)}
              placeholder="Ej. Recordatorio: confirmar turnos del feriado..."
              required
            />
          </div>
          <div className="flex items-end md:col-span-2">
            <Button type="submit" className="w-full" disabled={sending}>
              <Send className="h-3.5 w-3.5" /> {sending ? '...' : 'Enviar'}
            </Button>
          </div>
        </form>
      </Card>

      {/* Filtros por tipo */}
      <div className="flex flex-wrap gap-2">
        {tiposDisponibles.map((t) => (
          <button
            key={t}
            type="button"
            onClick={() => setTipoFiltro(t)}
            className={`rounded-full px-3 py-1 text-xs font-semibold transition-colors cursor-pointer ${
              tipoFiltro === t
                ? 'bg-blue-600 text-white'
                : 'border border-slate-200 bg-white text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-300'
            }`}
          >
            {t}
          </button>
        ))}
      </div>

      <div className="space-y-3">
        {loading
          ? Array.from({ length: 4 }).map((_, i) => <Skeleton key={i} className="h-24 w-full" />)
          : filtered.map((a) => (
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
                    <Badge variant="primary">{a.tipo}</Badge>
                    <span className="text-xs font-semibold text-slate-700 dark:text-slate-200">{a.local}</span>
                    {a.enviada_correo && (
                      <Badge variant="outline">
                        <Mail className="h-3 w-3 text-blue-500" /> Correo
                      </Badge>
                    )}
                    {a.enviada_whatsapp && <Badge variant="success">WhatsApp enviado</Badge>}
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
