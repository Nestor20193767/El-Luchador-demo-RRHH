import React, { useEffect, useRef, useState } from 'react';
import { Toaster, toast } from 'sonner';
import { AppShell } from './components/layout/AppShell';
import { CommandPalette } from './components/layout/CommandPalette';
import { api } from './lib/api';
import { AgentsHubPage } from './pages/AgentsHubPage';
import { DashboardPage } from './pages/DashboardPage';
import { EmployeesPage } from './pages/EmployeesPage';
import { HiringPage } from './pages/HiringPage';
import { MonitorPage } from './pages/MonitorPage';
import { AlertsPage, AuditPage, ProductivityPage } from './pages/OperationsPages';
import { PayrollPage } from './pages/PayrollPage';
import { PublicRequestPage } from './pages/PublicRequestPage';
import { RequestsInboxPage } from './pages/RequestsInboxPage';
import { SchedulePage } from './pages/SchedulePage';
import { VacationsPage } from './pages/VacationsPage';
import type { Employee, GlobalFilters, ModuleId } from './types/rrhh';

export default function App() {
  if (typeof window !== 'undefined' && window.location.pathname.startsWith('/solicitar')) {
    return (
      <>
        <Toaster position="bottom-right" richColors theme="dark" />
        <PublicRequestPage />
      </>
    );
  }

  const [activeModule, setActiveModule] = useState<ModuleId>('dashboard');
  const [darkMode, setDarkMode] = useState(true);
  const [anonymize, setAnonymize] = useState(false);
  const [commandOpen, setCommandOpen] = useState(false);
  const [employees, setEmployees] = useState<Employee[]>([]);
  const [selectedFromCommand, setSelectedFromCommand] = useState<Employee | null>(null);
  const [alertCount, setAlertCount] = useState(0);
  const [pendingRequestsCount, setPendingRequestsCount] = useState(0);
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
      <Toaster position="bottom-right" richColors theme={darkMode ? 'dark' : 'light'} />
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
      >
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
        {activeModule === 'agents' && <AgentsHubPage filters={filters} />}
      </AppShell>
    </>
  );
}
