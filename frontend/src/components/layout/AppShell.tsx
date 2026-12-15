import React, { useState } from 'react';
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
  Menu,
  Moon,
  Search,
  Shield,
  Sun,
  TrendingUp,
  Umbrella,
  UserPlus,
  Users,
  X,
} from 'lucide-react';
import { cn } from '../../lib/utils';
import type { GlobalFilters, ModuleId } from '../../types/rrhh';
import { Select } from '../ui/primitives';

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
  children: React.ReactNode;
}) {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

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
        {/* Topbar */}
        <header className="sticky top-0 z-30 flex flex-wrap items-center justify-between gap-3 border-b border-slate-200/80 bg-white/80 px-4 py-3 backdrop-blur-md lg:px-8 dark:border-slate-800/80 dark:bg-[#090C14]/80">
          <div className="flex flex-wrap items-center gap-2">
            <button
              onClick={() => setMobileMenuOpen(true)}
              aria-label="Abrir menú"
              className="flex h-9 w-9 items-center justify-center rounded-xl border border-slate-200 bg-white text-slate-700 lg:hidden dark:border-slate-800 dark:bg-slate-900 dark:text-slate-200 cursor-pointer"
            >
              <Menu className="h-4 w-4" />
            </button>

            <button
              onClick={onOpenCommand}
              className="flex h-9 items-center gap-2.5 rounded-xl border border-slate-200 bg-slate-50/80 px-3 text-xs text-slate-500 transition-colors hover:border-blue-400 hover:text-slate-900 dark:border-slate-800 dark:bg-slate-900/70 dark:text-slate-400 dark:hover:text-white cursor-pointer"
            >
              <Search className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">Búsqueda rápida...</span>
              <kbd className="rounded border border-slate-200 bg-white px-1.5 py-0.5 font-mono text-[10px] dark:border-slate-700 dark:bg-slate-800">
                Ctrl K
              </kbd>
            </button>

            <div className="hidden items-center gap-1.5 md:flex">
              <Building2 className="h-3.5 w-3.5 text-slate-400" />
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
                className="h-9 text-xs"
              >
                <option value="Todas">Todas las Razones</option>
                <option value="Misión">Misión (Entrada · Savio)</option>
                <option value="Il Comendatori">Il Comendatori (Colectora · Ruta 26)</option>
              </Select>

              <Select
                aria-label="Sucursal"
                value={filters.local}
                onChange={(e) => onFiltersChange({ ...filters, local: e.target.value })}
                className="h-9 text-xs"
              >
                <option value="Todas">
                  {filters.razon_social === 'Todas'
                    ? 'Todas las Sucursales'
                    : `Todas (${filters.razon_social})`}
                </option>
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

          <div className="flex items-center gap-2">
            <div className="hidden items-center gap-1.5 xl:flex">
              <Shield className="h-3.5 w-3.5 text-blue-500" />
              <Select
                aria-label="Rol RBAC"
                value={filters.role}
                onChange={(e) => onFiltersChange({ ...filters, role: e.target.value })}
                className="h-9 text-xs"
              >
                <option value="Administrador General">Admin General</option>
                <option value="Gerente de Recursos Humanos">Gerente RRHH</option>
                <option value="Responsable de Sucursal">Resp. Sucursal</option>
                <option value="Supervisor de Área">Supervisor Área</option>
                <option value="Asesor Laboral / Auditor">Auditor Laboral</option>
              </Select>
            </div>

            {onToggleAnonymize && (
              <button
                onClick={onToggleAnonymize}
                title={anonymize ? 'Mostrar nombres reales' : 'Modo Privacidad (ocultar nombres en presentaciones)'}
                className={cn(
                  'flex h-9 items-center gap-1.5 rounded-xl border px-2.5 text-xs font-medium transition-colors cursor-pointer',
                  anonymize
                    ? 'border-amber-500/40 bg-amber-500/15 text-amber-600 dark:text-amber-300'
                    : 'border-slate-200 bg-white text-slate-600 hover:bg-slate-100 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300 dark:hover:bg-slate-800'
                )}
              >
                {anonymize ? <EyeOff className="h-3.5 w-3.5" /> : <Eye className="h-3.5 w-3.5" />}
                <span className="hidden sm:inline">{anonymize ? 'Privado' : 'Nombres'}</span>
              </button>
            )}

            <button
              onClick={onToggleTheme}
              title={darkMode ? 'Cambiar a modo claro' : 'Cambiar a modo oscuro'}
              className="flex h-9 w-9 items-center justify-center rounded-xl border border-slate-200 bg-white text-slate-600 transition-colors hover:bg-slate-100 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300 dark:hover:bg-slate-800 cursor-pointer"
            >
              {darkMode ? <Sun className="h-4 w-4 text-amber-400" /> : <Moon className="h-4 w-4 text-slate-700" />}
            </button>

            {currentUser && (
              <div className="flex items-center gap-1.5 rounded-xl border border-slate-200 bg-slate-50/90 pl-2.5 pr-1 py-1 text-xs dark:border-slate-800 dark:bg-slate-900/90">
                <span className="max-w-[140px] truncate font-medium text-slate-700 dark:text-slate-200" title={currentUser}>
                  {currentUser}
                </span>
                <a
                  href="/.auth/logout?post_logout_redirect_uri=/"
                  title="Cerrar sesión"
                  className="flex h-7 items-center gap-1 rounded-lg bg-rose-500/10 px-2 text-[11px] font-semibold text-rose-600 transition-colors hover:bg-rose-500/20 dark:text-rose-400"
                >
                  <LogOut className="h-3.5 w-3.5" />
                  <span className="hidden sm:inline">Salir</span>
                </a>
              </div>
            )}
          </div>
        </header>

        {/* Page body */}
        <main className="mx-auto w-full max-w-[1440px] flex-1 p-4 lg:p-8">{children}</main>
      </div>
    </div>
  );
}
