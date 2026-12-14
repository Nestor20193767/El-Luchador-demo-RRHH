import React, { useMemo, useState } from 'react';
import { motion } from 'framer-motion';
import { RotateCcw, UserMinus, UserPlus, Users } from 'lucide-react';
import { toast } from 'sonner';
import { api } from '../lib/api';
import { formatARS, formatDateAR } from '../lib/utils';
import type { Employee, GlobalFilters } from '../types/rrhh';
import { Badge, Button, Card, Input, Select } from '../components/ui/primitives';

export function HiringPage({
  filters,
  employees,
  onDataChanged,
}: {
  filters: GlobalFilters;
  employees: Employee[];
  onDataChanged: () => void;
}) {
  const [tab, setTab] = useState<'alta' | 'baja' | 'historial'>('alta');

  // Form Alta (Contratar)
  const [nombre, setNombre] = useState('');
  const [dni, setDni] = useState('');
  const [cuil, setCuil] = useState('');
  const [celular, setCelular] = useState('');
  const [local, setLocal] = useState('Entrada');
  const [unidad, setUnidad] = useState('Carnicería');
  const [rol, setRol] = useState('');
  const [mensualArs, setMensualArs] = useState('1400000');
  const [fechaIngreso, setFechaIngreso] = useState(() => new Date().toISOString().slice(0, 10));
  const [experiencia, setExperiencia] = useState('');
  const [actividades, setActividades] = useState('');
  const [savingAlta, setSavingAlta] = useState(false);

  // Form Baja (Despedir / Desvincular)
  const activeEmployees = useMemo(
    () => employees.filter((e) => (e.estado_laboral || 'Activo') !== 'Desvinculado'),
    [employees]
  );
  const inactiveEmployees = useMemo(
    () => employees.filter((e) => e.estado_laboral === 'Desvinculado'),
    [employees]
  );

  const [bajaEmpId, setBajaEmpId] = useState('');
  const [fechaEgreso, setFechaEgreso] = useState(() => new Date().toISOString().slice(0, 10));
  const [motivoBaja, setMotivoBaja] = useState('Despido sin causa');
  const [obsBaja, setObsBaja] = useState('');
  const [savingBaja, setSavingBaja] = useState(false);

  const razonAuto = local === 'Entrada' || local === 'Savio' ? 'Misión' : 'Il Comendatori';

  const handleHire = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!nombre.trim()) return;
    setSavingAlta(true);
    try {
      const res = await api.hireEmployee({
        nombre,
        dni,
        cuil,
        celular,
        local,
        unidad_negocio: unidad,
        rol: rol || 'Operario',
        mensual_ars: Number(mensualArs) || 0,
        fecha_ingreso: fechaIngreso,
        experiencia_previa: experiencia,
        actividades_responsabilidades: actividades,
        rol_usuario: filters.role,
      });
      toast.success(`Alta registrada: ${res.employee.nombre} (${res.employee.id})`);
      setNombre('');
      setDni('');
      setCuil('');
      setCelular('');
      setRol('');
      setExperiencia('');
      setActividades('');
      onDataChanged();
    } catch (err: any) {
      toast.error(err.message || 'No se pudo registrar el alta');
    } finally {
      setSavingAlta(false);
    }
  };

  const handleTerminate = async (e: React.FormEvent) => {
    e.preventDefault();
    const targetId = bajaEmpId || activeEmployees[0]?.id;
    if (!targetId) return;
    setSavingBaja(true);
    try {
      await api.terminateEmployee(targetId, {
        fecha_egreso: fechaEgreso,
        motivo: motivoBaja,
        observaciones: obsBaja,
        rol_usuario: filters.role,
      });
      toast.success('Desvinculación registrada y reflejada en el padrón');
      setObsBaja('');
      setBajaEmpId('');
      onDataChanged();
    } catch (err: any) {
      toast.error(err.message || 'No se pudo registrar la baja');
    } finally {
      setSavingBaja(false);
    }
  };

  const handleReactivate = async (empId: string) => {
    try {
      await api.reactivateEmployee(empId, { rol_usuario: filters.role });
      toast.success('Trabajador reingresado y activado nuevamente');
      onDataChanged();
    } catch (err: any) {
      toast.error(err.message || 'No se pudo reactivar al trabajador');
    }
  };

  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="space-y-5">
      <div>
        <Badge variant="primary">Ciclo de Vida Laboral</Badge>
        <h1 className="mt-2 text-2xl font-extrabold tracking-tight text-slate-900 dark:text-white">
          Altas, Contrataciones & Bajas de Personal
        </h1>
        <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
          Da de alta nuevos trabajadores o gestiona desvinculaciones y reingresos con trazabilidad en Legajos, Turnos y Auditoría.
        </p>
      </div>

      <div className="grid gap-4 sm:grid-cols-3">
        <Card className="p-4">
          <div className="text-xs font-medium text-slate-500">Dotación Activa</div>
          <div className="mt-1 text-2xl font-extrabold text-emerald-600 dark:text-emerald-400">
            {activeEmployees.length}
          </div>
        </Card>
        <Card className="p-4">
          <div className="text-xs font-medium text-slate-500">Personal Desvinculado</div>
          <div className="mt-1 text-2xl font-extrabold text-rose-600 dark:text-rose-400">
            {inactiveEmployees.length}
          </div>
        </Card>
        <Card className="p-4">
          <div className="text-xs font-medium text-slate-500">Total en Padrón Histórico</div>
          <div className="mt-1 text-2xl font-extrabold text-slate-900 dark:text-white">
            {employees.length}
          </div>
        </Card>
      </div>

      <div className="flex flex-wrap gap-2 border-b border-slate-200 pb-3 dark:border-slate-800">
        {[
          { id: 'alta', label: 'Contratar Trabajador (Alta)', icon: UserPlus },
          { id: 'baja', label: 'Despedir / Dar de Baja', icon: UserMinus },
          { id: 'historial', label: `Desvinculados (${inactiveEmployees.length})`, icon: Users },
        ].map((t) => {
          const Icon = t.icon;
          return (
            <button
              key={t.id}
              type="button"
              onClick={() => setTab(t.id as any)}
              className={`flex items-center gap-1.5 rounded-xl px-3.5 py-2 text-xs font-semibold transition-all cursor-pointer ${
                tab === t.id
                  ? 'bg-blue-600 text-white shadow-sm'
                  : 'border border-slate-200 bg-white text-slate-600 hover:bg-slate-50 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300'
              }`}
            >
              <Icon className="h-3.5 w-3.5" />
              {t.label}
            </button>
          );
        })}
      </div>

      {tab === 'alta' && (
        <Card className="p-5">
          <form onSubmit={handleHire} className="space-y-4">
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-500">Nombre y Apellido *</label>
                <Input value={nombre} onChange={(e) => setNombre(e.target.value)} placeholder="Ej. Juan Pérez" required />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-500">DNI</label>
                <Input value={dni} onChange={(e) => setDni(e.target.value)} placeholder="Ej. 35123456" />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-500">CUIL</label>
                <Input value={cuil} onChange={(e) => setCuil(e.target.value)} placeholder="20-XXXXXXXX-X" />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-500">
                  Sucursal (Razón Social: {razonAuto})
                </label>
                <Select value={local} onChange={(e) => setLocal(e.target.value)} className="w-full">
                  <option value="Entrada">Entrada (Misión)</option>
                  <option value="Savio">Savio (Misión)</option>
                  <option value="Ruta 26">Ruta 26 (Il Comendatori)</option>
                  <option value="Colectora">Colectora (Il Comendatori)</option>
                </Select>
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-500">Unidad de Negocio</label>
                <Select value={unidad} onChange={(e) => setUnidad(e.target.value)} className="w-full">
                  <option value="Carnicería">Carnicería</option>
                  <option value="Verdulería">Verdulería</option>
                  <option value="Cajas / Facturación">Cajas / Facturación</option>
                  <option value="Fiambrería">Fiambrería</option>
                  <option value="Producción / Avícola">Producción / Avícola</option>
                  <option value="Administración">Administración</option>
                </Select>
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-500">Puesto / Rol</label>
                <Input value={rol} onChange={(e) => setRol(e.target.value)} placeholder="Ej. Cortador, Cajera" />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-500">Sueldo Mensual Ref. (ARS)</label>
                <Input type="number" value={mensualArs} onChange={(e) => setMensualArs(e.target.value)} />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-500">Fecha de Ingreso</label>
                <Input type="date" value={fechaIngreso} onChange={(e) => setFechaIngreso(e.target.value)} />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-500">Celular</label>
                <Input value={celular} onChange={(e) => setCelular(e.target.value)} placeholder="+54 9 11..." />
              </div>
            </div>

            <div className="grid gap-3 sm:grid-cols-2">
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-500">Experiencia Laboral Previa</label>
                <textarea
                  rows={3}
                  value={experiencia}
                  onChange={(e) => setExperiencia(e.target.value)}
                  placeholder="Experiencia previa del nuevo trabajador..."
                  className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs text-slate-900 outline-none focus:border-blue-500 dark:border-slate-800 dark:bg-slate-900/70 dark:text-slate-100"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-500">
                  Actividades y Responsabilidades (una por línea)
                </label>
                <textarea
                  rows={3}
                  value={actividades}
                  onChange={(e) => setActividades(e.target.value)}
                  placeholder="Ej. Armado de mostrador&#10;Atención al público"
                  className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs text-slate-900 outline-none focus:border-blue-500 dark:border-slate-800 dark:bg-slate-900/70 dark:text-slate-100"
                />
              </div>
            </div>

            <div className="flex justify-end">
              <Button type="submit" disabled={savingAlta || !nombre.trim()}>
                <UserPlus className="mr-1.5 h-4 w-4" />
                {savingAlta ? 'Registrando alta...' : 'Confirmar Contratación'}
              </Button>
            </div>
          </form>
        </Card>
      )}

      {tab === 'baja' && (
        <Card className="border-rose-500/25 p-5">
          <form onSubmit={handleTerminate} className="space-y-4">
            <div className="grid gap-3 sm:grid-cols-3">
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-500">Trabajador activo</label>
                <Select
                  value={bajaEmpId || activeEmployees[0]?.id || ''}
                  onChange={(e) => setBajaEmpId(e.target.value)}
                  className="w-full"
                >
                  {activeEmployees.map((e) => (
                    <option key={e.id} value={e.id}>
                      {e.id} · {e.nombre} ({e.local})
                    </option>
                  ))}
                </Select>
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-500">Fecha de Egreso</label>
                <Input type="date" value={fechaEgreso} onChange={(e) => setFechaEgreso(e.target.value)} />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-500">Motivo de Baja</label>
                <Select value={motivoBaja} onChange={(e) => setMotivoBaja(e.target.value)} className="w-full">
                  <option value="Despido sin causa">Despido sin causa</option>
                  <option value="Despido con causa">Despido con causa</option>
                  <option value="Renuncia voluntaria">Renuncia voluntaria</option>
                  <option value="Fin de período de prueba">Fin de período de prueba</option>
                  <option value="Mutuo acuerdo">Mutuo acuerdo</option>
                </Select>
              </div>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-500">Observaciones / Liquidación final</label>
              <textarea
                rows={3}
                value={obsBaja}
                onChange={(e) => setObsBaja(e.target.value)}
                placeholder="Detalle de la desvinculación, entrega de telegrama, liquidación..."
                className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs text-slate-900 outline-none focus:border-rose-500 dark:border-slate-800 dark:bg-slate-900/70 dark:text-slate-100"
              />
            </div>
            <div className="flex justify-end">
              <Button type="submit" disabled={savingBaja || activeEmployees.length === 0} className="bg-rose-600 hover:bg-rose-700">
                <UserMinus className="mr-1.5 h-4 w-4" />
                {savingBaja ? 'Procesando baja...' : 'Registrar Desvinculación'}
              </Button>
            </div>
          </form>
        </Card>
      )}

      {tab === 'historial' && (
        <Card className="overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50/80 uppercase text-slate-500 dark:bg-slate-900/60">
                <tr>
                  <th className="px-4 py-2.5">Trabajador</th>
                  <th className="px-4 py-2.5">Sucursal / Puesto</th>
                  <th className="px-4 py-2.5">Fecha Egreso</th>
                  <th className="px-4 py-2.5">Motivo</th>
                  <th className="px-4 py-2.5 text-right">Acción</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200/70 dark:divide-slate-800/70">
                {inactiveEmployees.map((emp: any) => (
                  <tr key={emp.id}>
                    <td className="px-4 py-2.5 font-semibold text-slate-900 dark:text-white">
                      {emp.nombre} <span className="font-mono text-[11px] text-slate-400">({emp.id})</span>
                    </td>
                    <td className="px-4 py-2.5 text-slate-500">
                      {emp.local} · {emp.rol} ({formatARS(emp.mensual_ars)})
                    </td>
                    <td className="px-4 py-2.5 font-mono">{formatDateAR(emp.fecha_egreso)}</td>
                    <td className="px-4 py-2.5 text-rose-500">{emp.motivo_baja || 'Desvinculado'}</td>
                    <td className="px-4 py-2.5 text-right">
                      <Button size="sm" variant="outline" onClick={() => handleReactivate(emp.id)}>
                        <RotateCcw className="mr-1 h-3.5 w-3.5" /> Reingresar
                      </Button>
                    </td>
                  </tr>
                ))}
                {inactiveEmployees.length === 0 && (
                  <tr>
                    <td colSpan={5} className="px-4 py-6 text-center text-slate-500">
                      No hay trabajadores desvinculados registrados.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </Card>
      )}
    </motion.div>
  );
}
