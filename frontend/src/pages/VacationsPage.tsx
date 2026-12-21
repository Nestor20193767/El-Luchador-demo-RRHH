import React, { useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import { ArrowRight, Umbrella } from 'lucide-react';
import { api } from '../lib/api';
import { formatARS, formatDateAR } from '../lib/utils';
import type { GlobalFilters, ModuleId, VacationBalance, VacationRequest } from '../types/rrhh';
import { Badge, Button, Card, Skeleton } from '../components/ui/primitives';
import { VacationMonth } from '../components/VacationMonth';
import { toast } from 'sonner';

export function VacationsPage({
  filters,
  onNavigate,
}: {
  filters: GlobalFilters;
  onNavigate: (m: ModuleId) => void;
}) {
  const [solicitudes, setSolicitudes] = useState<VacationRequest[]>([]);
  const [saldos, setSaldos] = useState<VacationBalance[]>([]);
  const [loading, setLoading] = useState(true);

  const [revision,setRevision]=useState(0);
  useEffect(() => {
    setLoading(true);
    api
      .getVacations(filters.local)
      .then((res) => {
        setSolicitudes(res.solicitudes);
        setSaldos(res.saldos);
      })
      .finally(() => setLoading(false));
  }, [filters.local,revision]);

  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <Badge variant="primary">Ley de Contrato de Trabajo N° 20.744</Badge>
          <h1 className="mt-2 text-2xl font-extrabold tracking-tight text-slate-900 dark:text-white">
            Saldos de Vacaciones LCT & Plus Vacacional
          </h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            Escala legal automática (14 / 21 / 28 / 35 días) y cálculo estimado de plus vacacional (base 25). Las solicitudes se pueden registrar desde el calendario o recibir desde Solicitudes.
          </p>
        </div>
        <Button size="sm" onClick={() => onNavigate('requests')}>
          Ir a Solicitudes <ArrowRight className="h-3.5 w-3.5" />
        </Button>
      </div>

      <VacationMonth key={revision} filters={filters} onChanged={()=>setRevision(r=>r+1)}/>
      {/* Historial de licencias aprobadas/registradas */}
      {solicitudes.length > 0 && (
        <Card className="p-5">
          <h3 className="mb-3 flex items-center gap-2 text-sm font-bold text-slate-900 dark:text-white">
            <Umbrella className="h-4 w-4 text-blue-500" /> Vacaciones y Licencias Registradas ({solicitudes.length})
          </h3>
          <div className="space-y-2">
            {solicitudes.map((s) => (
              <div
                key={s.id}
                className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200/80 p-3 dark:border-slate-800"
              >
                <div className="flex flex-wrap items-center gap-2 text-xs">
                  <span className="font-mono font-bold text-blue-600 dark:text-blue-400">{s.id}</span>
                  <span className="font-semibold text-slate-900 dark:text-white">{s.nombre}</span>
                  <Badge variant={s.estado === 'Aprobada' ? 'success' : 'warning'}>{s.estado}</Badge>{s.estado==='Pendiente'&&<div className="flex gap-1"><Button size="sm" variant="outline" onClick={async()=>{if(!window.confirm('¿Revisaste los posibles cruces de vacaciones y la cobertura?'))return;try{await api.resolveVacation(s.id,{estado:'Aprobada',rol:filters.role});setRevision(r=>r+1)}catch(e:any){toast.error(e.message)}}}>Aprobar</Button><Button size="sm" variant="outline" onClick={async()=>{try{await api.resolveVacation(s.id,{estado:'Rechazada',rol:filters.role});setRevision(r=>r+1)}catch(e:any){toast.error(e.message)}}}>Rechazar</Button></div>}
                  <span className="text-slate-500">
                    {s.tipo} · {formatDateAR(s.inicio)} al {formatDateAR(s.fin)} ({s.dias}d) · {s.local}
                  </span>
                </div>
              </div>
            ))}
          </div>
        </Card>
      )}

      {/* Matriz de saldos LCT */}
      <Card className="overflow-hidden">
        <div className="border-b border-slate-200 px-5 py-3.5 dark:border-slate-800">
          <h3 className="text-sm font-bold text-slate-900 dark:text-white">
            Matriz de Saldos LCT y Plus Vacacional Estimado
          </h3>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50/80 uppercase text-slate-500 dark:bg-slate-900/60">
              <tr>
                <th className="px-4 py-3">Empleado</th>
                <th className="px-4 py-3">Sucursal</th>
                <th className="px-4 py-3">Antigüedad</th>
                <th className="px-4 py-3 text-center">Escala LCT</th>
                <th className="px-4 py-3 text-center">Tomados</th>
                <th className="px-4 py-3 text-center">Saldo</th>
                <th className="px-4 py-3 text-right">Plus Est.</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200/70 dark:divide-slate-800/70">
              {loading
                ? Array.from({ length: 5 }).map((_, i) => (
                    <tr key={i}>
                      <td colSpan={7} className="px-4 py-3">
                        <Skeleton className="h-7 w-full" />
                      </td>
                    </tr>
                  ))
                : saldos.map((b) => (
                    <tr key={b.employee_id} className="hover:bg-slate-50/60 dark:hover:bg-slate-900/40">
                      <td className="px-4 py-2.5 font-semibold text-slate-900 dark:text-white">
                        {b.nombre}{' '}
                        <span className="font-mono text-[11px] font-normal text-slate-400">{b.employee_id}</span>
                      </td>
                      <td className="px-4 py-2.5 text-slate-600 dark:text-slate-300">{b.local}</td>
                      <td className="px-4 py-2.5 font-mono text-slate-500">{b.antiguedad_texto}</td>
                      <td className="px-4 py-2.5 text-center font-mono font-bold">{b.dias_lct}d</td>
                      <td className="px-4 py-2.5 text-center font-mono">{b.dias_tomados}d</td>
                      <td className="px-4 py-2.5 text-center">
                        <Badge variant="success">{b.saldo_disponible}d</Badge>
                      </td>
                      <td className="px-4 py-2.5 text-right font-mono font-semibold tabular-nums">
                        {formatARS(b.plus_vacacional_est)}
                      </td>
                    </tr>
                  ))}
            </tbody>
          </table>
        </div>
      </Card>
    </motion.div>
  );
}
