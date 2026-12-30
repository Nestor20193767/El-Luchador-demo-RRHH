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
  FileCheck2,
  Inbox,
  LayoutDashboard,
  Menu,
  Search,
  Settings,
  Scale,
  TrendingUp,
  Umbrella,
  UserPlus,
  Users,
  X,
} from 'lucide-react';
import { cn } from '../../lib/utils';
import type { GlobalFilters, ModuleId } from '../../types/rrhh';
import { OnboardingTour, TOUR_STORAGE_KEY } from '../OnboardingTour';
import { SettingsModal } from '../SettingsModal';
import { Select } from '../ui/primitives';

const NAV_GROUPS: {
  title: string;
  items: { id: ModuleId; label: string; icon: React.ElementType; badge?: string }[];
}[] = [
  {
    title: 'Operación RRHH',
    items: [
      { id: 'dashboard', label: 'Resumen Ejecutivo', icon: LayoutDashboard },
      { id: 'monitor', label: 'Documentación y habilitaciones', icon: FileCheck2 },
      { id: 'employees', label: 'Legajos Digitales', icon: Users },
      { id: 'hiring', label: 'Altas & Bajas', icon: UserPlus },
      { id: 'schedule', label: 'Planificación horaria', icon: CalendarDays },
      { id: 'requests', label: 'Solicitudes', icon: Inbox },
      { id: 'vacations', label: 'Vacaciones y ausentismo', icon: Umbrella },
      { id: 'payroll', label: 'Salarios & Anticipos', icon: CreditCard },
      { id: 'legal', label: 'Gestión legal', icon: Scale },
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
  settingsOpen: controlledSettingsOpen,
  onSettingsOpenChange,
  onSettingsChanged,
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
  settingsOpen?: boolean;
  onSettingsOpenChange?: (open: boolean) => void;
  onSettingsChanged?: () => void;
  children: React.ReactNode;
}) {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [internalSettingsOpen, setInternalSettingsOpen] = useState(false);
  const [tourOpen, setTourOpen] = useState(false);
  const settingsOpen = controlledSettingsOpen ?? internalSettingsOpen;
  const setSettingsOpen = (v: boolean) => {
    setInternalSettingsOpen(v);
    onSettingsOpenChange?.(v);
  };

  useEffect(() => {
    try {
      if (localStorage.getItem(TOUR_STORAGE_KEY) !== '1') {
        const t = setTimeout(() => setTourOpen(true), 600);
        return () => clearTimeout(t);
      }
    } catch {
      // ignore storage errors
    }
  }, []);

  const handleRazonSocialChange = (nextRs: string) => {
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
      <aside data-tour="nav" className="sticky top-0 hidden h-screen w-64 shrink-0 flex-col border-r border-slate-200 bg-white lg:flex dark:border-slate-800 dark:bg-[#0D111C]">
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

        {/* Filtros Globales Compactos en Sidebar (colapsables para no duplicar ruido con Topbar; respaldo 100% disponible para Windows antiguos) */}
        <details className="group border-b border-slate-200/80 bg-slate-50/60 px-3 py-2 dark:border-slate-800/80 dark:bg-[#0A0E18]">
          <summary className="flex cursor-pointer list-none items-center justify-between gap-1 text-[11px] font-semibold text-slate-500 hover:text-slate-800 dark:text-slate-400 dark:hover:text-slate-200">
            <span className="flex items-center gap-1.5 truncate">
              <Building2 className="h-3.5 w-3.5 shrink-0 text-blue-500" />
              <span className="truncate">
                {filters.local !== 'Todas'
                  ? filters.local
                  : filters.razon_social !== 'Todas'
                  ? filters.razon_social
                  : 'Ámbito: Todas'}
              </span>
            </span>
            <span className="shrink-0 text-[10px] font-bold text-blue-500 group-open:hidden">Filtrar</span>
            <span className="hidden shrink-0 text-[10px] font-bold text-slate-400 group-open:inline">Ocultar</span>
          </summary>
          <div className="mt-2 space-y-1.5">
            <Select
              aria-label="Razón Social lateral"
              value={filters.razon_social}
              onChange={(e) => handleRazonSocialChange(e.target.value)}
              className="h-8 w-full text-xs"
            >
              <option value="Todas">Todas las Razones</option>
              <option value="Misión">Misión (Azul)</option>
              <option value="Il Comendatori">Il Comendatori (Naranja)</option>
            </Select>
            <Select
              aria-label="Sucursal lateral"
              value={filters.local}
              onChange={(e) => onFiltersChange({ ...filters, local: e.target.value })}
              className="h-8 w-full text-xs"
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
        </details>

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

        <div className="border-t border-slate-200/80 p-3 dark:border-slate-800/80" data-tour="lucha">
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
        {/* Topbar blindado para Windows antiguos (fondo sólido + flex-wrap) + gesto móvil en header */}
        <header
          onTouchStart={(e) => {
            (e.currentTarget as any)._touchStartY = e.touches[0]?.clientY ?? 0;
          }}
          onTouchEnd={(e) => {
            const startY = (e.currentTarget as any)._touchStartY ?? 0;
            const endY = e.changedTouches[0]?.clientY ?? 0;
            if (startY > 0 && endY - startY > 36) {
              onOpenCommand();
            }
          }}
          className="sticky top-0 z-30 flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 bg-white px-4 py-2.5 lg:px-6 dark:border-slate-800 dark:bg-[#090C14]"
        >
          <div className="flex min-w-0 items-center gap-2">
            <button
              data-tour="mobile-menu"
              onClick={() => setMobileMenuOpen(true)}
              aria-label="Abrir menú"
              className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-slate-200 bg-white text-slate-700 lg:hidden dark:border-slate-800 dark:bg-slate-900 dark:text-slate-200 cursor-pointer"
            >
              <Menu className="h-4 w-4" />
            </button>

            <button
              data-tour="search"
              onClick={onOpenCommand}
              title="Buscar trabajador o sección (en celular también podés deslizar hacia abajo desde esta barra)"
              className="flex h-9 shrink-0 items-center gap-2 rounded-xl border border-slate-200 bg-slate-50 px-2.5 text-xs text-slate-600 transition-colors hover:border-blue-400 hover:text-slate-900 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300 dark:hover:text-white cursor-pointer"
            >
              <Search className="h-3.5 w-3.5" />
              <span className="md:hidden font-medium">Buscar</span>
              <span className="hidden xl:inline">Búsqueda rápida...</span>
              <kbd className="hidden md:inline-block rounded border border-slate-200 bg-white px-1.5 py-0.5 font-mono text-[10px] dark:border-slate-700 dark:bg-slate-800">
                Ctrl K
              </kbd>
            </button>

            <div data-tour="filters" className="hidden items-center gap-1.5 md:flex">
              <Building2 className="h-3.5 w-3.5 shrink-0 text-slate-400" />
              <Select
                aria-label="Razón Social"
                value={filters.razon_social}
                onChange={(e) => handleRazonSocialChange(e.target.value)}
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
              data-tour="settings"
              onClick={() => setSettingsOpen(true)}
              title="Configuración (Tema, Privacidad, Correos, Instrucciones y Sesión)"
              className="flex h-9 items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-2.5 text-xs font-medium text-slate-700 transition-colors hover:border-blue-400 hover:bg-slate-50 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-200 dark:hover:bg-slate-800 cursor-pointer"
            >
              <Settings className="h-4 w-4 text-slate-500 dark:text-slate-400" />
              <span className="hidden md:inline">Configuración</span>
            </button>
          </div>
        </header>

        {/* Barra de Filtros Globales siempre visible en Móvil (< md) */}
        <div
          data-tour="mobile-filters"
          className="flex items-center gap-2 border-b border-slate-200/80 bg-white/90 px-3 py-2 md:hidden dark:border-slate-800/80 dark:bg-[#0D111C]/95"
        >
          <Building2 className="h-3.5 w-3.5 shrink-0 text-slate-400" />
          <Select
            aria-label="Razón Social móvil"
            value={filters.razon_social}
            onChange={(e) => handleRazonSocialChange(e.target.value)}
            className="h-8 flex-1 text-xs"
          >
            <option value="Todas">Todas Razones</option>
            <option value="Misión">Misión</option>
            <option value="Il Comendatori">Il Comendatori</option>
          </Select>
          <Select
            aria-label="Sucursal móvil"
            value={filters.local}
            onChange={(e) => onFiltersChange({ ...filters, local: e.target.value })}
            className="h-8 flex-1 text-xs"
          >
            <option value="Todas">Todas Sucursales</option>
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

        {/* Ventana Emergente de Configuración Completa (6 pestañas) */}
        <SettingsModal
          open={settingsOpen}
          onClose={() => setSettingsOpen(false)}
          darkMode={darkMode}
          onToggleTheme={onToggleTheme}
          anonymize={anonymize}
          onToggleAnonymize={onToggleAnonymize}
          filters={filters}
          onFiltersChange={onFiltersChange}
          currentUser={currentUser}
          currentUserName={currentUserName}
          onNavigate={onNavigate}
          onSettingsChanged={onSettingsChanged}
          onStartTour={() => {
            setSettingsOpen(false);
            setTimeout(() => setTourOpen(true), 180);
          }}
        />

        {/* Burbujas de Instrucciones / Tour Guiado */}
        <OnboardingTour open={tourOpen} onClose={() => setTourOpen(false)} />

        {/* Page body */}
        <main data-tour="main" className="mx-auto w-full max-w-[1440px] flex-1 p-3 sm:p-4 lg:p-8">{children}</main>
      </div>
    </div>
  );
}
