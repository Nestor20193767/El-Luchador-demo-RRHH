import React, { Suspense, lazy, useEffect, useRef, useState } from 'react';
import { Toaster, toast } from 'sonner';
import { AppShell } from './components/layout/AppShell';
import { CommandPalette } from './components/layout/CommandPalette';
import { api } from './lib/api';
import { DashboardPage } from './pages/DashboardPage';
import { PublicRequestPage } from './pages/PublicRequestPage';
import type { Employee, GlobalFilters, ModuleId } from './types/rrhh';

const AgentsHubPage = lazy(() => import('./pages/AgentsHubPage').then((m) => ({ default: m.AgentsHubPage })));
const EmployeesPage = lazy(() => import('./pages/EmployeesPage').then((m) => ({ default: m.EmployeesPage })));
const HiringPage = lazy(() => import('./pages/HiringPage').then((m) => ({ default: m.HiringPage })));
const MonitorPage = lazy(() => import('./pages/MonitorPage').then((m) => ({ default: m.MonitorPage })));
const AlertsPage = lazy(() => import('./pages/OperationsPages').then((m) => ({ default: m.AlertsPage })));
const AuditPage = lazy(() => import('./pages/OperationsPages').then((m) => ({ default: m.AuditPage })));
const ProductivityPage = lazy(() => import('./pages/OperationsPages').then((m) => ({ default: m.ProductivityPage })));
const PayrollPage = lazy(() => import('./pages/PayrollPage').then((m) => ({ default: m.PayrollPage })));
const RequestsInboxPage = lazy(() => import('./pages/RequestsInboxPage').then((m) => ({ default: m.RequestsInboxPage })));
const SchedulePage = lazy(() => import('./pages/SchedulePage').then((m) => ({ default: m.SchedulePage })));
const VacationsPage = lazy(() => import('./pages/VacationsPage').then((m) => ({ default: m.VacationsPage })));

export default function App() {
  if (typeof window !== 'undefined' && window.location.pathname.startsWith('/solicitar')) {
    return (
      <>
        <Toaster position="bottom-right" richColors closeButton theme="dark" />
        <PublicRequestPage />
      </>
    );
  }

  const [activeModule, setActiveModule] = useState<ModuleId>('dashboard');
  const [darkMode, setDarkMode] = useState(true);
  const [anonymize, setAnonymize] = useState(false);
  const [commandOpen, setCommandOpen] = useState(false);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [employees, setEmployees] = useState<Employee[]>([]);
  const [selectedFromCommand, setSelectedFromCommand] = useState<Employee | null>(null);
  const [alertCount, setAlertCount] = useState(0);
  const [pendingRequestsCount, setPendingRequestsCount] = useState(0);
  const [currentUser, setCurrentUser] = useState<string>('');
  const [currentUserName, setCurrentUserName] = useState<string>('');
  const notifiedPopupRef = useRef(false);
  const [filters, setFilters] = useState<GlobalFilters>({
    razon_social: 'Todas',
    local: 'Todas',
    unidad: 'Todas',
    role: 'Administrador General',
  });

  useEffect(() => {
    document.documentElement.classList.toggle('dark', darkMode);
  }, [darkMode]);

  // Leer usuario autenticado de Azure Static Web Apps (/.auth/me) y registrar ingreso en SQL
  useEffect(() => {
    fetch('/.auth/me')
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => {
        const cp = data?.clientPrincipal;
        const userDetails: string = cp?.userDetails || '';
        if (userDetails) {
          const claims: { typ?: string; val?: string }[] = Array.isArray(cp?.claims) ? cp.claims : [];
          const nameClaim = claims.find((c) => c.typ === 'name' || c.typ?.endsWith('/name'))?.val;
          const fallbackName = userDetails
            .split('@')[0]
            .replace(/[._-]+/g, ' ')
            .replace(/\b\w/g, (ch) => ch.toUpperCase());
          const displayName = nameClaim || fallbackName;
          setCurrentUser(userDetails);
          setCurrentUserName(displayName);
          if (!sessionStorage.getItem('rrhh_login_logged')) {
            sessionStorage.setItem('rrhh_login_logged', '1');
            api
              .logAuditEvent({
                usuario: `${displayName} (${userDetails})`,
                seccion: 'Acceso',
                accion: 'Inició sesión en la plataforma',
                detalle: 'Ingreso autorizado con cuenta Microsoft.',
              })
              .catch(() => {});
          }
        }
      })
      .catch(() => {});
  }, []);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        setCommandOpen((prev) => !prev);
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, []);

  const refreshAlerts = () => {
    api
      .getAlerts(filters.local)
      .then((res) => {
        const active = res.items.filter((a) => a.estado !== 'Resuelto');
        setAlertCount(active.length);
        const altas = active.filter((a) => a.prioridad === 'Alta');
        if (altas.length > 0 && !notifiedPopupRef.current) {
          notifiedPopupRef.current = true;
          toast.warning(`Tienes ${altas.length} alertas prioritarias (vencimientos / solicitudes)`, {
            duration: 7000,
            action: {
              label: 'Ver Alertas',
              onClick: () => setActiveModule('alerts'),
            },
          });
        }
      })
      .catch(() => {});
    api
      .getRequests(filters.local, 'Pendiente')
      .then((res) => setPendingRequestsCount(res.pendientes || 0))
      .catch(() => {});
  };

  useEffect(() => {
    api
      .getEmployees(filters)
      .then((res) => setEmployees(res.items))
      .catch(() => {});
    refreshAlerts();
  }, [filters.razon_social, filters.local, filters.unidad, activeModule]);

  return (
    <>
      <Toaster position="bottom-right" richColors closeButton theme={darkMode ? 'dark' : 'light'} />
      <CommandPalette
        open={commandOpen}
        onClose={() => setCommandOpen(false)}
        onNavigate={(m) => setActiveModule(m)}
        onSelectEmployee={(emp) => {
          setSelectedFromCommand(emp);
          setActiveModule('employees');
        }}
        employees={employees}
      />

      <AppShell
        activeModule={activeModule}
        onNavigate={setActiveModule}
        filters={filters}
        onFiltersChange={setFilters}
        darkMode={darkMode}
        onToggleTheme={() => setDarkMode((d) => !d)}
        anonymize={anonymize}
        onToggleAnonymize={() => setAnonymize((a) => !a)}
        onOpenCommand={() => setCommandOpen(true)}
        alertCount={alertCount}
        pendingRequestsCount={pendingRequestsCount}
        currentUser={currentUser}
        currentUserName={currentUserName}
        settingsOpen={settingsOpen}
        onSettingsOpenChange={setSettingsOpen}
      >
        <Suspense fallback={<div className="p-8 text-center text-xs text-slate-500">Cargando módulo...</div>}>
        {activeModule === 'dashboard' && (
          <DashboardPage filters={filters} onNavigate={setActiveModule} />
        )}
        {activeModule === 'monitor' && (
          <MonitorPage filters={filters} anonymize={anonymize} />
        )}
        {activeModule === 'employees' && (
          <EmployeesPage
            filters={filters}
            anonymize={anonymize}
            initialSelected={selectedFromCommand}
            onClearInitial={() => setSelectedFromCommand(null)}
            onDataChanged={refreshAlerts}
          />
        )}
        {activeModule === 'hiring' && (
          <HiringPage
            filters={filters}
            employees={employees}
            onDataChanged={() => {
              api.getEmployees({}).then((res) => setEmployees(res.items)).catch(() => {});
              refreshAlerts();
            }}
          />
        )}
        {activeModule === 'schedule' && <SchedulePage filters={filters} employees={employees} />}
        {activeModule === 'requests' && (
          <RequestsInboxPage filters={filters} onCountChanged={refreshAlerts} />
        )}
        {activeModule === 'vacations' && (
          <VacationsPage filters={filters} onNavigate={setActiveModule} />
        )}
        {activeModule === 'payroll' && (
          <PayrollPage filters={filters} onNavigate={setActiveModule} />
        )}
        {activeModule === 'productivity' && <ProductivityPage filters={filters} />}
        {activeModule === 'alerts' && (
          <AlertsPage filters={filters} employees={employees} onAlertsChanged={refreshAlerts} />
        )}
        {activeModule === 'audit' && <AuditPage />}
        {activeModule === 'agents' && (
          <AgentsHubPage
            filters={filters}
            onNavigate={setActiveModule}
            onOpenSettings={() => setSettingsOpen(true)}
          />
        )}
        </Suspense>
      </AppShell>
    </>
  );
}
