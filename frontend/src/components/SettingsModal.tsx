import React, { useEffect, useState } from 'react';
import {
  Building2,
  CalendarClock,
  CheckCircle2,
  Database,
  Eye,
  EyeOff,
  HelpCircle,
  LogOut,
  Mail,
  MessageCircle,
  Moon,
  Plus,
  Send,
  Shield,
  Sliders,
  Sun,
  Trash2,
  User,
  Wallet,
} from 'lucide-react';
import { toast } from 'sonner';
import { api } from '../lib/api';
import type { GlobalFilters, ModuleId } from '../types/rrhh';
import { Badge, Button, Drawer, Input, Select } from './ui/primitives';

type SettingsTab = 'cuenta' | 'correos' | 'envio' | 'mp_reminder' | 'sucursales' | 'parametros' | 'calidad';

export function SettingsModal({
  open,
  onClose,
  filters,
  onFiltersChange,
  darkMode,
  onToggleTheme,
  anonymize,
  onToggleAnonymize,
  currentUser,
  currentUserName,
  onNavigate,
  onSettingsChanged,
  onStartTour,
}: {
  open: boolean;
  onClose: () => void;
  filters: GlobalFilters;
  onFiltersChange: (next: GlobalFilters) => void;
  darkMode: boolean;
  onToggleTheme: () => void;
  anonymize?: boolean;
  onToggleAnonymize?: () => void;
  currentUser: string;
  currentUserName: string;
  onNavigate: (m: ModuleId) => void;
  onSettingsChanged?: () => void;
  onStartTour?: () => void;
}) {
  const [tab, setTab] = useState<SettingsTab>('cuenta');
  const [loggingOut, setLoggingOut] = useState(false);
  const auditUserLabel =
    currentUserName && currentUser
      ? `${currentUserName} (${currentUser})`
      : currentUserName || currentUser || 'Administrador';

  // Correos admin
  const [adminEmails, setAdminEmails] = useState<string[]>([]);
  const [newEmail, setNewEmail] = useState('');
  const [savingEmails, setSavingEmails] = useState(false);
  const [testingEmail, setTestingEmail] = useState(false);

  // Envío automático semanal
  const [schedCfg, setSchedCfg] = useState({
    enabled: false,
    test_mode: false,
    day_of_week: 'sunday',
    hour_ar: '16:00',
    format: 'xlsx',
    channels: { email: false, whatsapp: false },
  });
  const [savingSched, setSavingSched] = useState(false);
  const [dispatchingSched, setDispatchingSched] = useState(false);
  const [lastDispatchLinks, setLastDispatchLinks] = useState<any[]>([]);
  const [consolidatedUrl, setConsolidatedUrl] = useState<string | null>(null);

  // Reglas por sucursal
  const [branchRules, setBranchRules] = useState<Record<string, any>>({});
  const [savingBranches, setSavingBranches] = useState(false);

  // Parámetros laborales
  const [laborParams, setLaborParams] = useState({
    horas_mensuales_base: 200,
    horas_semanales_ref: 48,
    tope_anticipo_pct: 30,
    alerta_vencimiento_dias: 30,
  });
  const [savingParams, setSavingParams] = useState(false);

  // Calidad de datos
  const [quality, setQuality] = useState<any>(null);

  // Recordatorio de carga / ahorro Mercado Pago (Correo + WhatsApp + Auditoría)
  const [mpCfg, setMpCfg] = useState<{
    enabled: boolean;
    frequency: 'daily' | 'weekly';
    days_of_week: string[];
    hour_ar: string;
    channels: { email: boolean; whatsapp: boolean };
    whatsapp_phones: string[];
    custom_note: string;
    last_dispatched_at?: string | null;
    last_dispatched_by?: string | null;
    last_dispatched_recipients?: string[];
  }>({
    enabled: false,
    frequency: 'daily',
    days_of_week: ['monday', 'tuesday', 'wednesday', 'thursday', 'friday'],
    hour_ar: '18:00',
    channels: { email: true, whatsapp: true },
    whatsapp_phones: [],
    custom_note: '',
    last_dispatched_at: null,
    last_dispatched_by: null,
    last_dispatched_recipients: [],
  });
  const [newMpPhone, setNewMpPhone] = useState('');
  const [savingMp, setSavingMp] = useState(false);
  const [dispatchingMp, setDispatchingMp] = useState(false);
  const [mpDispatchResult, setMpDispatchResult] = useState<{
    whatsapp_links: { phone: string; wa_url: string }[];
    emails_sent: number;
    dispatched_at: string;
    dispatched_by: string;
  } | null>(null);

  useEffect(() => {
    if (!open) return;
    api.getNotificationSettings().then((r) => setAdminEmails(r.emails || [])).catch(() => {});
    api.getScheduleDispatchSettings().then((r) => setSchedCfg(r)).catch(() => {});
    api.getMpReminderSettings().then((r) => setMpCfg(r as any)).catch(() => {});
    api.getBranchRules().then(setBranchRules).catch(() => {});
    api.getLaborParams().then(setLaborParams).catch(() => {});
    api.getDataQuality().then(setQuality).catch(() => {});
  }, [open]);

  const handleSaveEmails = async (nextEmails: string[]) => {
    setSavingEmails(true);
    try {
      const res = await api.updateNotificationSettings(nextEmails, auditUserLabel);
      setAdminEmails(res.emails || nextEmails);
      toast.success('Correos de administradores guardados en Azure SQL');
    } catch (err: any) {
      toast.error(err.message || 'No se pudieron guardar los correos');
    } finally {
      setSavingEmails(false);
    }
  };

  const TABS: { id: SettingsTab; label: string; icon: React.ElementType }[] = [
    { id: 'cuenta', label: 'Cuenta & Tema', icon: User },
    { id: 'correos', label: 'Notificaciones', icon: Mail },
    { id: 'envio', label: 'Envío Excel 24h', icon: CalendarClock },
    { id: 'mp_reminder', label: 'Alerta MP', icon: Wallet },
    { id: 'sucursales', label: 'Sucursales', icon: Building2 },
    { id: 'parametros', label: 'Parámetros AR', icon: Sliders },
    { id: 'calidad', label: 'Calidad Datos', icon: Database },
  ];

  return (
    <Drawer
      open={open}
      onClose={onClose}
      title="Configuración Integral de la Plataforma"
      subtitle="Preferencias visuales, notificaciones, horarios automáticos, reglas por sucursal y parámetros laborales (Azure SQL)"
    >
      <div className="space-y-5">
        <div className="flex flex-nowrap gap-1.5 overflow-x-auto border-b border-slate-200 pb-3 dark:border-slate-800">
          {TABS.map((t) => {
            const Icon = t.icon;
            return (
              <button
                key={t.id}
                type="button"
                onClick={() => setTab(t.id)}
                className={`flex shrink-0 items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-semibold transition-colors cursor-pointer ${
                  tab === t.id
                    ? 'bg-blue-600 text-white'
                    : 'bg-slate-100 text-slate-600 hover:bg-slate-200 dark:bg-slate-800/80 dark:text-slate-300'
                }`}
              >
                <Icon className="h-3.5 w-3.5" />
                {t.label}
              </button>
            );
          })}
        </div>

        {/* 1. CUENTA & APARIENCIA */}
        {tab === 'cuenta' && (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-slate-50/70 p-4 dark:border-slate-800 dark:bg-slate-900/60">
              <div>
                <div className="text-[11px] font-semibold uppercase text-slate-400">Usuario Conectado</div>
                <div className="mt-0.5 text-sm font-bold text-slate-900 dark:text-white">
                  {currentUserName || currentUser || 'Sesión local de desarrollo'}
                </div>
                {currentUser && <div className="text-xs text-slate-500">{currentUser}</div>}
              </div>
              <button
                type="button"
                disabled={loggingOut}
                onClick={async () => {
                  setLoggingOut(true);
                  try {
                    sessionStorage.removeItem('rrhh_login_logged');
                    sessionStorage.removeItem('rrhh_legal_access_key');
                    sessionStorage.removeItem('rrhh_current_user_label');
                    await api
                      .logAuditEvent({
                        usuario: auditUserLabel,
                        seccion: 'Acceso',
                        accion: 'Cerró sesión en la plataforma',
                        detalle: 'Cierre de sesión iniciado manualmente por el usuario.',
                      })
                      .catch(() => {});
                  } finally {
                    window.location.replace('/.auth/logout?post_logout_redirect_uri=/');
                  }
                }}
                className="inline-flex items-center gap-1.5 rounded-xl bg-rose-500/15 px-3 py-2 text-xs font-semibold text-rose-600 hover:bg-rose-500/25 dark:text-rose-400 cursor-pointer disabled:opacity-60"
              >
                <LogOut className="h-3.5 w-3.5" />
                {loggingOut ? 'Cerrando sesión...' : 'Cerrar sesión'}
              </button>
            </div>

            <div className="grid gap-3 sm:grid-cols-2">
              <button
                type="button"
                onClick={onToggleTheme}
                className="flex items-center justify-between rounded-xl border border-slate-200 p-3.5 text-left hover:border-blue-400 dark:border-slate-800 cursor-pointer"
              >
                <div>
                  <div className="text-xs font-bold text-slate-900 dark:text-white">Tema Visual</div>
                  <div className="text-[11px] text-slate-500">
                    {darkMode ? 'Modo oscuro activo' : 'Modo claro activo'}
                  </div>
                </div>
                {darkMode ? <Sun className="h-5 w-5 text-amber-400" /> : <Moon className="h-5 w-5 text-slate-700" />}
              </button>

              {onToggleAnonymize && (
                <button
                  type="button"
                  onClick={onToggleAnonymize}
                  className="flex items-center justify-between rounded-xl border border-slate-200 p-3.5 text-left hover:border-blue-400 dark:border-slate-800 cursor-pointer"
                >
                  <div>
                    <div className="text-xs font-bold text-slate-900 dark:text-white">Modo Privacidad</div>
                    <div className="text-[11px] text-slate-500">
                      {anonymize ? 'Nombres ocultos (presentación)' : 'Mostrando nombres reales'}
                    </div>
                  </div>
                  {anonymize ? <EyeOff className="h-5 w-5 text-amber-500" /> : <Eye className="h-5 w-5 text-blue-500" />}
                </button>
              )}
            </div>

            <div>
              <label className="mb-1.5 flex items-center gap-1.5 text-xs font-semibold text-slate-700 dark:text-slate-300">
                <Shield className="h-3.5 w-3.5 text-blue-500" />
                Perfil / Rol Operativo (RBAC)
              </label>
              <Select
                value={filters.role}
                onChange={(e) => onFiltersChange({ ...filters, role: e.target.value })}
                className="w-full"
              >
                <option value="Administrador General">Administrador General</option>
                <option value="Gerente de Recursos Humanos">Gerente de Recursos Humanos</option>
                <option value="Responsable de Sucursal">Responsable de Sucursal</option>
                <option value="Supervisor de Área">Supervisor de Área (oculta salarios y registración)</option>
                <option value="Asesor Laboral / Auditor">Asesor Laboral / Auditor</option>
              </Select>
            </div>

            {/* Instrucciones / Tour Guiado */}
            {onStartTour && (
              <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-blue-500/25 bg-blue-500/[0.04] p-4">
                <div className="flex items-start gap-2.5">
                  <HelpCircle className="mt-0.5 h-5 w-5 shrink-0 text-blue-500" />
                  <div>
                    <div className="text-xs font-bold text-slate-900 dark:text-white">
                      Instrucciones de Uso (Tour Guiado)
                    </div>
                    <div className="text-[11px] text-slate-500">
                      Muestra burbujas interactivas señalando cada sección de la plataforma. Se activa automáticamente la primera vez que ingresa un usuario nuevo.
                    </div>
                  </div>
                </div>
                <Button
                  type="button"
                  size="sm"
                  onClick={onStartTour}
                >
                  Iniciar Instrucciones
                </Button>
              </div>
            )}
          </div>
        )}

        {/* 2. NOTIFICACIONES & CORREOS */}
        {tab === 'correos' && (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <div className="text-xs font-bold text-slate-900 dark:text-white">
                  Correos de Administradores (Azure SQL)
                </div>
                <div className="text-[11px] text-slate-500">
                  Reciben alertas prioritarias, solicitudes nuevas y copia de horarios semanales.
                </div>
              </div>
              <Button
                type="button"
                size="sm"
                variant="outline"
                disabled={testingEmail}
                onClick={async () => {
                  setTestingEmail(true);
                  try {
                    const res = await api.sendTestEmail(auditUserLabel);
                    if (res.sent) toast.success('Correo de prueba enviado correctamente');
                    else toast.error(res.reason || 'No se pudo enviar el correo de prueba');
                  } finally {
                    setTestingEmail(false);
                  }
                }}
              >
                <Send className="mr-1.5 h-3.5 w-3.5" />
                {testingEmail ? 'Enviando...' : 'Enviar correo de prueba'}
              </Button>
            </div>

            <div className="flex gap-2">
              <Input
                type="email"
                value={newEmail}
                onChange={(e) => setNewEmail(e.target.value)}
                placeholder="nuevo.admin@outlook.com"
                className="text-xs"
              />
              <Button
                type="button"
                size="sm"
                disabled={savingEmails || !newEmail.includes('@')}
                onClick={() => {
                  const clean = newEmail.trim().toLowerCase();
                  if (!clean || adminEmails.includes(clean)) return;
                  const next = [...adminEmails, clean];
                  setNewEmail('');
                  handleSaveEmails(next);
                }}
              >
                <Plus className="mr-1 h-3.5 w-3.5" /> Agregar
              </Button>
            </div>

            <div className="space-y-1.5">
              {adminEmails.map((email) => (
                <div
                  key={email}
                  className="flex items-center justify-between rounded-lg border border-slate-200/80 bg-slate-50/70 px-3 py-2 text-xs dark:border-slate-800 dark:bg-slate-900/50"
                >
                  <span className="font-mono text-slate-700 dark:text-slate-200">{email}</span>
                  <button
                    type="button"
                    disabled={savingEmails}
                    onClick={() => handleSaveEmails(adminEmails.filter((e) => e !== email))}
                    className="text-rose-500 hover:text-rose-600 cursor-pointer"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* 3. ENVÍO AUTOMÁTICO DE HORARIOS */}
        {tab === 'envio' && (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <div className="text-xs font-bold text-slate-900 dark:text-white">
                  {schedCfg.test_mode
                    ? 'Generación semanal de horarios (Modo Pruebas)'
                    : 'Envío Automático Semanal (Adjunto por Correo)'}
                </div>
                <div className="text-[11px] text-slate-500">
                  {schedCfg.test_mode
                    ? 'Modo de pruebas activo: los archivos se generan sin enviar correos ni WhatsApp.'
                    : 'Adjunta el archivo directamente al correo (Excel, PDF o ambos). Disparo exacto en hora Argentina (UTC-3).'}
                </div>
              </div>
              <label className="flex items-center gap-1.5 text-xs font-semibold cursor-pointer">
                <input
                  type="checkbox"
                  checked={schedCfg.test_mode ? false : schedCfg.enabled}
                  disabled={Boolean(schedCfg.test_mode)}
                  onChange={(e) => setSchedCfg({ ...schedCfg, enabled: e.target.checked })}
                />
                {schedCfg.test_mode ? 'Envíos bloqueados' : schedCfg.enabled ? 'Activo' : 'Pausado'}
              </label>
            </div>

            {schedCfg.test_mode && (
              <div className="rounded-xl border border-amber-500/30 bg-amber-500/10 p-3 text-xs space-y-1">
                <div className="font-semibold">Modo de pruebas activo (sin envíos reales)</div>
                <p>Trabajadores y administradores no recibirán correos ni WhatsApp mientras WEEKLY_SCHEDULE_TEST_MODE=true.</p>
              </div>
            )}
            <div className="grid gap-3 sm:grid-cols-3">
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-500">Día de envío (Hora AR)</label>
                <Select
                  disabled={Boolean(schedCfg.test_mode)}
                  value={schedCfg.day_of_week}
                  onChange={(e) => setSchedCfg({ ...schedCfg, day_of_week: e.target.value })}
                  className="w-full"
                >
                  <option value="sunday">Domingo</option>
                  <option value="saturday">Sábado</option>
                  <option value="friday">Viernes</option>
                  <option value="monday">Lunes</option>
                  <option value="tuesday">Martes</option>
                  <option value="wednesday">Miércoles</option>
                  <option value="thursday">Jueves</option>
                </Select>
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-500">Hora Argentina (UTC-3)</label>
                <Input
                  type="time"
                  disabled={Boolean(schedCfg.test_mode)}
                  value={schedCfg.hour_ar}
                  onChange={(e) => setSchedCfg({ ...schedCfg, hour_ar: e.target.value })}
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-500">Formato adjunto</label>
                <Select
                  value={schedCfg.format || 'xlsx'}
                  onChange={(e) => setSchedCfg({ ...schedCfg, format: e.target.value })}
                  className="w-full"
                >
                  <option value="xlsx">Excel (.xlsx)</option>
                  <option value="pdf">PDF (.pdf)</option>
                  <option value="both">Ambos (Excel + PDF)</option>
                </Select>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-4 text-xs">
              <label className="flex items-center gap-1.5 cursor-pointer">
                <input
                  type="checkbox"
                  checked={schedCfg.test_mode ? false : (schedCfg.channels?.email ?? true)}
                  disabled={Boolean(schedCfg.test_mode)}
                  onChange={(e) =>
                    setSchedCfg({ ...schedCfg, channels: { ...schedCfg.channels, email: e.target.checked } })
                  }
                />
                Correo electrónico
              </label>
              <label className="flex items-center gap-1.5 cursor-pointer">
                <input
                  type="checkbox"
                  checked={schedCfg.test_mode ? false : (schedCfg.channels?.whatsapp ?? false)}
                  disabled={Boolean(schedCfg.test_mode)}
                  onChange={(e) =>
                    setSchedCfg({ ...schedCfg, channels: { ...schedCfg.channels, whatsapp: e.target.checked } })
                  }
                />
                WhatsApp (API Meta)
              </label>
            </div>

            <div className="flex flex-wrap justify-between gap-2">
              <Button
                type="button"
                variant="outline"
                disabled={savingSched}
                onClick={async () => {
                  setSavingSched(true);
                  try {
                    const res = await api.updateScheduleDispatchSettings({ ...schedCfg, usuario: auditUserLabel });
                    setSchedCfg(res);
                    toast.success('Programación guardada en Azure SQL');
                  } finally {
                    setSavingSched(false);
                  }
                }}
              >
                {savingSched ? 'Guardando...' : 'Guardar Día y Hora'}
              </Button>
              <Button
                type="button"
                disabled={dispatchingSched}
                onClick={async () => {
                  setDispatchingSched(true);
                  try {
                    const res = await api.dispatchWeeklySchedules({
                      usuario: auditUserLabel,
                      format: schedCfg.format || 'xlsx',
                    });
                    setLastDispatchLinks(res.branches || []);
                    setConsolidatedUrl(res.consolidated_download_url || null);
                    toast.success(
                      res.test_mode
                        ? `Archivos generados sin envíos (${(res.branches || []).length} sucursales)`
                        : `Horarios enviados adjuntos por correo (${(res.branches || []).length} sucursales)`
                    );
                  } finally {
                    setDispatchingSched(false);
                  }
                }}
              >
                {dispatchingSched ? 'Generando...' : schedCfg.test_mode ? 'Generar para descargar' : 'Generar y Enviar Ahora'}
              </Button>
            </div>

            {lastDispatchLinks.length > 0 && (
              <div className="space-y-2 rounded-xl border border-emerald-500/30 bg-emerald-500/10 p-3 text-xs">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="font-bold text-emerald-700 dark:text-emerald-300">
                    Archivos generados (ningún envío realizado):
                  </div>
                  {consolidatedUrl && (
                    <a
                      href={consolidatedUrl}
                      target="_blank"
                      rel="noreferrer"
                      className="rounded-lg bg-blue-600 px-2.5 py-1 text-[11px] font-semibold text-white hover:bg-blue-700"
                    >
                      Descargar Excel Consolidado
                    </a>
                  )}
                </div>
                {lastDispatchLinks.map((b) => (
                  <div key={b.branch} className="space-y-0.5 border-b border-emerald-500/15 pb-1.5 last:border-b-0 last:pb-0">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold">
                        {b.branch} ({b.employees_count} pers.)
                        {b.coverage_ok === false ? (
                          <span className="ml-1.5 text-[11px] font-bold text-amber-600 dark:text-amber-400">
                            · Con déficit de dotación mínima
                          </span>
                        ) : (
                          <span className="ml-1.5 text-[11px] font-medium text-emerald-700 dark:text-emerald-300">
                            · Mínimos cubiertos
                          </span>
                        )}
                      </span>
                      <a href={b.download_url} target="_blank" rel="noreferrer" className="shrink-0 font-semibold text-blue-600 underline dark:text-blue-400">
                        Descargar Excel
                      </a>
                    </div>
                    {Array.isArray(b.deficits) && b.deficits.length > 0 && (
                      <div className="text-[11px] text-amber-700 dark:text-amber-300">
                        {b.deficits.join(' | ')}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {/* 4. SUCURSALES & DOTACIÓN MÍNIMA */}
        {tab === 'sucursales' && (
          <div className="space-y-4">
            <div className="text-xs text-slate-500">
              Horarios operativos y dotación mínima por área (basados en el Excel oficial de horarios).
            </div>
            <div className="space-y-3">
              {Object.entries(branchRules).map(([branch, rule]) => (
                <div key={branch} className="rounded-xl border border-slate-200 p-3.5 dark:border-slate-800">
                  <div className="mb-2 flex items-center justify-between">
                    <div className="text-xs font-bold text-slate-900 dark:text-white">
                      {branch} <span className="font-normal text-slate-500">({rule.razon_social})</span>
                    </div>
                    <Badge variant="outline">
                      Dom: {rule.domingo_inicio}–{rule.domingo_fin}
                    </Badge>
                  </div>
                  <div className="grid gap-2 sm:grid-cols-3">
                    {Object.entries(rule.minimos_area || {}).map(([area, minVal]) => (
                      <div key={area} className="flex items-center justify-between gap-2 rounded-lg bg-slate-50 px-2.5 py-1.5 text-xs dark:bg-slate-900/60">
                        <span className="truncate text-slate-600 dark:text-slate-300">{area}</span>
                        <Input
                          type="number"
                          min="0"
                          max="20"
                          value={String(minVal)}
                          onChange={(e) => {
                            const next = { ...branchRules };
                            next[branch] = {
                              ...rule,
                              minimos_area: { ...rule.minimos_area, [area]: Number(e.target.value) || 0 },
                            };
                            setBranchRules(next);
                          }}
                          className="h-7 w-14 text-center text-xs"
                        />
                      </div>
                    ))}
                  </div>
                </div>
              ))}
            </div>
            <div className="flex justify-end">
              <Button
                type="button"
                disabled={savingBranches}
                onClick={async () => {
                  setSavingBranches(true);
                  try {
                    await api.updateBranchRules(branchRules, auditUserLabel);
                    toast.success('Dotación mínima y reglas por sucursal guardadas en Azure SQL');
                    onSettingsChanged?.();
                  } finally {
                    setSavingBranches(false);
                  }
                }}
              >
                {savingBranches ? 'Guardando...' : 'Guardar Reglas de Sucursales'}
              </Button>
            </div>
          </div>
        )}

        {/* 4. ALERTA MERCADO PAGO (CORREO + WHATSAPP + AUDITORÍA) */}
        {tab === 'mp_reminder' && (
          <div className="space-y-4">
            <div className="rounded-xl border border-emerald-500/25 bg-emerald-500/[0.04] p-4 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <div className="text-xs font-bold text-slate-900 dark:text-white">
                    Recordatorio de Carga / Ahorro en Mercado Pago (SAC &amp; Provisiones)
                  </div>
                  <div className="text-[11px] text-slate-500">
                    Programa el día y hora (Argentina) para recordar registrar el ahorro diario en Mercado Pago por Correo y WhatsApp. Cada cambio y disparo queda registrado en Auditoría con el usuario logeado y destinatarios.
                  </div>
                </div>
                <label className="inline-flex items-center gap-2 text-xs font-semibold cursor-pointer">
                  <input
                    type="checkbox"
                    checked={mpCfg.enabled}
                    onChange={(e) => setMpCfg({ ...mpCfg, enabled: e.target.checked })}
                  />
                  {mpCfg.enabled ? <Badge variant="success">Activo</Badge> : <Badge variant="outline">Pausado</Badge>}
                </label>
              </div>

              <div className="grid gap-3 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-500">Frecuencia</label>
                  <Select
                    value={mpCfg.frequency}
                    onChange={(e) => setMpCfg({ ...mpCfg, frequency: e.target.value as 'daily' | 'weekly' })}
                    className="w-full"
                  >
                    <option value="daily">Diario (días seleccionados)</option>
                    <option value="weekly">Semanal (día específico)</option>
                  </Select>
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-500">Hora de aviso (Argentina)</label>
                  <Input
                    type="time"
                    value={mpCfg.hour_ar}
                    onChange={(e) => setMpCfg({ ...mpCfg, hour_ar: e.target.value })}
                  />
                </div>
              </div>

              <div>
                <label className="mb-1.5 block text-xs font-medium text-slate-500">Días de envío</label>
                <div className="flex flex-wrap gap-1.5">
                  {[
                    { id: 'monday', label: 'Lun' },
                    { id: 'tuesday', label: 'Mar' },
                    { id: 'wednesday', label: 'Mié' },
                    { id: 'thursday', label: 'Jue' },
                    { id: 'friday', label: 'Vie' },
                    { id: 'saturday', label: 'Sáb' },
                    { id: 'sunday', label: 'Dom' },
                  ].map((d) => {
                    const active = (mpCfg.days_of_week || []).includes(d.id);
                    return (
                      <button
                        key={d.id}
                        type="button"
                        onClick={() =>
                          setMpCfg((prev) => ({
                            ...prev,
                            days_of_week: active
                              ? prev.days_of_week.filter((x) => x !== d.id)
                              : [...prev.days_of_week, d.id],
                          }))
                        }
                        className={`rounded-lg px-2.5 py-1 text-xs font-semibold transition-colors cursor-pointer ${
                          active
                            ? 'bg-emerald-600 text-white'
                            : 'border border-slate-200 bg-white text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300'
                        }`}
                      >
                        {d.label}
                      </button>
                    );
                  })}
                </div>
              </div>

              <div className="flex flex-wrap gap-4 pt-1">
                <label className="inline-flex items-center gap-2 text-xs font-semibold cursor-pointer">
                  <input
                    type="checkbox"
                    checked={mpCfg.channels.email}
                    onChange={(e) =>
                      setMpCfg({ ...mpCfg, channels: { ...mpCfg.channels, email: e.target.checked } })
                    }
                  />
                  <Mail className="h-3.5 w-3.5 text-blue-500" />
                  Enviar por Correo ({adminEmails.length} admins)
                </label>
                <label className="inline-flex items-center gap-2 text-xs font-semibold cursor-pointer">
                  <input
                    type="checkbox"
                    checked={mpCfg.channels.whatsapp}
                    onChange={(e) =>
                      setMpCfg({ ...mpCfg, channels: { ...mpCfg.channels, whatsapp: e.target.checked } })
                    }
                  />
                  <MessageCircle className="h-3.5 w-3.5 text-emerald-500" />
                  Enviar por WhatsApp ({mpCfg.whatsapp_phones.length} números)
                </label>
              </div>

              <div className="space-y-2">
                <label className="block text-xs font-medium text-slate-500">
                  Números de WhatsApp destinatarios (formato AR: +54 9 11 ...)
                </label>
                <div className="flex gap-2">
                  <Input
                    value={newMpPhone}
                    onChange={(e) => setNewMpPhone(e.target.value)}
                    placeholder="+54 9 11 5555-1234"
                  />
                  <Button
                    type="button"
                    size="sm"
                    onClick={() => {
                      const clean = newMpPhone.trim();
                      if (!clean) return;
                      if (!mpCfg.whatsapp_phones.includes(clean)) {
                        setMpCfg({ ...mpCfg, whatsapp_phones: [...mpCfg.whatsapp_phones, clean] });
                      }
                      setNewMpPhone('');
                    }}
                  >
                    <Plus className="mr-1 h-3.5 w-3.5" />
                    Agregar
                  </Button>
                </div>
                {mpCfg.whatsapp_phones.length > 0 && (
                  <div className="flex flex-wrap gap-1.5">
                    {mpCfg.whatsapp_phones.map((phone) => (
                      <span
                        key={phone}
                        className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-mono dark:border-slate-700 dark:bg-slate-900"
                      >
                        {phone}
                        <button
                          type="button"
                          onClick={() =>
                            setMpCfg({
                              ...mpCfg,
                              whatsapp_phones: mpCfg.whatsapp_phones.filter((p) => p !== phone),
                            })
                          }
                          className="cursor-pointer text-rose-500 hover:text-rose-600"
                        >
                          <Trash2 className="h-3 w-3" />
                        </button>
                      </span>
                    ))}
                  </div>
                )}
              </div>

              <div>
                <label className="mb-1 block text-xs font-medium text-slate-500">
                  Nota opcional en el recordatorio
                </label>
                <Input
                  value={mpCfg.custom_note}
                  onChange={(e) => setMpCfg({ ...mpCfg, custom_note: e.target.value })}
                  placeholder="Ej. Verificar depósito diario de Ruta 26 y Entrada antes del cierre."
                />
              </div>

              <div className="flex flex-wrap items-center justify-end gap-2 pt-2">
                <Button
                  type="button"
                  variant="outline"
                  disabled={dispatchingMp}
                  onClick={async () => {
                    setDispatchingMp(true);
                    try {
                      const res = await api.dispatchMpReminderNow({
                        usuario: auditUserLabel,
                        rol: filters.role,
                      });
                      setMpDispatchResult({
                        whatsapp_links: res.whatsapp_links || [],
                        emails_sent: res.emails_sent || 0,
                        dispatched_at: res.dispatched_at,
                        dispatched_by: res.dispatched_by,
                      });
                      setMpCfg((prev) => ({
                        ...prev,
                        last_dispatched_at: res.dispatched_at,
                        last_dispatched_by: res.dispatched_by,
                        last_dispatched_recipients: res.recipients || [],
                      }));
                      toast.success(
                        `Recordatorio MP ejecutado (${res.emails_sent} correos · ${res.whatsapp_links?.length || 0} WhatsApp) y trazado en Auditoría`
                      );
                      onSettingsChanged?.();
                    } catch (err: any) {
                      toast.error(err?.message || 'Error al disparar el recordatorio MP');
                    } finally {
                      setDispatchingMp(false);
                    }
                  }}
                >
                  <Send className="mr-1.5 h-3.5 w-3.5" />
                  {dispatchingMp ? 'Enviando...' : 'Enviar recordatorio ahora'}
                </Button>
                <Button
                  type="button"
                  disabled={savingMp}
                  onClick={async () => {
                    setSavingMp(true);
                    try {
                      const saved = await api.updateMpReminderSettings({
                        ...mpCfg,
                        usuario: auditUserLabel,
                        rol: filters.role,
                      });
                      setMpCfg(saved as any);
                      toast.success('Alerta Mercado Pago guardada en Azure SQL y registrada en Auditoría');
                      onSettingsChanged?.();
                    } catch (err: any) {
                      toast.error(err?.message || 'No se pudo guardar la configuración');
                    } finally {
                      setSavingMp(false);
                    }
                  }}
                >
                  {savingMp ? 'Guardando...' : 'Guardar Alerta MP'}
                </Button>
              </div>
            </div>

            {mpDispatchResult && mpDispatchResult.whatsapp_links.length > 0 && (
              <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/10 p-3.5 space-y-2">
                <div className="text-xs font-bold text-emerald-700 dark:text-emerald-300">
                  Abrir envío directo por WhatsApp ({mpDispatchResult.whatsapp_links.length})
                </div>
                <div className="flex flex-wrap gap-2">
                  {mpDispatchResult.whatsapp_links.map((item) => (
                    <a
                      key={item.phone}
                      href={item.wa_url}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700"
                    >
                      <MessageCircle className="h-3.5 w-3.5" />
                      WhatsApp {item.phone}
                    </a>
                  ))}
                </div>
              </div>
            )}

            {mpCfg.last_dispatched_at && (
              <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-3 text-xs text-slate-600 dark:border-slate-800 dark:bg-slate-900/50 dark:text-slate-300">
                <div>
                  <b>Último aviso registrado en Auditoría:</b> {mpCfg.last_dispatched_at}
                </div>
                <div>
                  <b>Usuario logeado que disparó/recibió:</b> {mpCfg.last_dispatched_by || 'Sistema'}
                </div>
                {Array.isArray(mpCfg.last_dispatched_recipients) && mpCfg.last_dispatched_recipients.length > 0 && (
                  <div className="mt-0.5 break-all text-[11px] text-slate-500">
                    <b>Destinatarios:</b> {mpCfg.last_dispatched_recipients.join(' · ')}
                  </div>
                )}
              </div>
            )}
          </div>
        )}

        {/* 5. PARÁMETROS LABORALES (ARGENTINA) */}
        {tab === 'parametros' && (
          <div className="space-y-4">
            <div className="grid gap-3 sm:grid-cols-2">
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-500">Horas mensuales base (Valor Hora)</label>
                <Input
                  type="number"
                  value={laborParams.horas_mensuales_base}
                  onChange={(e) => setLaborParams({ ...laborParams, horas_mensuales_base: Number(e.target.value) || 200 })}
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-500">Horas semanales de referencia</label>
                <Input
                  type="number"
                  value={laborParams.horas_semanales_ref}
                  onChange={(e) => setLaborParams({ ...laborParams, horas_semanales_ref: Number(e.target.value) || 48 })}
                />
              </div>
              <div className="rounded-xl border border-slate-200 p-3 text-xs text-slate-500 dark:border-slate-800">
                Las tasas patronales y ART se configuran por razón social en Salarios y Anticipos, sección Provisiones.
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-500">Tope de Anticipos de Sueldo (%)</label>
                <Input
                  type="number"
                  value={laborParams.tope_anticipo_pct}
                  onChange={(e) => setLaborParams({ ...laborParams, tope_anticipo_pct: Number(e.target.value) || 30 })}
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-500">Días de alerta previa (Libreta / ART)</label>
                <Input
                  type="number"
                  value={laborParams.alerta_vencimiento_dias}
                  onChange={(e) => setLaborParams({ ...laborParams, alerta_vencimiento_dias: Number(e.target.value) || 30 })}
                />
              </div>
            </div>
            <div className="flex justify-end">
              <Button
                type="button"
                disabled={savingParams}
                onClick={async () => {
                  setSavingParams(true);
                  try {
                    await api.updateLaborParams({ ...laborParams, usuario: auditUserLabel });
                    toast.success('Parámetros laborales guardados en Azure SQL');
                    onSettingsChanged?.();
                  } finally {
                    setSavingParams(false);
                  }
                }}
              >
                {savingParams ? 'Guardando...' : 'Guardar Parámetros'}
              </Button>
            </div>
          </div>
        )}

        {/* 6. CALIDAD DE DATOS & VALIDACIÓN */}
        {tab === 'calidad' && (
          <div className="space-y-4">
            <div className="grid gap-3 sm:grid-cols-3">
              {[
                { label: 'Sin correo cargado', value: quality?.sin_correo ?? '—', tone: 'text-amber-500' },
                { label: 'Sin celular / WhatsApp', value: quality?.sin_celular ?? '—', tone: 'text-amber-500' },
                { label: 'Registración pendiente', value: quality?.registracion_pendiente ?? '—', tone: 'text-blue-500' },
                { label: 'Identidad sin validar', value: quality?.identidad_pendiente ?? '—', tone: 'text-rose-500' },
                { label: 'Sin póliza ART', value: quality?.sin_art ?? '—', tone: 'text-rose-500' },
                { label: 'Total activos', value: quality?.total_activos ?? '—', tone: 'text-emerald-500' },
              ].map((item) => (
                <div key={item.label} className="rounded-xl border border-slate-200 p-3 dark:border-slate-800">
                  <div className="text-[11px] text-slate-500">{item.label}</div>
                  <div className={`mt-1 text-xl font-extrabold ${item.tone}`}>{item.value}</div>
                </div>
              ))}
            </div>
            <div className="flex justify-end">
              <Button
                type="button"
                onClick={() => {
                  onClose();
                  onNavigate('employees');
                }}
              >
                <CheckCircle2 className="mr-1.5 h-4 w-4" />
                Ir a completar Legajos Digitales →
              </Button>
            </div>
          </div>
        )}
      </div>
    </Drawer>
  );
}
