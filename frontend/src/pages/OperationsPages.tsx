import React, { useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import { Bell, CheckCircle2, FileCheck2, Mail, MessageSquare, Plus, Send, TrendingUp } from 'lucide-react';
import { toast } from 'sonner';
import { api } from '../lib/api';
import { formatARS } from '../lib/utils';
import type { AlertItem, AuditEntry, Employee, GlobalFilters } from '../types/rrhh';
import { Badge, Button, Card, Input, Select, Skeleton } from '../components/ui/primitives';

export function ProductivityPage({ filters }: { filters: GlobalFilters }) {
  const [summary, setSummary] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    api
      .getProductivitySummary(filters)
      .then(setSummary)
      .catch(() => setSummary(null))
      .finally(() => setLoading(false));
  }, [filters.razon_social, filters.local]);

  const macro = summary?.macro || {};

  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="space-y-6">
      <div>
        <Badge variant="primary">Productividad Laboral & POS</Badge>
        <h1 className="mt-2 text-2xl font-extrabold tracking-tight text-slate-900 dark:text-white">
          Centro de Productividad · Macro, Micro y Caja (POS)
        </h1>
        <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
          Análisis económico real de horas extra (LCT Art. 201) y horas perdidas por ausentismo, junto al módulo de KPIs de cajeros listo para conectar con Caja.
        </p>
      </div>

      {/* KPIs Macro de Productividad */}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Card className="p-4">
          <div className="text-xs font-medium text-slate-500">Gasto en Horas Extra (ARS)</div>
          <div className="mt-1 text-2xl font-extrabold text-blue-600 dark:text-blue-400">
            {loading ? '—' : formatARS(macro.costo_horas_extra_total_ars || 0)}
          </div>
          <div className="mt-1 text-[11px] text-slate-500">
            {macro.horas_extra_aprobadas || 0} h aprobadas · {macro.pct_horas_extra_sobre_masa || 0}% de masa salarial
          </div>
        </Card>
        <Card className="p-4">
          <div className="text-xs font-medium text-slate-500">Pérdida por Ausentismo (ARS)</div>
          <div className="mt-1 text-2xl font-extrabold text-rose-600 dark:text-rose-400">
            {loading ? '—' : formatARS(macro.costo_ausentismo_total_ars || 0)}
          </div>
          <div className="mt-1 text-[11px] text-slate-500">
            {macro.horas_ausentismo_total || 0} h perdidas · {macro.pct_ausentismo_sobre_masa || 0}% de masa salarial
          </div>
        </Card>
        <Card className="p-4">
          <div className="text-xs font-medium text-slate-500">Impacto Económico Combinado</div>
          <div className="mt-1 text-2xl font-extrabold text-slate-900 dark:text-white">
            {loading ? '—' : formatARS(macro.impacto_combinado_ars || 0)}
          </div>
          <div className="mt-1 text-[11px] text-slate-500">
            Equivalente a {macro.semanas_perdidas_eq || 0} semanas-persona (48h)
          </div>
        </Card>
        <Card className="p-4">
          <div className="text-xs font-medium text-slate-500">Ratio Horas Extra / Ausencias</div>
          <div className="mt-1 text-2xl font-extrabold text-amber-600 dark:text-amber-400">
            {loading ? '—' : `${macro.ratio_horas_extra_vs_ausencias || 0}×`}
          </div>
          <div className="mt-1 text-[11px] text-slate-500">
            Costo prom. hora extra: {formatARS(macro.costo_promedio_hora_extra_ars || 0)}/h
          </div>
        </Card>
      </div>

      {/* Desglose Micro por Sucursal */}
      <Card className="overflow-hidden">
        <div className="border-b border-slate-200 px-5 py-3.5 dark:border-slate-800">
          <h2 className="text-sm font-bold text-slate-900 dark:text-white">
            Impacto por Sucursal y Razón Social
          </h2>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50/80 uppercase text-slate-500 dark:bg-slate-900/60">
              <tr>
                <th className="px-4 py-2.5">Sucursal</th>
                <th className="px-4 py-2.5">Razón Social</th>
                <th className="px-4 py-2.5 text-right">Horas Ausentismo</th>
                <th className="px-4 py-2.5 text-right">Pérdida Ausentismo</th>
                <th className="px-4 py-2.5 text-right">Horas Extra</th>
                <th className="px-4 py-2.5 text-right">Costo Horas Extra</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200/70 dark:divide-slate-800/70">
              {loading ? (
                <tr>
                  <td colSpan={6} className="p-4">
                    <Skeleton className="h-20 w-full" />
                  </td>
                </tr>
              ) : (
                (summary?.por_sucursal || []).map((b: any) => (
                  <tr key={b.local} className="hover:bg-slate-50/60 dark:hover:bg-slate-900/40">
                    <td className="px-4 py-2.5 font-semibold text-slate-900 dark:text-white">{b.local}</td>
                    <td className="px-4 py-2.5 text-slate-500">{b.razon_social}</td>
                    <td className="px-4 py-2.5 text-right">{b.horas_ausentismo} h</td>
                    <td className="px-4 py-2.5 text-right font-semibold text-rose-600 dark:text-rose-400">
                      {formatARS(b.costo_ausentismo_ars)}
                    </td>
                    <td className="px-4 py-2.5 text-right">{b.horas_extra} h</td>
                    <td className="px-4 py-2.5 text-right font-semibold text-blue-600 dark:text-blue-400">
                      {formatARS(b.costo_horas_extra_ars)}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </Card>

      {/* Desglose Micro por Trabajador */}
      <Card className="overflow-hidden">
        <div className="border-b border-slate-200 px-5 py-3.5 dark:border-slate-800">
          <h2 className="text-sm font-bold text-slate-900 dark:text-white">
            Detalle Micro por Trabajador (Horas Perdidas vs Horas Extra)
          </h2>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50/80 uppercase text-slate-500 dark:bg-slate-900/60">
              <tr>
                <th className="px-4 py-2.5">Trabajador</th>
                <th className="px-4 py-2.5">Sucursal / Unidad</th>
                <th className="px-4 py-2.5 text-right">Valor Hora</th>
                <th className="px-4 py-2.5 text-right">Ausentismo (h / ARS)</th>
                <th className="px-4 py-2.5 text-right">Horas Extra (h / ARS)</th>
                <th className="px-4 py-2.5 text-right">Impacto Total</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200/70 dark:divide-slate-800/70">
              {(summary?.por_trabajador || []).map((t: any) => (
                <tr key={t.employee_id} className="hover:bg-slate-50/60 dark:hover:bg-slate-900/40">
                  <td className="px-4 py-2.5 font-semibold text-slate-900 dark:text-white">
                    {t.nombre}
                  </td>
                  <td className="px-4 py-2.5 text-slate-500">
                    {t.local} · {t.unidad_negocio}
                  </td>
                  <td className="px-4 py-2.5 text-right font-mono">{formatARS(t.valor_hora_ars)}</td>
                  <td className="px-4 py-2.5 text-right text-rose-600 dark:text-rose-400">
                    {t.horas_ausentismo}h · {formatARS(t.costo_ausentismo_ars)}
                  </td>
                  <td className="px-4 py-2.5 text-right text-blue-600 dark:text-blue-400">
                    {t.horas_extra}h · {formatARS(t.costo_horas_extra_ars)}
                  </td>
                  <td className="px-4 py-2.5 text-right font-bold text-slate-900 dark:text-white">
                    {formatARS(t.impacto_total_ars)}
                  </td>
                </tr>
              ))}
              {!loading && (summary?.por_trabajador || []).length === 0 && (
                <tr>
                  <td colSpan={6} className="px-4 py-6 text-center text-slate-500">
                    Sin movimientos registrados para este filtro.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </Card>

      {/* Apartado POS: KPIs de Cajeros & Conexión con Caja (sin datos ficticios) */}
      <Card className="border-dashed border-amber-500/40 bg-amber-500/[0.03] p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <Badge variant="warning">Pendiente de conexión con Caja (POS)</Badge>
            <h2 className="mt-2 text-base font-bold text-slate-900 dark:text-white">
              KPIs de Cajeros y Ventas por Caja
            </h2>
            <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
              Estructura preparada sin datos ficticios. Se habilitará automáticamente al conectar el sistema de Caja y definir los indicadores finales con Cecilia y Eduardo.
            </p>
          </div>
          <TrendingUp className="h-5 w-5 text-amber-500" />
        </div>

        <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
          {[
            { label: 'Ventas por Cajero', desc: 'Facturación total por turno' },
            { label: 'Tickets Emitidos', desc: 'Cantidad de operaciones' },
            { label: 'Ticket Promedio', desc: 'ARS promedio por cliente' },
            { label: 'Venta / Hora Trabajada', desc: 'Productividad real por hora' },
            { label: 'Diferencia de Arqueo', desc: 'Sobrante / faltante de caja' },
          ].map((k) => (
            <div
              key={k.label}
              className="rounded-xl border border-slate-200/80 bg-white/70 p-3 dark:border-slate-800 dark:bg-slate-900/50"
            >
              <div className="text-xs font-semibold text-slate-700 dark:text-slate-200">{k.label}</div>
              <div className="mt-1 text-lg font-extrabold text-slate-400">—</div>
              <div className="text-[11px] text-slate-500">{k.desc}</div>
            </div>
          ))}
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
            Centraliza notificaciones de vencimientos (Documentación, habilitaciones, ART, domicilios), solicitudes y envíos por Correo o WhatsApp.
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
                    {a.solo_local && <Badge variant="outline">Solo local</Badge>}
                  </div>
                  <p className="text-sm text-slate-800 dark:text-slate-100">{a.mensaje}</p>
                </div>
                <div className="flex gap-2">
                  <Button
                    size="sm"
                    variant="outline"
                    disabled={a.solo_local}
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
  const [entries, setEntries] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .getAudit(100)
      .then((res) => setEntries(res.items || []))
      .finally(() => setLoading(false));
  }, []);

  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="space-y-5">
      <div>
        <Badge variant="primary">Historial de Actividad</Badge>
        <h1 className="mt-2 text-2xl font-extrabold tracking-tight text-slate-900 dark:text-white">
          Auditoría de Actividad de Usuarios
        </h1>
        <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
          Registro guardado en base de datos SQL con la fecha y hora exacta de quién ingresó y qué acciones relevantes realizó en la plataforma.
        </p>
      </div>

      <Card className="overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50/80 uppercase text-slate-500 dark:bg-slate-900/60">
              <tr>
                <th className="px-4 py-3">Fecha y Hora</th>
                <th className="px-4 py-3">Usuario</th>
                <th className="px-4 py-3">Sección</th>
                <th className="px-4 py-3">Actividad Realizada</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200/70 dark:divide-slate-800/70">
              {loading
                ? Array.from({ length: 5 }).map((_, i) => (
                    <tr key={i}>
                      <td colSpan={4} className="px-4 py-3">
                        <Skeleton className="h-7 w-full" />
                      </td>
                    </tr>
                  ))
                : entries.map((e, idx) => {
                    const tsRaw = String(e.timestamp || '');
                    const isoMatch = tsRaw.match(/^(\d{4})-(\d{2})-(\d{2})\s+(.*)$/);
                    const tsFormatted = isoMatch
                      ? `${isoMatch[3]}/${isoMatch[2]}/${isoMatch[1]} ${isoMatch[4]}`
                      : tsRaw;
                    const userRaw = String(e.usuario || '');
                    const userMatch = userRaw.match(/^(.+?)\s*\(([^)]+@[^)]+)\)$/);
                    const userName = userMatch ? userMatch[1].trim() : userRaw;
                    const userEmail = userMatch ? userMatch[2].trim() : '';
                    return (
                      <tr key={e.id || idx} className="hover:bg-slate-50/60 dark:hover:bg-slate-900/40">
                        <td className="px-4 py-2.5 font-mono text-slate-500 whitespace-nowrap">{tsFormatted}</td>
                        <td className="px-4 py-2.5">
                          <div className="font-semibold text-slate-900 dark:text-white">{userName}</div>
                          {userEmail && <div className="text-[11px] text-slate-500">{userEmail}</div>}
                        </td>
                        <td className="px-4 py-2.5">
                          <Badge variant="outline">{e.modulo || 'Plataforma RRHH'}</Badge>
                        </td>
                        <td className="px-4 py-2.5 text-slate-700 dark:text-slate-300">
                          <span className="font-medium">{e.accion}</span>
                          {e.detalle ? ` — ${e.detalle}` : ''}
                        </td>
                      </tr>
                    );
                  })}
              {!loading && entries.length === 0 && (
                <tr>
                  <td colSpan={4} className="px-4 py-6 text-center text-slate-500">
                    Aún no hay actividades registradas.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </Card>
    </motion.div>
  );
}
