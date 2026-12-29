import React, { useEffect, useMemo, useState } from 'react';
import {
  AlertTriangle,
  Calculator,
  CheckCircle2,
  Clock,
  DollarSign,
  PlusCircle,
  UserX,
  XCircle,
} from 'lucide-react';
import { toast } from 'sonner';
import {EmployeeSelect} from './EmployeeSelect';
import { api } from '../lib/api';
import { formatARS, formatDateAR } from '../lib/utils';
import type { Employee, GlobalFilters } from '../types/rrhh';
import { Badge, Button, Card, Input, Select, Skeleton } from './ui/primitives';

const HORAS_MENSUALES_BASE = 200;

function isSundayISO(iso: string): boolean {
  if (!iso) return false;
  const d = new Date(iso + 'T12:00:00');
  return d.getDay() === 0;
}

export function AbsencesPanel({
  filters,
  employees,
}: {
  filters: GlobalFilters;
  employees: Employee[];
}) {
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [empId, setEmpId] = useState('');
  const [fecha, setFecha] = useState(() => new Date().toISOString().slice(0, 10));
  const [tipo, setTipo] = useState('Inasistencia');
  const [horas, setHoras] = useState('8');
  const [motivo, setMotivo] = useState('');
  const [certificate,setCertificate]=useState('Pendiente');
  const [review,setReview]=useState<any>(null);
  const [returnAt,setReturnAt]=useState('');
  const [reviewStatus,setReviewStatus]=useState('Pendiente');
  const [classification,setClassification]=useState('');
  const [reviewNote,setReviewNote]=useState('');
  const [jornadaCompleta,setJornadaCompleta] = useState(false);
  const [saving, setSaving] = useState(false);

  const load = () => {
    setLoading(true);
    api
      .getAbsences(filters)
      .then(setData)
      .catch(() => setData(null))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
  }, [filters.razon_social, filters.local]);

  useEffect(() => {
    if (!empId && employees.length > 0) setEmpId(employees[0].id);
  }, [employees.length, empId]);

  useEffect(() => {
    setHoras(isSundayISO(fecha) ? '6.5' : '8');
  }, [fecha]);

  const selectedEmp = useMemo(
    () => employees.find((e) => e.id === empId) || null,
    [employees, empId]
  );
  const valorHora = selectedEmp?.mensual_ars ? selectedEmp.mensual_ars / HORAS_MENSUALES_BASE : 0;
  const perdidaEstimada = valorHora * (Number(horas) || 0);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!empId) return;
    setSaving(true);
    try {
      await api.createAbsence({
        employee_id: empId,
        fecha,
        tipo,
        horas: Number(horas) || (isSundayISO(fecha) ? 6.5 : 8),
        motivo,
        certificado_estado:tipo==='Enfermedad'?certificate:undefined,
        jornada_completa:jornadaCompleta,
      });
      toast.success('Ausencia registrada y traducida a costo ARS');
      setMotivo('');setCertificate('Pendiente');
      load();
    } catch (err: any) {
      toast.error(err.message || 'No se pudo registrar la ausencia');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-5">
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card className="p-4">
          <div className="text-xs font-medium text-slate-500">Eventos registrados</div>
          <div className="mt-1 text-2xl font-extrabold text-slate-900 dark:text-white">
            {loading ? '—' : data?.total_eventos ?? 0}
          </div>
        </Card>
        <Card className="p-4">
          <div className="text-xs font-medium text-slate-500">Horas perdidas totales</div>
          <div className="mt-1 text-2xl font-extrabold text-amber-600 dark:text-amber-400">
            {loading ? '—' : `${data?.total_horas_perdidas ?? 0} h`}
          </div>
          <div className="text-[11px] text-slate-500">Lun–Sáb 8h · Domingos hasta 13:30 (6.5h)</div>
        </Card>
        <Card className="p-4">
          <div className="text-xs font-medium text-slate-500">Impacto económico (ARS)</div>
          <div className="mt-1 text-2xl font-extrabold text-rose-600 dark:text-rose-400">
            {loading ? '—' : formatARS(data?.total_costo_perdido_ars ?? 0)}
          </div>
          <div className="text-[11px] text-slate-500">Calculado por sueldo real / 200h</div>
        </Card>
        <Card className="p-4">
          <div className="text-xs font-medium text-slate-500">Semanas-persona equivalentes</div>
          <div className="mt-1 text-2xl font-extrabold text-slate-900 dark:text-white">
            {loading ? '—' : `${data?.semanas_equivalentes ?? 0} sem`}
          </div>
          <div className="text-[11px] text-slate-500">Base operativa 48h/semana</div>
        </Card>
      </div>

      <Card className="border-rose-500/20 bg-gradient-to-br from-rose-500/[0.03] to-transparent p-5">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <UserX className="h-4 w-4 text-rose-500" />
            <h2 className="text-sm font-bold text-slate-900 dark:text-white">
              Registrar Ausencia y Calcular Pérdida
            </h2>
          </div>
          <span className="text-xs text-slate-500">
            Domingo se pre-carga en 6.5h (hasta 13:30) · Lun–Sáb 8.0h
          </span>
        </div>

        <form onSubmit={handleSubmit} className="grid gap-3 md:grid-cols-12">
          <div className="md:col-span-4">
            <label className="mb-1 block text-xs font-medium text-slate-500">Trabajador</label>
            <EmployeeSelect value={empId} onChange={setEmpId} options={employees.map(e=>({id:e.id,label:e.nombre+' · '+e.local}))}/>
          </div>
          <div className="md:col-span-2">
            <label className="mb-1 block text-xs font-medium text-slate-500">Fecha</label>
            <Input type="date" value={fecha} onChange={(e) => setFecha(e.target.value)} className="text-xs" />
          </div>
          <div className="md:col-span-2">
            <label className="mb-1 block text-xs font-medium text-slate-500">Tipo</label>
            <Select value={tipo} onChange={(e) => setTipo(e.target.value)} className="w-full text-xs">
              <option value="Inasistencia">Inasistencia</option>
              <option value="Enfermedad">Enfermedad</option>
              <option value="ART">ART</option>
              <option value="Licencia">Licencia especial</option>
            </Select>
          </div>
          <div className="md:col-span-1">
            <label className="mb-1 block text-xs font-medium text-slate-500">Horas</label>
            <Input
              type="number"
              step="0.5"
              min="0.5"
              max="16"
              value={horas}
              onChange={(e) => setHoras(e.target.value)}
              className="text-xs"
            />
          </div>
          <div className="md:col-span-3 flex items-end gap-2">
            <div className="flex-1">
              <label className="mb-1 block text-xs font-medium text-slate-500">Motivo</label>
              <Input
                value={motivo}
                onChange={(e) => setMotivo(e.target.value)}
                placeholder="Ej. Aviso sin certificado"
                className="text-xs"
              />
            </div>
            <Button type="submit" disabled={saving || !empId} className="shrink-0">
              {saving ? 'Guardando...' : 'Registrar'}
            </Button>
          </div>
          {tipo==='Enfermedad'&&<label className="md:col-span-4 text-xs">Certificado médico<Select value={certificate} onChange={e=>setCertificate(e.target.value)}><option>Pendiente</option><option>Presentado</option><option>No presentado</option></Select></label>}
          <label className="md:col-span-12 flex gap-2 items-center text-xs text-slate-500"><input type="checkbox" checked={jornadaCompleta} onChange={e=>setJornadaCompleta(e.target.checked)}/> Ausencia de jornada completa: excluir del calendario. Si es parcial, requiere confirmar el intervalo.</label>
        </form>

        {selectedEmp && (
          <div className="mt-3 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white/80 px-4 py-2.5 text-xs dark:border-slate-800 dark:bg-slate-900/60">
            <div className="flex items-center gap-2 text-slate-600 dark:text-slate-300">
              <Calculator className="h-4 w-4 text-rose-500" />
              <span>
                Valor hora de <strong>{selectedEmp.nombre}</strong>:{' '}
                <strong>{formatARS(valorHora)}/h</strong>
              </span>
            </div>
            <div className="font-bold text-rose-600 dark:text-rose-400">
              Pérdida estimada por esta ausencia ({horas}h): {formatARS(perdidaEstimada)}
            </div>
          </div>
        )}
      </Card>

      <Card className="p-4 space-y-3">
        <h3 className="font-bold">Seguimiento de certificados médicos</h3>
        <p className="text-xs text-slate-500">Plazo operativo solicitado: 48 horas desde el regreso registrado (hora Argentina). Revisar con RRHH; no reclasifica ni aplica descuentos automáticamente. Adjunta el certificado en Documentos del legajo.</p>
        {(data?.items||[]).filter((r:any)=>r.fecha&&(r.tipo==='Enfermedad'||r.certificado_estado)).map((r:any)=><div key={r.id} className="flex flex-wrap items-center gap-2 text-xs border-b dark:border-slate-700 p-2"><b>{r.nombre}</b><span>{r.fecha} · {r.local}</span><Badge variant={r.certificado_estado==='Presentado'?'success':'warning'}>{r.certificado_estado||'Sin verificar'}</Badge><span>{r.certificado_limite?'Límite: '+r.certificado_limite.replace('T',' '):'Regreso pendiente'}</span><Button size="sm" variant="outline" onClick={()=>{setReview(r);setReturnAt(r.regreso||'');setReviewStatus(r.certificado_estado||'Pendiente');setClassification('');setReviewNote('')}}>Revisar</Button></div>)}
        {review&&<div className="rounded-lg border border-blue-500/40 p-3 space-y-2"><b>{review.nombre} · {review.fecha}</b><div className="grid gap-2 sm:grid-cols-2"><label className="text-xs">Regreso (AR)<Input type="datetime-local" value={returnAt} onChange={e=>setReturnAt(e.target.value)}/></label><label className="text-xs">Certificado<Select value={reviewStatus} onChange={e=>{setReviewStatus(e.target.value);setClassification('')}}><option>Pendiente</option><option>Presentado</option><option>No presentado</option></Select></label><label className="text-xs">Resolución administrativa<Select value={classification} onChange={e=>setClassification(e.target.value)}><option value="">Mantener tipo sin resolver</option>{reviewStatus==='Presentado'&&<option>Enfermedad</option>}{reviewStatus==='No presentado'&&<option>Inasistencia</option>}</Select></label><label className="text-xs">Motivo de revisión<Input value={reviewNote} onChange={e=>setReviewNote(e.target.value)}/></label></div><div className="flex gap-2"><Button disabled={saving||!!classification&&!reviewNote.trim()||classification==='Inasistencia'&&!returnAt} size="sm" onClick={async()=>{setSaving(true);try{await api.reviewAbsence(review.id,{certificado_estado:reviewStatus,regreso:returnAt||null,tipo_final:classification||null,observacion:reviewNote});setReview(null);load();toast.success('Revisión guardada')}catch(e:any){toast.error(e.message)}finally{setSaving(false)}}}>Guardar revisión</Button><Button variant="outline" size="sm" onClick={()=>setReview(null)}>Cerrar</Button></div></div>}
      </Card>
      <Card className="overflow-hidden">
        <div className="border-b border-slate-200 px-5 py-3.5 dark:border-slate-800">
          <h3 className="text-sm font-bold text-slate-900 dark:text-white">
            Ranking de Horas Perdidas y Costo en Pesos (ARS) por Trabajador
          </h3>
        </div>
        {loading ? (
          <div className="p-5">
            <Skeleton className="h-32 w-full" />
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-200 bg-slate-50/70 text-[11px] uppercase text-slate-500 dark:border-slate-800 dark:bg-slate-900/40">
                <tr>
                  <th className="px-4 py-2.5">Trabajador</th>
                  <th className="px-4 py-2.5">Sucursal / Razón</th>
                  <th className="px-4 py-2.5 text-right">Eventos</th>
                  <th className="px-4 py-2.5 text-right">Horas perdidas</th>
                  <th className="px-4 py-2.5 text-right">Valor hora</th>
                  <th className="px-4 py-2.5 text-right">Pérdida ARS</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                {(data?.ranking || []).map((r: any) => (
                  <tr key={r.employee_id} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/30">
                    <td className="px-4 py-2.5 font-semibold text-slate-900 dark:text-white">
                      {r.nombre}
                      <div className="text-[11px] font-normal text-slate-500">{r.unidad_negocio}</div>
                    </td>
                    <td className="px-4 py-2.5 text-slate-600 dark:text-slate-300">
                      {r.local} · <span className="text-slate-400">{r.razon_social}</span>
                    </td>
                    <td className="px-4 py-2.5 text-right">{r.eventos}</td>
                    <td className="px-4 py-2.5 text-right font-semibold text-amber-600 dark:text-amber-400">
                      {r.horas_perdidas} h
                    </td>
                    <td className="px-4 py-2.5 text-right text-slate-500">{formatARS(r.valor_hora_ars)}</td>
                    <td className="px-4 py-2.5 text-right font-bold text-rose-600 dark:text-rose-400">
                      {formatARS(r.costo_perdido_ars)}
                    </td>
                  </tr>
                ))}
                {(data?.ranking || []).length === 0 && (
                  <tr>
                    <td colSpan={6} className="px-4 py-6 text-center text-slate-500">
                      Sin ausencias registradas para este filtro.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
}

export function OvertimePanel({
  filters,
  employees,
}: {
  filters: GlobalFilters;
  employees: Employee[];
}) {
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [empId, setEmpId] = useState('');
  const [fecha, setFecha] = useState(() => new Date().toISOString().slice(0, 10));
  const [horas, setHoras] = useState('2');
  const [recargo, setRecargo] = useState<'50' | '100'>('50');
  const [justificacion, setJustificacion] = useState('');
  const [saving, setSaving] = useState(false);

  const load = () => {
    setLoading(true);
    api
      .getOvertime(filters)
      .then(setData)
      .catch(() => setData(null))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
  }, [filters.razon_social, filters.local]);

  useEffect(() => {
    if (!empId && employees.length > 0) setEmpId(employees[0].id);
  }, [employees.length, empId]);

  useEffect(() => {
    setRecargo(isSundayISO(fecha) ? '100' : '50');
  }, [fecha]);

  const selectedEmp = useMemo(
    () => employees.find((e) => e.id === empId) || null,
    [employees, empId]
  );
  const valorHoraBase = selectedEmp?.mensual_ars ? selectedEmp.mensual_ars / HORAS_MENSUALES_BASE : 0;
  const factor = recargo === '100' ? 2.0 : 1.5;
  const valorHoraExtra = valorHoraBase * factor;
  const costoTotal = valorHoraExtra * (Number(horas) || 0);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!empId) return;
    setSaving(true);
    try {
      await api.createOvertime({
        employee_id: empId,
        fecha,
        horas: Number(horas) || 1,
        recargo_pct: Number(recargo),
        justificacion,
        aprobar_directo: false,
      });
      toast.success('Solicitud de horas extra registrada con cálculo LCT Art. 201');
      setJustificacion('');
      load();
    } catch (err: any) {
      toast.error(err.message || 'No se pudo registrar las horas extra');
    } finally {
      setSaving(false);
    }
  };

  const handleStatus = async (id: number, estado: 'Aprobada' | 'Rechazada') => {
    try {
      await api.updateOvertimeStatus(id, estado);
      toast.success(`Hora extra marcada como ${estado}`);
      load();
    } catch (err: any) {
      toast.error(err.message || 'Error al actualizar estado');
    }
  };

  return (
    <div className="space-y-5">
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card className="p-4">
          <div className="text-xs font-medium text-slate-500">Horas extra aprobadas</div>
          <div className="mt-1 text-2xl font-extrabold text-blue-600 dark:text-blue-400">
            {loading ? '—' : `${data?.horas_aprobadas ?? 0} h`}
          </div>
        </Card>
        <Card className="p-4">
          <div className="text-xs font-medium text-slate-500">Solicitudes aprobadas</div>
          <div className="mt-1 text-2xl font-extrabold text-slate-900 dark:text-white">
            {loading ? '—' : data?.solicitudes_aprobadas ?? 0}
          </div>
          <div className="text-[11px] text-amber-500">{data?.pendientes ?? 0} pendientes</div>
        </Card>
        <Card className="p-4">
          <div className="text-xs font-medium text-slate-500">Costo total aprobado (ARS)</div>
          <div className="mt-1 text-2xl font-extrabold text-emerald-600 dark:text-emerald-400">
            {loading ? '—' : formatARS(data?.costo_aprobado_ars ?? 0)}
          </div>
          <div className="text-[11px] text-slate-500">Recargos LCT Art. 201 (+50% / +100%)</div>
        </Card>
        <Card className="p-4">
          <div className="text-xs font-medium text-slate-500">Equivalencia en Sueldos</div>
          <div className="mt-1 text-2xl font-extrabold text-amber-600 dark:text-amber-400">
            {loading
              ? '—'
              : `${(
                  (data?.costo_aprobado_ars ?? 0) /
                  Math.max(
                    1,
                    employees.reduce((acc, e) => acc + (e.mensual_ars || 0), 0) /
                      Math.max(1, employees.length)
                  )
                ).toFixed(2)} sueldos`}
          </div>
          <div className="text-[11px] text-slate-500">
            {data?.semanas_equivalentes ?? 0} sem-persona · Requiere aprobación previa
          </div>
        </Card>
      </div>

      <Card className="border-blue-500/25 bg-gradient-to-br from-blue-500/[0.04] to-transparent p-5">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <PlusCircle className="h-4 w-4 text-blue-500" />
            <h2 className="text-sm font-bold text-slate-900 dark:text-white">
              Registrar Horas Extra (Ley de Contrato de Trabajo Art. 201 · Argentina)
            </h2>
          </div>
          <Badge variant="primary">Cálculo automático +50% / +100%</Badge>
        </div>

        <form onSubmit={handleSubmit} className="grid gap-3 md:grid-cols-12">
          <div className="md:col-span-4">
            <label className="mb-1 block text-xs font-medium text-slate-500">Trabajador</label>
            <Select value={empId} onChange={(e) => setEmpId(e.target.value)} className="w-full text-xs">
              {employees.map((e) => (
                <option key={e.id} value={e.id}>
                  {e.id} · {e.nombre} ({e.local})
                </option>
              ))}
            </Select>
          </div>
          <div className="md:col-span-2">
            <label className="mb-1 block text-xs font-medium text-slate-500">Fecha</label>
            <Input type="date" value={fecha} onChange={(e) => setFecha(e.target.value)} className="text-xs" />
          </div>
          <div className="md:col-span-1">
            <label className="mb-1 block text-xs font-medium text-slate-500">Horas</label>
            <Input
              type="number"
              step="0.5"
              min="0.5"
              max="16"
              value={horas}
              onChange={(e) => setHoras(e.target.value)}
              className="text-xs"
            />
          </div>
          <div className="md:col-span-2">
            <label className="mb-1 block text-xs font-medium text-slate-500">Recargo LCT</label>
            <Select
              value={recargo}
              onChange={(e) => setRecargo(e.target.value as '50' | '100')}
              className="w-full text-xs"
            >
              <option value="50">+50% (Día hábil)</option>
              <option value="100">+100% (Sáb &gt;13h / Dom / Feriado)</option>
            </Select>
          </div>
          <div className="md:col-span-3 flex items-end gap-2">
            <div className="flex-1">
              <label className="mb-1 block text-xs font-medium text-slate-500">Justificación</label>
              <Input
                value={justificacion}
                onChange={(e) => setJustificacion(e.target.value)}
                placeholder="Ej. Pedido extraordinario"
                className="text-xs"
              />
            </div>
            <Button type="submit" disabled={saving || !empId} className="shrink-0">
              {saving ? 'Guardando...' : 'Solicitar'}
            </Button>
          </div>
        </form>

        {/* Widget Micro: Costo exacto de la hora extra del trabajador seleccionado */}
        {selectedEmp && (
          <div className="mt-4 grid gap-3 rounded-xl border border-blue-500/25 bg-white/90 p-3.5 sm:grid-cols-4 dark:bg-slate-900/75">
            <div>
              <div className="text-[11px] font-medium text-slate-500">Trabajador seleccionado</div>
              <div className="truncate text-xs font-bold text-slate-900 dark:text-white">
                {selectedEmp.nombre}
              </div>
              <div className="text-[11px] text-slate-500">
                Sueldo ref.: {formatARS(selectedEmp.mensual_ars || 0)}
              </div>
            </div>
            <div>
              <div className="text-[11px] font-medium text-slate-500">Valor hora normal</div>
              <div className="text-sm font-bold text-slate-800 dark:text-slate-200">
                {formatARS(valorHoraBase)}/h
              </div>
              <div className="text-[10px] text-slate-500">Base 200 h/mes</div>
            </div>
            <div>
              <div className="text-[11px] font-medium text-blue-600 dark:text-blue-400">
                Costo hora extra (+{recargo}%)
              </div>
              <div className="text-base font-extrabold text-blue-600 dark:text-blue-400">
                {formatARS(valorHoraExtra)}/h
              </div>
              <div className="text-[10px] text-slate-500">LCT Art. 201 ({factor}×)</div>
            </div>
            <div className="rounded-lg bg-emerald-500/10 px-3 py-1.5">
              <div className="flex items-center gap-1 text-[11px] font-medium text-emerald-700 dark:text-emerald-300">
                <DollarSign className="h-3.5 w-3.5" />
                Total estimado ({horas}h)
              </div>
              <div className="text-base font-extrabold text-emerald-700 dark:text-emerald-300">
                {formatARS(costoTotal)}
              </div>
            </div>
          </div>
        )}
      </Card>

      <Card className="overflow-hidden">
        <div className="border-b border-slate-200 px-5 py-3.5 dark:border-slate-800">
          <h3 className="text-sm font-bold text-slate-900 dark:text-white">
            Autorización y Registro de Horas Extra
          </h3>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-200 bg-slate-50/70 text-[11px] uppercase text-slate-500 dark:border-slate-800 dark:bg-slate-900/40">
              <tr>
                <th className="px-4 py-2.5">Fecha</th>
                <th className="px-4 py-2.5">Trabajador</th>
                <th className="px-4 py-2.5 text-right">Horas</th>
                <th className="px-4 py-2.5 text-right">Recargo</th>
                <th className="px-4 py-2.5 text-right">Costo ARS</th>
                <th className="px-4 py-2.5">Estado</th>
                <th className="px-4 py-2.5 text-right">Acción</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {(data?.items || []).map((item: any) => (
                <tr key={item.id} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/30">
                  <td className="px-4 py-2.5 font-mono">{formatDateAR(item.fecha)}</td>
                  <td className="px-4 py-2.5 font-semibold text-slate-900 dark:text-white">
                    {item.nombre}
                    <div className="text-[11px] font-normal text-slate-500">
                      {item.local} · {item.justificacion || 'Sin detalle'}
                    </div>
                  </td>
                  <td className="px-4 py-2.5 text-right font-semibold">{item.horas} h</td>
                  <td className="px-4 py-2.5 text-right">+{item.recargo_pct}%</td>
                  <td className="px-4 py-2.5 text-right font-bold text-emerald-600 dark:text-emerald-400">
                    {formatARS(item.costo_total_ars)}
                  </td>
                  <td className="px-4 py-2.5">
                    <Badge
                      variant={
                        item.estado === 'Aprobada'
                          ? 'success'
                          : item.estado === 'Rechazada'
                          ? 'danger'
                          : 'warning'
                      }
                    >
                      {item.estado}
                    </Badge>
                  </td>
                  <td className="px-4 py-2.5 text-right">
                    {item.estado === 'Pendiente' ? (
                      <div className="inline-flex gap-1.5">
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() => handleStatus(item.id, 'Aprobada')}
                          className="h-7 px-2 text-emerald-600"
                        >
                          <CheckCircle2 className="h-3.5 w-3.5" />
                        </Button>
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() => handleStatus(item.id, 'Rechazada')}
                          className="h-7 px-2 text-rose-600"
                        >
                          <XCircle className="h-3.5 w-3.5" />
                        </Button>
                      </div>
                    ) : (
                      <span className="text-slate-400">—</span>
                    )}
                  </td>
                </tr>
              ))}
              {(data?.items || []).length === 0 && (
                <tr>
                  <td colSpan={7} className="px-4 py-6 text-center text-slate-500">
                    No hay solicitudes de horas extra registradas aún.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}
