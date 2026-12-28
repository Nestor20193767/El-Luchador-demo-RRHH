import React, { useEffect, useMemo, useState } from 'react';
import { motion } from 'framer-motion';
import { RotateCcw, UserMinus, UserPlus, Users } from 'lucide-react';
import { toast } from 'sonner';
import { api } from '../lib/api';
import { formatARS, formatDateAR } from '../lib/utils';
import type { Employee, GlobalFilters } from '../types/rrhh';
import { Badge, Button, Card, Input, Select } from '../components/ui/primitives';
import { StaffDistributionCards } from '../components/StaffDistributionCards';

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

  // Form Alta (Contratar) — Identidad Argentina (1 o 2 nombres + 1 o 2 apellidos + apodo)
  const [primerNombre, setPrimerNombre] = useState('');
  const [segundoNombre, setSegundoNombre] = useState('');
  const [primerApellido, setPrimerApellido] = useState('');
  const [segundoApellido, setSegundoApellido] = useState('');
  const [apodo, setApodo] = useState('');
  const [dni, setDni] = useState('');
  const [cuil, setCuil] = useState('');
  const [fechaNacimiento, setFechaNacimiento] = useState('');
  const [celular, setCelular] = useState('');
  const [local, setLocal] = useState('Entrada');
  const [sucursalesAdicionales, setSucursalesAdicionales] = useState<string[]>([]);
  const [unidad, setUnidad] = useState('Carnicería');
  const [customUnit, setCustomUnit] = useState('');
  const [rol, setRol] = useState('');
  const [catalogUnits, setCatalogUnits] = useState<string[]>([
    'Carnicería',
    'Verdulería',
    'Cajas / Facturación',
    'Fiambrería',
    'Producción / Avícola',
    'Almacén',
    'Mantenimiento',
    'Reparto / Logística',
    'Administración y Dirección',
  ]);
  const [catalogRoles, setCatalogRoles] = useState<string[]>([
    'Repartidor',
    'Técnico de Mantenimiento',
    'Cortador',
    'Cajera / Cajero',
    'Verdulero',
    'Fiambrero',
    'Repositor',
    'Encargado de Sucursal',
  ]);

  useEffect(() => {
    api
      .getDynamicCatalogs()
      .then((res) => {
        if (Array.isArray(res.unidades) && res.unidades.length > 0) {
          setCatalogUnits((prev) => Array.from(new Set([...prev, ...res.unidades])));
        }
        if (Array.isArray(res.roles) && res.roles.length > 0) {
          setCatalogRoles((prev) => Array.from(new Set([...prev, ...res.roles])));
        }
      })
      .catch(() => {});
  }, [employees.length]);
  const [mensualArs, setMensualArs] = useState('1400000');
  const [fechaIngreso, setFechaIngreso] = useState(() => new Date().toISOString().slice(0, 10));
  const [experiencia, setExperiencia] = useState('');
  const [actividades, setActividades] = useState('');
  const [savingAlta, setSavingAlta] = useState(false);
  const ALL_BRANCHES = ['Entrada', 'Savio', 'Ruta 26', 'Colectora'];
  const toggleExtraBranch = (b: string) => {
    if (b === local) return;
    setSucursalesAdicionales((prev) => (prev.includes(b) ? prev.filter((x) => x !== b) : [...prev, b]));
  };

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
  const [aniosSimBaja, setAniosSimBaja] = useState('1');
  const [savingBaja, setSavingBaja] = useState(false);

  const selectedBajaEmp = useMemo(() => {
    const id = bajaEmpId || activeEmployees[0]?.id;
    return activeEmployees.find((e) => e.id === id) || null;
  }, [bajaEmpId, activeEmployees]);

  // Valorización estimada de liquidación final / despido según LCT Argentina
  const despidoCalc = useMemo(() => {
    const sueldo = Number(selectedBajaEmp?.mensual_ars || 0);
    const aniosReales =
      selectedBajaEmp?.antiguedad_anios && selectedBajaEmp.antiguedad_anios > 0
        ? Math.ceil(selectedBajaEmp.antiguedad_anios)
        : Math.max(0, Number(aniosSimBaja) || 0);

    const esSinCausa = motivoBaja === 'Despido sin causa';
    const indemnizacionAntiguedad = esSinCausa ? sueldo * aniosReales : 0;
    const preavisoMeses = !esSinCausa ? 0 : aniosReales >= 5 ? 2 : aniosReales >= 1 ? 1 : 0.5;
    const preavisoArs = sueldo * preavisoMeses;

    // Vacaciones no gozadas proporcionales (base 14d <=5a, 21d <=10a, 28d >10a)
    const diasLct = selectedBajaEmp?.dias_vacaciones_lct || (aniosReales >= 10 ? 28 : aniosReales >= 5 ? 21 : 14);
    const mesEgreso = Number((fechaEgreso || '2026-12-15').slice(5, 7)) || 12;
    const diasVacProp = Math.round((diasLct * mesEgreso) / 12);
    const vacacionesArs = Math.round((sueldo / 25) * diasVacProp);

    // SAC proporcional del semestre en curso
    const mesesSemestre = mesEgreso > 6 ? mesEgreso - 6 : mesEgreso;
    const sacPropArs = Math.round((sueldo * 0.5 * mesesSemestre) / 6);

    const totalArs = indemnizacionAntiguedad + preavisoArs + vacacionesArs + sacPropArs;
    return {
      sueldo,
      aniosReales,
      indemnizacionAntiguedad,
      preavisoMeses,
      preavisoArs,
      diasVacProp,
      vacacionesArs,
      sacPropArs,
      totalArs,
    };
  }, [selectedBajaEmp, motivoBaja, fechaEgreso, aniosSimBaja]);

  const razonAuto = local === 'Entrada' || local === 'Savio' ? 'Misión' : 'Il Comendatori';

  const handleHire = async (e: React.FormEvent) => {
    e.preventDefault();
    const nombres = `${primerNombre.trim()} ${segundoNombre.trim()}`.trim();
    const apellidos = `${primerApellido.trim()} ${segundoApellido.trim()}`.trim();
    const fullName = `${nombres} ${apellidos}`.trim();
    if (!fullName) return;
    const resolvedUnit = unidad === '__NEW__' ? customUnit.trim() : unidad;
    if (!resolvedUnit) {
      toast.error('Ingresa el nombre de la nueva unidad de negocio');
      return;
    }
    setSavingAlta(true);
    try {
      const res = await api.hireEmployee({
        nombre: fullName,
        primer_nombre: primerNombre.trim(),
        segundo_nombre: segundoNombre.trim(),
        primer_apellido: primerApellido.trim(),
        segundo_apellido: segundoApellido.trim(),
        nombres,
        apellidos,
        apodo: apodo.trim(),
        dni,
        cuil,
        fecha_nacimiento: fechaNacimiento || null,
        celular,
        local,
        sucursales_adicionales: sucursalesAdicionales.filter((b) => b !== local),
        unidad_negocio: resolvedUnit,
        rol: rol || 'Operario',
        mensual_ars: Number(mensualArs) || 0,
        fecha_ingreso: fechaIngreso,
        experiencia_previa: experiencia,
        actividades_responsabilidades: actividades,
        rol_usuario: filters.role,
      });
      toast.success(`Alta registrada: ${res.employee.nombre} (${res.employee.id})`);
      if (unidad === '__NEW__' && resolvedUnit) {
        setCatalogUnits((prev) => Array.from(new Set([...prev, resolvedUnit])));
        setUnidad(resolvedUnit);
        setCustomUnit('');
      }
      if (rol.trim()) {
        setCatalogRoles((prev) => Array.from(new Set([...prev, rol.trim()])));
      }
      setPrimerNombre('');
      setSegundoNombre('');
      setPrimerApellido('');
      setSegundoApellido('');
      setApodo('');
      setDni('');
      setCuil('');
      setFechaNacimiento('');
      setCelular('');
      setSucursalesAdicionales([]);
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

      <StaffDistributionCards employees={employees}/>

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
            {/* Sección dedicada de Nombres y Apellidos (1 o 2 nombres + 1 o 2 apellidos + apodo) */}
            <div className="rounded-xl border border-slate-200/80 bg-slate-50/70 p-3.5 dark:border-slate-800 dark:bg-slate-900/50">
              <div className="mb-2.5 flex flex-wrap items-center justify-between gap-2">
                <span className="text-xs font-bold text-slate-800 dark:text-slate-100">
                  Nombres y Apellidos (según DNI — 1 o 2 nombres y 1 o 2 apellidos)
                </span>
                {(primerNombre || primerApellido) && (
                  <Badge variant="primary">
                    {[primerNombre, segundoNombre, primerApellido, segundoApellido].filter(Boolean).join(' ')}
                    {apodo ? ` · “${apodo}”` : ''}
                  </Badge>
                )}
              </div>
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-500">Primer Nombre *</label>
                  <Input value={primerNombre} onChange={(e) => setPrimerNombre(e.target.value)} placeholder="Ej. Rubén" required />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-500">Segundo Nombre (opc.)</label>
                  <Input value={segundoNombre} onChange={(e) => setSegundoNombre(e.target.value)} placeholder="Ej. Sebastián" />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-500">Primer Apellido *</label>
                  <Input value={primerApellido} onChange={(e) => setPrimerApellido(e.target.value)} placeholder="Ej. Pérez" required />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-500">Segundo Apellido (opc.)</label>
                  <Input value={segundoApellido} onChange={(e) => setSegundoApellido(e.target.value)} placeholder="Ej. Gómez" />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-500">Apodo / Cómo le dicen</label>
                  <Input value={apodo} onChange={(e) => setApodo(e.target.value)} placeholder="Ej. Seba, Nico..." />
                </div>
              </div>
            </div>

            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-500">DNI</label>
                <Input value={dni} onChange={(e) => setDni(e.target.value)} placeholder="Ej. 35123456" />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-500">CUIL</label>
                <Input value={cuil} onChange={(e) => setCuil(e.target.value)} placeholder="20-XXXXXXXX-X" />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-500">Fecha de Nacimiento (para cumpleaños)</label>
                <Input type="date" value={fechaNacimiento} onChange={(e) => setFechaNacimiento(e.target.value)} />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-500">
                  Sucursal Base (Razón Social: {razonAuto})
                </label>
                <Select
                  value={local}
                  onChange={(e) => {
                    const next = e.target.value;
                    setLocal(next);
                    setSucursalesAdicionales((prev) => prev.filter((x) => x !== next));
                  }}
                  className="w-full"
                >
                  <option value="Entrada">Entrada (Misión)</option>
                  <option value="Savio">Savio (Misión)</option>
                  <option value="Ruta 26">Ruta 26 (Il Comendatori)</option>
                  <option value="Colectora">Colectora (Il Comendatori)</option>
                </Select>
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-500">Unidad de Negocio</label>
                <Select value={unidad} onChange={(e) => setUnidad(e.target.value)} className="w-full">
                  {catalogUnits.map((u) => (
                    <option key={u} value={u}>
                      {u}
                    </option>
                  ))}
                  <option value="__NEW__">+ Nueva unidad de negocio...</option>
                </Select>
                {unidad === '__NEW__' && (
                  <Input
                    value={customUnit}
                    onChange={(e) => setCustomUnit(e.target.value)}
                    placeholder="Nombre de la nueva área (se integrará en toda la app)"
                    className="mt-2"
                    required
                  />
                )}
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-500">Puesto / Rol (acepta nuevos puestos)</label>
                <Input
                  list="roles-sugeridos-alta"
                  value={rol}
                  onChange={(e) => setRol(e.target.value)}
                  placeholder="Ej. Repartidor, Mantenimiento, Cortador..."
                />
                <datalist id="roles-sugeridos-alta">
                  {catalogRoles.map((r) => (
                    <option key={r} value={r} />
                  ))}
                </datalist>
                <p className="mt-1 text-[10px] text-slate-400">
                  Los nuevos puestos y áreas se sincronizan automáticamente en Legajos, Filtros y Planificador.
                </p>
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

            {/* Cobertura Multisucursal (ej. Repartidor / Mantenimiento) */}
            <div className="rounded-xl border border-slate-200/80 bg-slate-50/70 p-3 dark:border-slate-800 dark:bg-slate-900/50">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <div className="text-xs font-semibold text-slate-700 dark:text-slate-200">
                    ¿Trabaja en más de una sucursal? (Opcional — Multisucursal)
                  </div>
                  <div className="text-[11px] text-slate-500">
                    Su sueldo y SAC imputan solo a la Sucursal Base ({local}), pero aparecerá en las demás sucursales seleccionadas.
                  </div>
                </div>
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  onClick={() => {
                    const others = ALL_BRANCHES.filter((b) => b !== local);
                    setSucursalesAdicionales((prev) => (prev.length === others.length ? [] : others));
                  }}
                >
                  {sucursalesAdicionales.length === ALL_BRANCHES.length - 1 ? 'Solo sucursal base' : 'Todas las sucursales'}
                </Button>
              </div>
              <div className="mt-2.5 flex flex-wrap gap-2">
                {ALL_BRANCHES.map((b) => {
                  const isBase = b === local;
                  const active = isBase || sucursalesAdicionales.includes(b);
                  return (
                    <button
                      key={b}
                      type="button"
                      disabled={isBase}
                      onClick={() => toggleExtraBranch(b)}
                      className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition-colors ${
                        isBase
                          ? 'bg-blue-600 text-white cursor-default'
                          : active
                          ? 'bg-emerald-600 text-white cursor-pointer'
                          : 'border border-slate-200 bg-white text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300 cursor-pointer'
                      }`}
                    >
                      {isBase ? `★ ${b} (Base)` : active ? `✓ ${b}` : `+ ${b}`}
                    </button>
                  );
                })}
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
              <Button type="submit" className="w-full sm:w-auto" disabled={savingAlta || (!primerNombre.trim() && !primerApellido.trim())}>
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
            <div className="grid gap-3 sm:grid-cols-4">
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
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-500">
                  Años antigüedad {selectedBajaEmp?.antiguedad_anios ? '(Legajo)' : '(Estimar)'}
                </label>
                <Input
                  type="number"
                  min="0"
                  max="40"
                  value={
                    selectedBajaEmp?.antiguedad_anios && selectedBajaEmp.antiguedad_anios > 0
                      ? Math.ceil(selectedBajaEmp.antiguedad_anios)
                      : aniosSimBaja
                  }
                  disabled={Boolean(selectedBajaEmp?.antiguedad_anios && selectedBajaEmp.antiguedad_anios > 0)}
                  onChange={(e) => setAniosSimBaja(e.target.value)}
                />
              </div>
            </div>

            {/* Valorizador Automático de Liquidación Final / Despido (LCT Argentina + Registración) */}
            {selectedBajaEmp && (
              <div className="rounded-xl border border-rose-500/30 bg-rose-500/[0.04] p-4 space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="text-xs font-bold text-slate-900 dark:text-white">
                    Valorización Estimada de Desvinculación (LCT Argentina) — {selectedBajaEmp.nombre}
                  </div>
                  <div className="flex flex-wrap items-center gap-1.5">
                    <Badge variant="outline">
                      {(selectedBajaEmp as any).situacion_registral || 'Pendiente de confirmar'}
                    </Badge>
                    <Badge variant="danger">Sueldo ref.: {formatARS(despidoCalc.sueldo)}</Badge>
                  </div>
                </div>
                {((selectedBajaEmp as any).situacion_registral === 'Informal (En negro)' ||
                  (selectedBajaEmp as any).situacion_registral === 'Mixto (Recibo + Adicional)') && (
                  <div className="rounded-lg border border-amber-500/40 bg-amber-500/10 px-3 py-2 text-[11px] text-amber-800 dark:text-amber-200">
                    <strong>Aviso Legal (LCT 20.744 / Ley Bases 27.742):</strong> El trabajador figura en situación{' '}
                    <strong>{(selectedBajaEmp as any).situacion_registral}</strong>. Aunque la Ley Bases derogó las multas automáticas de la Ley 24.013, ante reclamo laboral subsiste la obligación de indemnización Art. 245, preaviso sobre la remuneración real total, aportes retroactivos ante ARCA/AFIP y costas judiciales.
                  </div>
                )}
                <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
                  <div className="rounded-lg border border-slate-200/80 bg-white/80 p-2.5 dark:border-slate-800 dark:bg-slate-900/60">
                    <div className="text-[11px] text-slate-500">Indemnización (Art. 245)</div>
                    <div className="mt-0.5 font-mono text-sm font-bold text-slate-900 dark:text-white">
                      {formatARS(despidoCalc.indemnizacionAntiguedad)}
                    </div>
                    <div className="text-[10px] text-slate-500">{despidoCalc.aniosReales} año(s) × 1 sueldo</div>
                  </div>
                  <div className="rounded-lg border border-slate-200/80 bg-white/80 p-2.5 dark:border-slate-800 dark:bg-slate-900/60">
                    <div className="text-[11px] text-slate-500">Preaviso (Art. 232)</div>
                    <div className="mt-0.5 font-mono text-sm font-bold text-slate-900 dark:text-white">
                      {formatARS(despidoCalc.preavisoArs)}
                    </div>
                    <div className="text-[10px] text-slate-500">{despidoCalc.preavisoMeses} mes(es)</div>
                  </div>
                  <div className="rounded-lg border border-slate-200/80 bg-white/80 p-2.5 dark:border-slate-800 dark:bg-slate-900/60">
                    <div className="text-[11px] text-slate-500">Vacaciones no gozadas</div>
                    <div className="mt-0.5 font-mono text-sm font-bold text-slate-900 dark:text-white">
                      {formatARS(despidoCalc.vacacionesArs)}
                    </div>
                    <div className="text-[10px] text-slate-500">~{despidoCalc.diasVacProp} días prop.</div>
                  </div>
                  <div className="rounded-lg border border-slate-200/80 bg-white/80 p-2.5 dark:border-slate-800 dark:bg-slate-900/60">
                    <div className="text-[11px] text-slate-500">SAC Proporcional</div>
                    <div className="mt-0.5 font-mono text-sm font-bold text-slate-900 dark:text-white">
                      {formatARS(despidoCalc.sacPropArs)}
                    </div>
                    <div className="text-[10px] text-slate-500">Semestre en curso</div>
                  </div>
                  <div className="rounded-lg border border-rose-500/40 bg-rose-600/10 p-2.5">
                    <div className="text-[11px] font-semibold text-rose-600 dark:text-rose-400">
                      Costo Total Estimado
                    </div>
                    <div className="mt-0.5 font-mono text-base font-extrabold text-rose-600 dark:text-rose-400">
                      {formatARS(despidoCalc.totalArs)}
                    </div>
                    <div className="text-[10px] text-slate-500">Orientativo LCT</div>
                  </div>
                </div>
              </div>
            )}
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
