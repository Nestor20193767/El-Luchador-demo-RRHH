import React, { useEffect, useState } from 'react';
import { AnimatePresence, motion } from 'framer-motion';
import {
  Bell,
  Bot,
  CalendarDays,
  CreditCard,
  FileCheck2,
  Inbox,
  LayoutDashboard,
  Search,
  Scale,
  Sparkles,
  TrendingUp,
  Umbrella,
  Users,
} from 'lucide-react';
import type { Employee, ModuleId } from '../../types/rrhh';

const NAV_ITEMS: { id: ModuleId; label: string; desc: string; icon: React.ElementType }[] = [
  { id: 'dashboard', label: 'Resumen Ejecutivo', desc: 'KPIs, masa salarial y semáforo', icon: LayoutDashboard },
  { id: 'employees', label: 'Legajos Digitales', desc: 'Fichas, DNI, ART y domicilios', icon: Users },
  { id: 'schedule', label: 'Calendario & Turnos', desc: 'Feriados AR y cobertura mínima', icon: CalendarDays },
  { id: 'requests', label: 'Solicitudes', desc: 'Aprobación de feriados, horarios, vacaciones y anticipos', icon: Inbox },
  { id: 'vacations', label: 'Vacaciones y ausentismo', desc: 'Calendario de disponibilidad, saldos y plus vacacional', icon: Umbrella },
  { id: 'monitor', label: 'Documentación y habilitaciones', desc: 'Documentación y vencimientos', icon: FileCheck2 },
  { id: 'payroll', label: 'Remuneraciones & Anticipos', desc: 'Costo laboral, SAC y adelantos', icon: CreditCard },
  { id: 'legal', label: 'Gestión legal', desc: 'Expedientes, correspondencia y reservas', icon: Scale },
  { id: 'productivity', label: 'Productividad POS', desc: 'Preparado para Etapa 2 (Ventas)', icon: TrendingUp },
  { id: 'alerts', label: 'Centro de Alertas', desc: 'Notificaciones y WhatsApp Business', icon: Bell },
  { id: 'audit', label: 'Auditoría', desc: 'Trazabilidad completa de eventos', icon: FileCheck2 },
  { id: 'agents', label: 'Lucha · Asistente', desc: 'Consultale a Lucha sobre personal, costos y gráficos', icon: Bot },
];

export function CommandPalette({
  open,
  onClose,
  onNavigate,
  onSelectEmployee,
  employees,
}: {
  open: boolean;
  onClose: () => void;
  onNavigate: (id: ModuleId) => void;
  onSelectEmployee: (emp: Employee) => void;
  employees: Employee[];
}) {
  const [query, setQuery] = useState('');

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        if (open) onClose();
      } else if (e.key === 'Escape' && open) {
        onClose();
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [open, onClose]);

  useEffect(() => {
    if (!open) setQuery('');
  }, [open]);

  const q = query.trim().toLowerCase();
  const matchedNav = NAV_ITEMS.filter(
    (item) => !q || item.label.toLowerCase().includes(q) || item.desc.toLowerCase().includes(q)
  );
  const matchedEmployees = q
    ? employees
        .filter(
          (e) =>
            e.nombre.toLowerCase().includes(q) ||
            e.id.toLowerCase().includes(q) ||
            e.local.toLowerCase().includes(q) ||
            e.rol.toLowerCase().includes(q)
        )
        .slice(0, 6)
    : [];

  return (
    <AnimatePresence>
      {open && (
        <div className="fixed inset-0 z-50 flex items-start justify-center pt-[12vh] px-4">
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={onClose}
            className="fixed inset-0 bg-slate-950/60 backdrop-blur-xs"
          />
          <motion.div
            initial={{ opacity: 0, scale: 0.96, y: -8 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.96, y: -8 }}
            transition={{ duration: 0.15 }}
            className="relative z-10 w-full max-w-xl overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-2xl dark:border-slate-800 dark:bg-[#0F1524]"
          >
            <div className="flex items-center gap-3 border-b border-slate-200 px-4 py-3.5 dark:border-slate-800">
              <Search className="h-4 w-4 text-slate-400" />
              <input
                autoFocus
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Buscar módulo, empleado, sucursal o rol..."
                className="flex-1 bg-transparent text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none dark:text-white"
              />
              <kbd className="rounded-md border border-slate-200 bg-slate-100 px-1.5 py-0.5 text-[10px] font-mono text-slate-500 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-400">
                ESC
              </kbd>
            </div>

            <div className="max-h-[60vh] overflow-y-auto p-2">
              {matchedEmployees.length > 0 && (
                <div className="mb-2">
                  <div className="px-3 py-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                    Empleados
                  </div>
                  {matchedEmployees.map((emp) => (
                    <button
                      key={emp.id}
                      onClick={() => {
                        onSelectEmployee(emp);
                        onClose();
                      }}
                      className="flex w-full items-center justify-between rounded-xl px-3 py-2 text-left text-sm hover:bg-blue-50 dark:hover:bg-blue-500/10 cursor-pointer"
                    >
                      <div>
                        <div className="font-medium text-slate-900 dark:text-white">{emp.nombre}</div>
                        <div className="text-xs text-slate-500 dark:text-slate-400">
                          {emp.rol} · {emp.local} ({emp.unidad_negocio})
                        </div>
                      </div>
                      <span className="font-mono text-xs text-blue-600 dark:text-blue-400">{emp.id}</span>
                    </button>
                  ))}
                </div>
              )}

              <div>
                <div className="px-3 py-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                  Módulos de RRHH
                </div>
                {matchedNav.map((item) => {
                  const Icon = item.icon;
                  return (
                    <button
                      key={item.id}
                      onClick={() => {
                        onNavigate(item.id);
                        onClose();
                      }}
                      className="flex w-full items-center gap-3 rounded-xl px-3 py-2 text-left hover:bg-slate-100 dark:hover:bg-slate-800/70 cursor-pointer"
                    >
                      <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                        <Icon className="h-4 w-4" />
                      </div>
                      <div>
                        <div className="text-sm font-medium text-slate-900 dark:text-white">{item.label}</div>
                        <div className="text-xs text-slate-500 dark:text-slate-400">{item.desc}</div>
                      </div>
                    </button>
                  );
                })}
              </div>

              {matchedNav.length === 0 && matchedEmployees.length === 0 && (
                <div className="flex flex-col items-center justify-center py-8 text-center text-sm text-slate-500">
                  <Sparkles className="mb-2 h-5 w-5 text-slate-400" />
                  Sin resultados para &ldquo;{query}&rdquo;
                </div>
              )}
            </div>
          </motion.div>
        </div>
      )}
    </AnimatePresence>
  );
}
