import React, { useEffect, useState } from 'react';
import { AnimatePresence, motion } from 'framer-motion';
import {
  Activity,
  Bell,
  Bot,
  Building2,
  CalendarDays,
  CreditCard,
  Database,
  Eye,
  EyeOff,
  FileCheck2,
  Inbox,
  LayoutDashboard,
  LogOut,
  Mail,
  Menu,
  Moon,
  Plus,
  Search,
  Settings,
  Shield,
  Sun,
  Trash2,
  TrendingUp,
  Umbrella,
  UserPlus,
  Users,
  X,
} from 'lucide-react';
import { toast } from 'sonner';
import { api } from '../../lib/api';
import { cn } from '../../lib/utils';
import type { GlobalFilters, ModuleId } from '../../types/rrhh';
import { Button, Drawer, Input, Select } from '../ui/primitives';

const NAV_GROUPS: {
  title: string;
  items: { id: ModuleId; label: string; icon: React.ElementType; badge?: string }[];
}[] = [
  {
    title: 'Operación RRHH',
    items: [
      { id: 'dashboard', label: 'Resumen Ejecutivo', icon: LayoutDashboard },
      { id: 'monitor', label: 'Monitor Gerencial', icon: Activity },
      { id: 'employees', label: 'Legajos Digitales', icon: Users },
      { id: 'hiring', label: 'Altas & Bajas', icon: UserPlus },
      { id: 'schedule', label: 'Turnos & Feriados', icon: CalendarDays },
      { id: 'requests', label: 'Solicitudes', icon: Inbox },
      { id: 'vacations', label: 'Vacaciones LCT', icon: Umbrella },
      { id: 'payroll', label: 'Salarios & Anticipos', icon: CreditCard },
    ],
  },
  {
    title: 'Control & Futuro',
    items: [
      { id: 'productivity', label: 'Productividad POS', icon: TrendingUp },
      { id: 'alerts', label: 'Alertas & WhatsApp', icon: Bell },
      { id: 'audit', label: 'Auditoría', icon: FileCheck2 },
      { id: 'agents', label: 'Lucha · Asistente', icon: Bot, badge: 'IA' },
    ],
  },
];

export function AppShell({
  activeModule,
  onNavigate,
  filters,
  onFiltersChange,
  darkMode,
  onToggleTheme,
  anonymize = false,
  onToggleAnonymize,
  onOpenCommand,
  alertCount,
  pendingRequestsCount = 0,
  currentUser = '',
  currentUserName = '',
  children,
}: {
  activeModule: ModuleId;
  onNavigate: (id: ModuleId) => void;
  filters: GlobalFilters;
  onFiltersChange: (next: GlobalFilters) => void;
  darkMode: boolean;
  onToggleTheme: () => void;
  anonymize?: boolean;
  onToggleAnonymize?: () => void;
  onOpenCommand: () => void;
  alertCount: number;
  pendingRequestsCount?: number;
  currentUser?: string;
  currentUserName?: string;
  children: React.ReactNode;
}) {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [adminEmails, setAdminEmails] = useState<string[]>([]);
  const [newEmail, setNewEmail] = useState('');
  const [savingEmails, setSavingEmails] = useState(false);

  // Configuración de envío automático de horarios semanales (Excel 24h)
  const [schedCfg, setSchedCfg] = useState({
    enabled: true,
    day_of_week: 'sunday',
    hour_ar: '16:00',
    channels: { email: true, whatsapp: false },
    last_sent_week: null as string | null,
  });
  const [savingSched, setSavingSched] = useState(false);
  const [dispatchingSched, setDispatchingSched] = useState(false);
  const [lastDispatchLinks, setLastDispatchLinks] = useState<any[]>([]);

  useEffect(() => {
    if (settingsOpen) {
      api
        .getNotificationSettings()
        .then((res) => setAdminEmails(res.emails || []))
        .catch(() => {});
      api
        .getScheduleDispatchSettings()
        .then((res) => setSchedCfg(res))
        .catch(() => {});
    }
  }, [settingsOpen]);

  const auditUserLabel =
    currentUserName && currentUser
      ? `${currentUserName} (${currentUser})`
      : currentUserName || currentUser || 'Administrador';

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

  const handleNav = (id: ModuleId) => {
    onNavigate(id);
    setMobileMenuOpen(false);
  };

  return (
    <div className="flex min-h-screen bg-[#F8FAFC] text-slate-900 dark:bg-[#090C14] dark:text-slate-100">
      {/* Mobile Slide-Over Navigation Drawer */}
      <AnimatePresence>
        {mobileMenuOpen && (
          <div className="fixed inset-0 z-50 flex lg:hidden">
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              onClick={() => setMobileMenuOpen(false)}
              className="fixed inset-0 bg-slate-950/60 backdrop-blur-xs"
            />
            <motion.aside
              initial={{ x: '-100%' }}
              animate={{ x: 0 }}
              exit={{ x: '-100%' }}
              transition={{ type: 'spring', damping: 28, stiffness: 300 }}
              className="relative z-10 flex h-full w-72 max-w-[85vw] flex-col border-r border-slate-200 bg-white shadow-2xl dark:border-slate-800 dark:bg-[#0D111C]"
            >
              <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4 dark:border-slate-800">
                <div className="flex items-center gap-2.5">
                  <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-gradient-to-br from-blue-600 to-orange-500 text-xs font-extrabold text-white">
                    EL
                  </div>
                  <div className="text-sm font-extrabold text-slate-900 dark:text-white">El Luchador</div>
                </div>
                <button
                  onClick={() => setMobileMenuOpen(false)}
                  className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800 cursor-pointer"
                >
                  <X className="h-5 w-5" />
                </button>
              </div>

              {/* Mobile filters */}
              <div className="grid grid-cols-2 gap-2 border-b border-slate-200 p-3 dark:border-slate-800">
                <Select
                  value={filters.razon_social}
                  onChange={(e) => onFiltersChange({ ...filters, razon_social: e.target.value })}
                  className="h-8 text-xs"
                >
                  <option value="Todas">Todas Razones</option>
                  <option value="Misión">Misión</option>
                  <option value="Il Comendatori">Il Comendatori</option>
                </Select>
                <Select
                  value={filters.local}
                  onChange={(e) => onFiltersChange({ ...filters, local: e.target.value })}
                  className="h-8 text-xs"
                >
                  <option value="Todas">Sucursales</option>
                  <option value="Entrada">Entrada</option>
                  <option value="Ruta 26">Ruta 26</option>
                  <option value="Colectora">Colectora</option>
                  <option value="Savio">Savio</option>
                </Select>
              </div>

              <nav className="flex-1 space-y-5 overflow-y-auto px-3 py-4">
                {NAV_GROUPS.map((group) => (
                  <div key={group.title}>
                    <div className="mb-1.5 px-3 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                      {group.title}
                    </div>
                    <div className="space-y-1">
                      {group.items.map((item) => {
                        const Icon = item.icon;
                        const active = activeModule === item.id;
                        return (
                          <button
                            key={item.id}
                            onClick={() => handleNav(item.id)}
                            className={cn(
                              'flex w-full items-center justify-between rounded-xl px-3 py-2.5 text-sm font-medium transition-all cursor-pointer',
                              active
                                ? 'bg-blue-600 text-white shadow-sm'
                                : 'text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800/70'
                            )}
                          >
                            <span className="flex items-center gap-2.5">
                              <Icon className="h-4 w-4" />
                              {item.label}
                            </span>
                            {item.id === 'requests' && pendingRequestsCount > 0 && (
                              <span className="rounded-full bg-amber-500/20 px-1.5 py-0.5 text-[10px] font-bold text-amber-500">
                                {pendingRequestsCount}
                              </span>
                            )}
                            {item.id === 'alerts' && alertCount > 0 && (
                              <span className="rounded-full bg-rose-500/20 px-1.5 py-0.5 text-[10px] font-bold text-rose-500">
                                {alertCount}
                              </span>
                            )}
                          </button>
                        );
                      })}
                    </div>
                  </div>
                ))}
              </nav>
            </motion.aside>
          </div>
        )}
      </AnimatePresence>

      {/* Sidebar Desktop */}
      <aside className="sticky top-0 hidden h-screen w-64 shrink-0 flex-col border-r border-slate-200/80 bg-white/90 backdrop-blur-md lg:flex dark:border-slate-800/80 dark:bg-[#0D111C]/95">
        <div className="flex items-center gap-3 border-b border-slate-200/80 px-5 py-4 dark:border-slate-800/80">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-blue-600 to-orange-500 font-extrabold text-white shadow-md shadow-blue-600/20">
            EL
          </div>
          <div className="min-w-0">
            <div className="truncate text-sm font-extrabold tracking-tight text-slate-900 dark:text-white">
              El Luchador
            </div>
            <div className="text-[11px] font-medium text-slate-500 dark:text-slate-400">
              RRHH · Etapa 1
            </div>
          </div>
        </div>

        <nav className="flex-1 space-y-6 overflow-y-auto px-3 py-4">
          {NAV_GROUPS.map((group) => (
            <div key={group.title}>
              <div className="mb-2 px-3 text-[11px] font-semibold uppercase tracking-wider text-slate-400 dark:text-slate-500">
                {group.title}
              </div>
              <div className="space-y-1">
                {group.items.map((item) => {
                  const Icon = item.icon;
                  const active = activeModule === item.id;
                  return (
                    <button
                      key={item.id}
                      onClick={() => onNavigate(item.id)}
                      className={cn(
                        'group flex w-full items-center justify-between rounded-xl px-3 py-2 text-sm font-medium transition-all cursor-pointer',
                        active
                          ? 'bg-blue-600 text-white shadow-sm shadow-blue-600/25'
                          : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900 dark:text-slate-400 dark:hover:bg-slate-800/70 dark:hover:text-white'
                      )}
                    >
                      <span className="flex items-center gap-2.5">
                        <Icon className={cn('h-4 w-4', active ? 'text-white' : 'text-slate-400 group-hover:text-slate-600 dark:group-hover:text-slate-200')} />
                        {item.label}
                      </span>
                      {item.id === 'requests' && pendingRequestsCount > 0 && (
                        <span
                          className={cn(
                            'rounded-full px-1.5 py-0.5 text-[10px] font-bold',
                            active ? 'bg-white/20 text-white' : 'bg-amber-500/15 text-amber-600 dark:text-amber-400'
                          )}
                        >
                          {pendingRequestsCount}
                        </span>
                      )}
                      {item.id === 'alerts' && alertCount > 0 && (
                        <span
                          className={cn(
                            'rounded-full px-1.5 py-0.5 text-[10px] font-bold',
                            active ? 'bg-white/20 text-white' : 'bg-rose-500/15 text-rose-600 dark:text-rose-400'
                          )}
                        >
                          {alertCount}
                        </span>
                      )}
                      {item.badge && (
                        <span
                          className={cn(
                            'rounded-md px-1.5 py-0.5 text-[10px] font-mono font-semibold',
                            active ? 'bg-white/20 text-white' : 'bg-blue-500/10 text-blue-600 dark:text-blue-400'
                          )}
                        >
                          {item.badge}
                        </span>
                      )}
                    </button>
                  );
                })}
              </div>
            </div>
          ))}
        </nav>

        <div className="border-t border-slate-200/80 p-3 dark:border-slate-800/80">
          <button
            type="button"
            onClick={() => onNavigate('agents')}
            className="group w-full rounded-xl border border-blue-500/20 bg-gradient-to-br from-blue-600/10 via-transparent to-orange-500/10 p-3 text-left transition-all hover:border-blue-500/40 hover:shadow-sm cursor-pointer"
          >
            <div className="flex items-center gap-2.5">
              <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-gradient-to-br from-blue-600 to-orange-500 text-xs font-extrabold text-white shadow-xs">
                <Bot className="h-3.5 w-3.5" />
              </div>
              <div className="min-w-0">
                <div className="text-xs font-bold text-slate-900 group-hover:text-blue-600 dark:text-white dark:group-hover:text-blue-400">
                  Consultale a Lucha
                </div>
                <div className="text-[11px] text-slate-500 dark:text-slate-400">
                  KPIs, turnos y gráficos al instante
                </div>
              </div>
            </div>
          </button>
        </div>
      </aside>

      {/* Main content */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Topbar en una sola línea limpia */}
        <header className="sticky top-0 z-30 flex flex-nowrap items-center justify-between gap-2 border-b border-slate-200/80 bg-white/80 px-4 py-2.5 backdrop-blur-md lg:px-6 dark:border-slate-800/80 dark:bg-[#090C14]/80">
          <div className="flex min-w-0 items-center gap-2">
            <button
              onClick={() => setMobileMenuOpen(true)}
              aria-label="Abrir menú"
              className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-slate-200 bg-white text-slate-700 lg:hidden dark:border-slate-800 dark:bg-slate-900 dark:text-slate-200 cursor-pointer"
            >
              <Menu className="h-4 w-4" />
            </button>

            <button
              onClick={onOpenCommand}
              className="flex h-9 shrink-0 items-center gap-2 rounded-xl border border-slate-200 bg-slate-50/80 px-2.5 text-xs text-slate-500 transition-colors hover:border-blue-400 hover:text-slate-900 dark:border-slate-800 dark:bg-slate-900/70 dark:text-slate-400 dark:hover:text-white cursor-pointer"
            >
              <Search className="h-3.5 w-3.5" />
              <span className="hidden xl:inline">Búsqueda rápida...</span>
              <kbd className="rounded border border-slate-200 bg-white px-1.5 py-0.5 font-mono text-[10px] dark:border-slate-700 dark:bg-slate-800">
                Ctrl K
              </kbd>
            </button>

            <div className="hidden items-center gap-1.5 md:flex">
              <Building2 className="h-3.5 w-3.5 shrink-0 text-slate-400" />
              <Select
                aria-label="Razón Social"
                value={filters.razon_social}
                onChange={(e) => {
                  const nextRs = e.target.value;
                  const allowedByRs: Record<string, string[]> = {
                    Misión: ['Entrada', 'Savio'],
                    'Il Comendatori': ['Ruta 26', 'Colectora'],
                  };
                  const allowed = allowedByRs[nextRs];
                  const nextLocal =
                    allowed && filters.local !== 'Todas' && !allowed.includes(filters.local)
                      ? 'Todas'
                      : filters.local;
                  onFiltersChange({ ...filters, razon_social: nextRs, local: nextLocal });
                }}
                className="h-9 max-w-[175px] text-xs"
              >
                <option value="Todas">Todas las Razones</option>
                <option value="Misión">Misión</option>
                <option value="Il Comendatori">Il Comendatori</option>
              </Select>

              <Select
                aria-label="Sucursal"
                value={filters.local}
                onChange={(e) => onFiltersChange({ ...filters, local: e.target.value })}
                className="h-9 max-w-[160px] text-xs"
              >
                <option value="Todas">Todas las Sucursales</option>
                {(filters.razon_social === 'Todas' || filters.razon_social === 'Misión') && (
                  <option value="Entrada">Suc. 1 Entrada</option>
                )}
                {(filters.razon_social === 'Todas' || filters.razon_social === 'Il Comendatori') && (
                  <option value="Ruta 26">Suc. 2 Ruta 26</option>
                )}
                {(filters.razon_social === 'Todas' || filters.razon_social === 'Il Comendatori') && (
                  <option value="Colectora">Suc. 3 Colectora</option>
                )}
                {(filters.razon_social === 'Todas' || filters.razon_social === 'Misión') && (
                  <option value="Savio">Suc. 4 Savio</option>
                )}
              </Select>
            </div>
          </div>

          <div className="flex shrink-0 items-center gap-2">
            {currentUser && (
              <div className="hidden items-center gap-2 rounded-xl border border-slate-200 bg-slate-50/90 px-2.5 py-1 text-left sm:flex dark:border-slate-800 dark:bg-slate-900/90">
                <div className="max-w-[175px] leading-tight">
                  <div className="truncate text-[11px] font-bold text-slate-900 dark:text-white" title={currentUserName || currentUser}>
                    {currentUserName || currentUser}
                  </div>
                  <div className="truncate text-[10px] text-slate-500 dark:text-slate-400" title={currentUser}>
                    {currentUser}
                  </div>
                </div>
              </div>
            )}

            <button
              onClick={() => setSettingsOpen(true)}
              title="Configuración (Tema, Privacidad, Correos y Sesión)"
              className="flex h-9 items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-2.5 text-xs font-medium text-slate-700 transition-colors hover:border-blue-400 hover:bg-slate-50 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-200 dark:hover:bg-slate-800 cursor-pointer"
            >
              <Settings className="h-4 w-4 text-slate-500 dark:text-slate-400" />
              <span className="hidden md:inline">Configuración</span>
            </button>
          </div>
        </header>

        {/* Modal de Configuración Sencillo */}
        <Drawer
          open={settingsOpen}
          onClose={() => setSettingsOpen(false)}
          title="Configuración de la Plataforma"
          subtitle="Preferencias visuales, cuenta activa y correos de administradores (Azure SQL)"
        >
          <div className="space-y-5">
            {/* Cuenta activa y cerrar sesión */}
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-slate-50/70 p-4 dark:border-slate-800 dark:bg-slate-900/60">
              <div>
                <div className="text-[11px] font-semibold uppercase text-slate-400">Usuario Conectado</div>
                <div className="mt-0.5 text-sm font-bold text-slate-900 dark:text-white">
                  {currentUserName || currentUser || 'Sesión local de desarrollo'}
                </div>
                {currentUser && (
                  <div className="text-xs text-slate-500 dark:text-slate-400">{currentUser}</div>
                )}
              </div>
              <a
                href="/.auth/logout?post_logout_redirect_uri=/"
                className="inline-flex items-center gap-1.5 rounded-xl bg-rose-500/15 px-3 py-2 text-xs font-semibold text-rose-600 transition-colors hover:bg-rose-500/25 dark:text-rose-400"
              >
                <LogOut className="h-3.5 w-3.5" />
                Cerrar sesión
              </a>
            </div>

            {/* Apariencia y Privacidad */}
            <div className="grid gap-3 sm:grid-cols-2">
              <button
                type="button"
                onClick={onToggleTheme}
                className="flex items-center justify-between rounded-xl border border-slate-200 p-3.5 text-left transition-colors hover:border-blue-400 dark:border-slate-800 cursor-pointer"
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
                  className="flex items-center justify-between rounded-xl border border-slate-200 p-3.5 text-left transition-colors hover:border-blue-400 dark:border-slate-800 cursor-pointer"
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

            {/* Rol de vista */}
            <div>
              <label className="mb-1.5 flex items-center gap-1.5 text-xs font-semibold text-slate-700 dark:text-slate-300">
                <Shield className="h-3.5 w-3.5 text-blue-500" />
                Perfil / Rol Operativo
              </label>
              <Select
                value={filters.role}
                onChange={(e) => onFiltersChange({ ...filters, role: e.target.value })}
                className="w-full"
              >
                <option value="Administrador General">Administrador General</option>
                <option value="Gerente de Recursos Humanos">Gerente de Recursos Humanos</option>
                <option value="Responsable de Sucursal">Responsable de Sucursal</option>
                <option value="Supervisor de Área">Supervisor de Área</option>
                <option value="Asesor Laboral / Auditor">Asesor Laboral / Auditor</option>
              </Select>
            </div>

            {/* Correos de Administradores (guardados en Azure SQL) */}
            <div className="space-y-3 rounded-xl border border-slate-200 p-4 dark:border-slate-800">
              <div className="flex items-center gap-2">
                <Mail className="h-4 w-4 text-blue-500" />
                <div>
                  <div className="text-xs font-bold text-slate-900 dark:text-white">
                    Correos de Administradores (Notificaciones y Alertas)
                  </div>
                  <div className="text-[11px] text-slate-500">
                    Se guardan en Azure SQL y reciben solicitudes nuevas y alertas prioritarias.
                  </div>
                </div>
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
                      title="Quitar correo"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                ))}
                {adminEmails.length === 0 && (
                  <div className="text-xs text-slate-500">Sin correos configurados aún.</div>
                )}
              </div>
            </div>

            {/* Envío Automático de Horarios Semanales (Excel con link válido 24h) */}
            <div className="space-y-3 rounded-xl border border-blue-500/25 bg-blue-500/[0.03] p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <div className="text-xs font-bold text-slate-900 dark:text-white">
                    Envío Automático de Horarios Semanales (Excel · Link 24h)
                  </div>
                  <div className="text-[11px] text-slate-500">
                    Genera un Excel por sucursal con los horarios y compañeros; el enlace expira a las 24 horas.
                  </div>
                </div>
                <label className="flex items-center gap-1.5 text-xs font-semibold cursor-pointer">
                  <input
                    type="checkbox"
                    checked={schedCfg.enabled}
                    onChange={(e) => setSchedCfg({ ...schedCfg, enabled: e.target.checked })}
                  />
                  {schedCfg.enabled ? 'Activo' : 'Pausado'}
                </label>
              </div>

              <div className="grid gap-3 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block text-[11px] font-medium text-slate-500">Día de envío (Hora AR)</label>
                  <Select
                    value={schedCfg.day_of_week}
                    onChange={(e) => setSchedCfg({ ...schedCfg, day_of_week: e.target.value })}
                    className="w-full text-xs"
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
                  <label className="mb-1 block text-[11px] font-medium text-slate-500">Hora Argentina (UTC-3)</label>
                  <Input
                    type="time"
                    value={schedCfg.hour_ar}
                    onChange={(e) => setSchedCfg({ ...schedCfg, hour_ar: e.target.value })}
                    className="text-xs"
                  />
                </div>
              </div>

              <div className="flex flex-wrap items-center gap-4 text-xs">
                <label className="flex items-center gap-1.5 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={schedCfg.channels?.email ?? true}
                    onChange={(e) =>
                      setSchedCfg({
                        ...schedCfg,
                        channels: { ...schedCfg.channels, email: e.target.checked },
                      })
                    }
                  />
                  Correo electrónico
                </label>
                <label className="flex items-center gap-1.5 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={schedCfg.channels?.whatsapp ?? false}
                    onChange={(e) =>
                      setSchedCfg({
                        ...schedCfg,
                        channels: { ...schedCfg.channels, whatsapp: e.target.checked },
                      })
                    }
                  />
                  WhatsApp (API Meta)
                </label>
              </div>

              <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  disabled={savingSched}
                  onClick={async () => {
                    setSavingSched(true);
                    try {
                      await api.updateScheduleDispatchSettings({
                        ...schedCfg,
                        usuario: auditUserLabel,
                      });
                      toast.success('Programación semanal guardada en Azure SQL');
                    } catch (err: any) {
                      toast.error(err.message || 'Error al guardar programación');
                    } finally {
                      setSavingSched(false);
                    }
                  }}
                >
                  {savingSched ? 'Guardando...' : 'Guardar Día y Hora'}
                </Button>

                <Button
                  type="button"
                  size="sm"
                  disabled={dispatchingSched}
                  onClick={async () => {
                    setDispatchingSched(true);
                    try {
                      const res = await api.dispatchWeeklySchedules({
                        usuario: auditUserLabel,
                      });
                      setLastDispatchLinks(res.branches || []);
                      toast.success(`Excel semanales generados (${(res.branches || []).length} sucursales · válidos 24h)`);
                    } catch (err: any) {
                      toast.error(err.message || 'No se pudo generar el envío semanal');
                    } finally {
                      setDispatchingSched(false);
                    }
                  }}
                >
                  {dispatchingSched ? 'Generando Excel...' : 'Generar y Enviar Ahora'}
                </Button>
              </div>

              {lastDispatchLinks.length > 0 && (
                <div className="space-y-1.5 rounded-lg border border-emerald-500/30 bg-emerald-500/10 p-2.5 text-[11px]">
                  <div className="font-bold text-emerald-700 dark:text-emerald-300">
                    Enlaces de descarga generados (expiran en 24 horas):
                  </div>
                  {lastDispatchLinks.map((b) => (
                    <div key={b.branch} className="flex items-center justify-between gap-2">
                      <span className="font-semibold">{b.branch} ({b.employees_count} pers.)</span>
                      <a
                        href={b.download_url}
                        target="_blank"
                        rel="noreferrer"
                        className="font-semibold text-blue-600 underline dark:text-blue-400"
                      >
                        Descargar Excel
                      </a>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </Drawer>

        {/* Page body */}
        <main className="mx-auto w-full max-w-[1440px] flex-1 p-4 lg:p-8">{children}</main>
      </div>
    </div>
  );
}
