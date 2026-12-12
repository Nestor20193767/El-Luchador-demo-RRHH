import React, { useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import { CheckCircle2, FileText, MapPin, Phone, Search, ShieldCheck, User } from 'lucide-react';
import { toast } from 'sonner';
import { api } from '../lib/api';
import { formatARS, formatDateAR } from '../lib/utils';
import type { Employee, GlobalFilters } from '../types/rrhh';
import { Badge, Button, Card, Drawer, Input, Skeleton } from '../components/ui/primitives';

export function EmployeesPage({
  filters,
  anonymize = false,
  initialSelected,
  onClearInitial,
}: {
  filters: GlobalFilters;
  anonymize?: boolean;
  initialSelected?: Employee | null;
  onClearInitial?: () => void;
}) {
  const [employees, setEmployees] = useState<Employee[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [selected, setSelected] = useState<Employee | null>(initialSelected || null);
  const [saving, setSaving] = useState(false);

  // Form state for Drawer
  const [form, setForm] = useState({
    cuil: '',
    domicilio: '',
    celular: '',
    art_aseguradora: '',
    art_poliza: '',
    obra_social: '',
    contacto_emergencia: '',
  });

  useEffect(() => {
    if (initialSelected) {
      setSelected(initialSelected);
      onClearInitial?.();
    }
  }, [initialSelected]);

  const load = () => {
    setLoading(true);
    api
      .getEmployees({ ...filters, search })
      .then((res) => setEmployees(res.items))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    const t = setTimeout(load, 180);
    return () => clearTimeout(t);
  }, [filters.razon_social, filters.local, filters.unidad, search]);

  useEffect(() => {
    if (selected) {
      setForm({
        cuil: selected.cuil === 'Sin registrar' ? '' : selected.cuil,
        domicilio: selected.domicilio === 'Sin registrar' ? '' : selected.domicilio,
        celular: selected.celular || '',
        art_aseguradora: selected.art_aseguradora === 'Sin registrar' ? '' : selected.art_aseguradora,
        art_poliza: selected.art_poliza === 'Sin registrar' ? '' : selected.art_poliza,
        obra_social: selected.obra_social === 'Sin registrar' ? '' : selected.obra_social,
        contacto_emergencia: selected.contacto_emergencia === 'Sin registrar' ? '' : selected.contacto_emergencia,
      });
    }
  }, [selected]);

  const handleSave = async (confirmarDomicilio = false) => {
    if (!selected) return;
    setSaving(true);
    try {
      const updated = await api.updateEmployee(selected.id, {
        ...form,
        confirmar_domicilio: confirmarDomicilio,
        rol: filters.role,
      });
      setSelected(updated);
      setEmployees((prev) => prev.map((e) => (e.id === updated.id ? updated : e)));
      toast.success(
        confirmarDomicilio
          ? `Domicilio confirmado para ${updated.nombre}`
          : `Legajo ${updated.id} actualizado correctamente`
      );
    } catch (err: any) {
      toast.error(err.message || 'No se pudo actualizar el legajo');
    } finally {
      setSaving(false);
    }
  };

  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <Badge variant="primary">Legajo Digital</Badge>
          <h1 className="mt-2 text-2xl font-extrabold tracking-tight text-slate-900 dark:text-white">
            Directorio y Fichas de Personal
          </h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            Haz clic en cualquier trabajador para abrir su ficha completa, cobertura ART y confirmación de domicilio.
          </p>
        </div>
        <div className="relative w-full sm:w-72">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
          <Input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Filtrar por nombre, DNI, rol..."
            className="pl-9"
          />
        </div>
      </div>

      <Card className="overflow-hidden">
        {/* Vista Mobile: Tarjetas limpias */}
        <div className="divide-y divide-slate-200/70 md:hidden dark:divide-slate-800/70">
          {loading
            ? Array.from({ length: 5 }).map((_, i) => (
                <div key={i} className="p-4">
                  <Skeleton className="h-16 w-full" />
                </div>
              ))
            : employees.map((emp) => (
                <button
                  key={emp.id}
                  type="button"
                  onClick={() => setSelected(emp)}
                  className="flex w-full items-center justify-between gap-3 p-4 text-left hover:bg-blue-50/50 dark:hover:bg-blue-500/10 cursor-pointer"
                >
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-[11px] font-bold text-blue-600 dark:text-blue-400">
                        {emp.id}
                      </span>
                      <span className="truncate text-sm font-bold text-slate-900 dark:text-white">
                        {anonymize ? `Trabajador ${emp.id}` : emp.nombre}
                      </span>
                    </div>
                    <div className="mt-1 text-xs text-slate-500">
                      {emp.local} · {emp.unidad_negocio} ({emp.rol})
                    </div>
                  </div>
                  <div className="shrink-0 text-right">
                    <div className="font-mono text-xs font-bold text-slate-900 dark:text-white">
                      {formatARS(emp.mensual_ars)}
                    </div>
                    <Badge variant="success" className="mt-1 text-[10px]">
                      {emp.dias_vacaciones_lct ?? '—'}d LCT
                    </Badge>
                  </div>
                </button>
              ))}
        </div>

        {/* Vista Desktop: Tabla */}
        <div className="hidden overflow-x-auto md:block">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50/80 text-xs font-semibold uppercase tracking-wider text-slate-500 dark:border-slate-800 dark:bg-slate-900/60 dark:text-slate-400">
              <tr>
                <th className="px-4 py-3">ID</th>
                <th className="px-4 py-3">Trabajador</th>
                <th className="px-4 py-3">Sucursal / Razón</th>
                <th className="px-4 py-3">Unidad / Puesto</th>
                <th className="px-4 py-3">Antigüedad</th>
                <th className="px-4 py-3">Vac. LCT</th>
                <th className="px-4 py-3 text-right">Mensual Ref.</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200/70 dark:divide-slate-800/70">
              {loading
                ? Array.from({ length: 8 }).map((_, i) => (
                    <tr key={i}>
                      <td colSpan={7} className="px-4 py-3">
                        <Skeleton className="h-8 w-full" />
                      </td>
                    </tr>
                  ))
                : employees.map((emp) => (
                    <tr
                      key={emp.id}
                      onClick={() => setSelected(emp)}
                      className="cursor-pointer transition-colors hover:bg-blue-50/60 dark:hover:bg-blue-500/10"
                    >
                      <td className="px-4 py-3 font-mono text-xs font-semibold text-blue-600 dark:text-blue-400">
                        {emp.id}
                      </td>
                      <td className="px-4 py-3">
                        <div className="font-semibold text-slate-900 dark:text-white">
                          {anonymize ? `Trabajador ${emp.id}` : emp.nombre}
                        </div>
                        <div className="text-xs text-slate-500 dark:text-slate-400">
                          DNI: {anonymize ? '••••••••' : emp.dni || 'Sin registrar'}
                        </div>
                      </td>
                      <td className="px-4 py-3">
                        <div className="font-medium text-slate-800 dark:text-slate-200">{emp.local}</div>
                        <div className="text-xs text-slate-500">{emp.razon_social}</div>
                      </td>
                      <td className="px-4 py-3">
                        <Badge variant="outline">{emp.unidad_negocio}</Badge>
                        <div className="mt-1 text-xs text-slate-500">{emp.rol}</div>
                      </td>
                      <td className="px-4 py-3 font-mono text-xs text-slate-700 dark:text-slate-300">
                        {emp.antiguedad_texto}
                      </td>
                      <td className="px-4 py-3">
                        <Badge variant="success">{emp.dias_vacaciones_lct ?? '—'} días</Badge>
                      </td>
                      <td className="px-4 py-3 text-right font-mono text-xs font-semibold tabular-nums text-slate-900 dark:text-white">
                        {formatARS(emp.mensual_ars)}
                      </td>
                    </tr>
                  ))}
            </tbody>
          </table>
        </div>
      </Card>

      {/* Drawer de Ficha del Trabajador */}
      <Drawer
        open={Boolean(selected)}
        onClose={() => setSelected(null)}
        title={selected?.nombre || ''}
        subtitle={
          selected ? `${selected.id} · ${selected.rol} · ${selected.local} (${selected.razon_social})` : ''
        }
      >
        {selected && (
          <div className="space-y-6">
            <div className="grid grid-cols-2 gap-3">
              <div className="rounded-xl border border-slate-200 p-3 dark:border-slate-800">
                <div className="text-[11px] uppercase text-slate-400">Fecha Ingreso</div>
                <div className="mt-1 font-mono text-sm font-semibold">{formatDateAR(selected.fecha_ingreso)}</div>
                <div className="text-xs text-slate-500">{selected.antiguedad_texto}</div>
              </div>
              <div className="rounded-xl border border-slate-200 p-3 dark:border-slate-800">
                <div className="text-[11px] uppercase text-slate-400">Vacaciones LCT</div>
                <div className="mt-1 font-mono text-sm font-semibold text-emerald-600 dark:text-emerald-400">
                  {selected.dias_vacaciones_lct ?? '—'} días corridos
                </div>
                <div className="text-xs text-slate-500">Edad: {selected.edad ?? '—'} años</div>
              </div>
            </div>

            <div className="space-y-3">
              <h3 className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-slate-500">
                <User className="h-3.5 w-3.5" /> Datos Personales y Contacto
              </h3>
              <div className="grid gap-3 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-500">CUIL</label>
                  <Input
                    value={form.cuil}
                    onChange={(e) => setForm({ ...form, cuil: e.target.value })}
                    placeholder="20-XXXXXXXX-X"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-500">Celular</label>
                  <Input
                    value={form.celular}
                    onChange={(e) => setForm({ ...form, celular: e.target.value })}
                    placeholder="+54 9 11..."
                  />
                </div>
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-500">Domicilio Actual</label>
                <div className="flex gap-2">
                  <Input
                    value={form.domicilio}
                    onChange={(e) => setForm({ ...form, domicilio: e.target.value })}
                    placeholder="Calle, número, localidad"
                  />
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    onClick={() => handleSave(true)}
                    disabled={saving}
                    title="Confirmar domicilio semestral"
                  >
                    <CheckCircle2 className="h-4 w-4 text-emerald-500" />
                    Confirmar
                  </Button>
                </div>
                <p className="mt-1 text-[11px] text-slate-500">
                  Última confirmación semestral:{' '}
                  <span className="font-mono">{formatDateAR(selected.ultima_confirmacion_domicilio)}</span>
                </p>
              </div>
            </div>

            <div className="space-y-3">
              <h3 className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-slate-500">
                <ShieldCheck className="h-3.5 w-3.5" /> Cobertura Médica y ART
              </h3>
              <div className="grid gap-3 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-500">Aseguradora ART</label>
                  <Input
                    value={form.art_aseguradora}
                    onChange={(e) => setForm({ ...form, art_aseguradora: e.target.value })}
                    placeholder="Ej. Prevención ART"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-500">Nro. Póliza ART</label>
                  <Input
                    value={form.art_poliza}
                    onChange={(e) => setForm({ ...form, art_poliza: e.target.value })}
                    placeholder="Ej. POL-2026-001"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-500">Obra Social</label>
                  <Input
                    value={form.obra_social}
                    onChange={(e) => setForm({ ...form, obra_social: e.target.value })}
                    placeholder="Ej. OSECAC"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-500">Contacto Emergencia</label>
                  <Input
                    value={form.contacto_emergencia}
                    onChange={(e) => setForm({ ...form, contacto_emergencia: e.target.value })}
                    placeholder="Nombre y teléfono"
                  />
                </div>
              </div>
            </div>

            <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 dark:border-slate-800 dark:bg-slate-900/60">
              <div className="flex items-center gap-2 text-xs font-bold text-slate-700 dark:text-slate-200">
                <FileText className="h-4 w-4 text-blue-500" />
                Resumen Remuneración & Costo Laboral
              </div>
              <div className="mt-3 grid grid-cols-2 gap-2 text-xs">
                <div className="text-slate-500">Mensual Referencia:</div>
                <div className="text-right font-mono font-semibold">{formatARS(selected.mensual_ars)}</div>
                <div className="text-slate-500">Cargas + ART + SAC:</div>
                <div className="text-right font-mono font-semibold">
                  {formatARS(
                    selected.costo_laboral.costo_total_mensual && selected.mensual_ars
                      ? selected.costo_laboral.costo_total_mensual - selected.mensual_ars
                      : null
                  )}
                </div>
                <div className="font-semibold text-slate-700 dark:text-slate-200">Costo Total Mensual:</div>
                <div className="text-right font-mono font-bold text-blue-600 dark:text-blue-400">
                  {formatARS(selected.costo_laboral.costo_total_mensual)}
                </div>
              </div>
            </div>

            <div className="flex justify-end gap-2 border-t border-slate-200 pt-4 dark:border-slate-800">
              <Button variant="outline" onClick={() => setSelected(null)}>
                Cerrar
              </Button>
              <Button onClick={() => handleSave(false)} disabled={saving}>
                {saving ? 'Guardando...' : 'Guardar Cambios'}
              </Button>
            </div>
          </div>
        )}
      </Drawer>
    </motion.div>
  );
}
