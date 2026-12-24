import React, { useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import { Activity, AlertTriangle, Clock, EyeOff, FileUp } from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api } from '../lib/api';
import type { GlobalFilters } from '../types/rrhh';
import { DocumentationPanel } from '../components/DocumentationPanel';
import { BulkDocumentUploadModal } from '../components/BulkDocumentUploadModal';
import { Badge, Button, Card, Skeleton, Input } from '../components/ui/primitives';

export function MonitorPage({
  filters,
  anonymize,
  section = 'documents',
  onDataChanged,
}: {
  filters: GlobalFilters;
  anonymize: boolean;
  section?: 'documents' | 'absence';
  onDataChanged?: () => void;
}) {
  const [absenteeism, setAbsenteeism] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const showAbsence = section === 'absence';
  const [mes,setMes]=useState('');
  const [site,setSite]=useState<any[]>([]);
  const [bulkOpen,setBulkOpen]=useState(false);
  const [docRev,setDocRev]=useState(0);
  useEffect(()=>{if(!showAbsence) api.getSiteExpirations().then(r=>setSite(r.items)).catch(()=>setSite([]))},[showAbsence]);

  useEffect(() => {
    if(!showAbsence){setLoading(false);setError('');return;}
    setLoading(true);setError('');
    let live=true;
    api.getAbsenteeismMonitor(filters,anonymize,mes||undefined)
      .then(a=>{if(live)setAbsenteeism(a)}).catch(e=>{if(live)setError(e.message)})
      .finally(()=>{if(live)setLoading(false)});
    return()=>{live=false};
  },[filters.razon_social,filters.local,filters.unidad,anonymize,mes,showAbsence]);

  if (showAbsence && error) return <Card className="p-4 text-rose-600 text-sm">{error}</Card>;
  if (showAbsence && (loading || !absenteeism)) {
    return (
      <div className="space-y-5">
        <Skeleton className="h-8 w-72" />
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
          {Array.from({ length: 5 }).map((_, i) => (
            <Skeleton key={i} className="h-24 w-full" />
          ))}
        </div>
        <div className="grid gap-4 lg:grid-cols-2">
          <Skeleton className="h-72 w-full" />
          <Skeleton className="h-72 w-full" />
        </div>
      </div>
    );
  }

  const hasAbsenceHistory=(absenteeism?.tendencia_mensual||[]).length>0;
  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant="primary">{showAbsence ? "Ausentismo" : "Documentación"}</Badge>
            <Badge variant="outline">Misión (Azul) · Il Comendatori (Naranja)</Badge>
            {anonymize && (
              <Badge variant="warning">
                <EyeOff className="h-3 w-3" /> Modo Privacidad Activo
              </Badge>
            )}
          </div>
          <h1 className="mt-2 text-2xl font-extrabold tracking-tight text-slate-900 dark:text-white">
            {showAbsence ? "Indicadores de ausentismo" : "Documentación y habilitaciones"}
          </h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            {showAbsence ? "Ranking con registros reales, motivos separados y comparación por sucursal." : "Control documental independiente de vacaciones y ausencias."}
          </p>
        </div>
        {!showAbsence && !anonymize && (
          <Button size="sm" onClick={() => setBulkOpen(true)}>
            <FileUp className="h-4 w-4" /> Carga masiva de archivos (Libretas / DNI)
          </Button>
        )}
      </div>

      {!showAbsence && (
        <BulkDocumentUploadModal
          open={bulkOpen}
          onClose={() => setBulkOpen(false)}
          role={filters.role}
          onUploaded={() => {
            setDocRev((v) => v + 1);
            onDataChanged?.();
          }}
        />
      )}

      {showAbsence && <>
      <div className="flex items-center gap-2"><span className="text-xs text-slate-500">Filtrar mes:</span><Input type="month" value={mes} onChange={e=>setMes(e.target.value)} className="w-40"/><button className="text-xs text-blue-600" onClick={()=>setMes('')}>Todos los meses</button><Badge variant={hasAbsenceHistory?"success":"warning"}>{hasAbsenceHistory?"Datos registrados (sin simulaciones)":"Sin registros reales en el período"}</Badge></div>
      {!hasAbsenceHistory&&<Card className="p-4 border-amber-300 dark:border-amber-500/30"><div className="flex gap-2 items-center"><AlertTriangle size={17} className="text-amber-500"/><b className="text-sm">Aún no hay registros reales de ausentismo para estos filtros</b></div><p className="mt-1 text-xs text-slate-500">Un período sin carga no significa asistencia perfecta. Los indicadores y rankings se mostrarán cuando se registren eventos reales.</p></Card>}
      {hasAbsenceHistory&&<>
      {/* KPIs de Ausentismo */}
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
        <Card className="p-4">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">Inasistencias</div>
          <div className="mt-1 font-mono text-2xl font-bold text-blue-600 dark:text-blue-400">
            {absenteeism.resumen.dias_inasistencia}d
          </div>
          <div className="text-[11px] text-slate-500">Sin mezclar Enfermedad/ART</div>
        </Card>
        <Card className="p-4">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">Enfermedad</div>
          <div className="mt-1 font-mono text-2xl font-bold text-amber-500">
            {absenteeism.resumen.dias_enfermedad}d
          </div>
          <div className="text-[11px] text-slate-500">Licencias médicas</div>
        </Card>
        <Card className="p-4">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">Licencia ART</div>
          <div className="mt-1 font-mono text-2xl font-bold text-rose-500">
            {absenteeism.resumen.dias_art}d
          </div>
          <div className="text-[11px] text-slate-500">Riesgos del trabajo</div>
        </Card>
        <Card className="p-4">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">Horas Estimadas</div>
          <div className="mt-1 font-mono text-2xl font-bold text-slate-900 dark:text-white">
            {absenteeism.resumen.horas_estimadas}h
          </div>
          <div className="text-[11px] text-slate-500">Base jornada conocida</div>
        </Card>
        <Card className="p-4">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">Equivalente (ETC)</div>
          <div className="mt-1 font-mono text-2xl font-bold text-violet-500">
            {absenteeism.resumen.etc_equivalente}
          </div>
          <div className="text-[11px] text-slate-500">Referencia anual orientativa</div>
        </Card>
      </div>

      {/* Gráficos */}
      <div className="grid gap-4 lg:grid-cols-2">
        <Card className="p-5">
          <div className="mb-3 flex items-center justify-between">
            <div>
              <h3 className="text-sm font-bold text-slate-900 dark:text-white">
                Top 10 Inasistencias por Razón Social
              </h3>
              <p className="text-xs text-slate-500">Azul: Misión · Naranja: Il Comendatori</p>
            </div>
            <Activity className="h-4 w-4 text-blue-500" />
          </div>
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={absenteeism.top10}
                layout="vertical"
                margin={{ top: 4, right: 16, left: 28, bottom: 0 }}
              >
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.15)" />
                <XAxis type="number" tick={{ fontSize: 11, fill: '#94a3b8' }} />
                <YAxis dataKey="nombre" type="category" width={125} tick={{ fontSize: 11, fill: '#94a3b8' }} />
                <Tooltip
                  cursor={{ fill: 'rgba(148, 163, 184, 0.12)' }}
                  contentStyle={{
                    backgroundColor: '#0f172a',
                    border: '1px solid #1e293b',
                    borderRadius: '12px',
                    color: '#f8fafc',
                    fontSize: '12px',
                  }}
                  labelStyle={{ color: '#f8fafc', fontWeight: 700 }}
                  itemStyle={{ color: '#60a5fa', fontWeight: 600 }}
                />
                <Bar dataKey="dias" name="Días inasistencia" radius={[0, 8, 8, 0]}>
                  {absenteeism.top10.map((entry: any, i: number) => (
                    <Cell
                      key={i}
                      fill={entry.razon_social === 'Misión' ? '#2563EB' : '#EA580C'}
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card className="p-5">
          <div className="mb-3 flex items-center justify-between">
            <div>
              <h3 className="text-sm font-bold text-slate-900 dark:text-white">
                Tendencia Mensual (Separada por Tipo)
              </h3>
              <p className="text-xs text-slate-500">Días-persona por mes: Inasistencia vs. Enfermedad vs. ART vs. Licencia</p>
            </div>
            <Clock className="h-4 w-4 text-slate-400" />
          </div>
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={absenteeism.tendencia_mensual} margin={{ top: 8, right: 12, left: -12, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.15)" />
                <XAxis dataKey="mes" tick={{ fontSize: 11, fill: '#94a3b8' }} />
                <YAxis tick={{ fontSize: 11, fill: '#94a3b8' }} />
                <Tooltip
                  cursor={{ fill: 'rgba(148, 163, 184, 0.12)' }}
                  contentStyle={{
                    backgroundColor: '#0f172a',
                    border: '1px solid #1e293b',
                    borderRadius: '12px',
                    color: '#f8fafc',
                    fontSize: '12px',
                  }}
                />
                <Legend wrapperStyle={{ fontSize: '11px' }} />
                <Bar dataKey="Inasistencia" fill="#2563EB" radius={[4, 4, 0, 0]} />
                <Bar dataKey="Enfermedad" fill="#F59E0B" radius={[4, 4, 0, 0]} />
                <Bar dataKey="ART" fill="#EF4444" radius={[4, 4, 0, 0]} /><Bar dataKey="Licencia" fill="#8B5CF6" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      <Card className="p-4"><h3 className="font-bold text-sm mb-2">Ausentismo por sucursal y motivo</h3><div className="overflow-x-auto"><table className="w-full text-xs text-left"><thead><tr><th>Sucursal</th><th>Razón social</th><th>Inasistencias</th><th>Enfermedad</th><th>ART</th><th>Licencias</th></tr></thead><tbody>{(absenteeism.por_sucursal||[]).map((r:any)=><tr key={r.local} className="border-t border-slate-200 dark:border-slate-700"><td>{r.local}</td><td>{r.razon_social}</td><td>{r.Inasistencia}</td><td>{r.Enfermedad}</td><td>{r.ART}</td><td>{r.Licencia}</td></tr>)}</tbody></table></div></Card>
      <Card className="p-4"><h3 className="font-bold text-sm mb-2">Ranking de inasistencias (hasta 100)</h3><div className="max-h-80 overflow-auto"><table className="w-full text-xs text-left"><thead><tr><th>Trabajador</th><th>Sucursal</th><th>Días</th><th>Horas</th></tr></thead><tbody>{(absenteeism.top100||[]).map((r:any)=><tr key={r.employee_id} className="border-t border-slate-200 dark:border-slate-700"><td>{r.nombre}</td><td>{r.local}</td><td>{r.dias}</td><td>{r.horas_estimadas}</td></tr>)}</tbody></table></div></Card>
      </>}
      </>}
      {!showAbsence && <>
      {site.filter(r=>filters.local==='Todas'||r.local===filters.local).length>0&&<Card className="p-4"><h3 className="font-bold text-sm">Vencimientos por sucursal</h3>{site.filter(r=>(filters.local==='Todas'||r.local===filters.local)&&(filters.razon_social==='Todas'||filters.razon_social==='Misión'&&['Entrada','Savio'].includes(r.local)||filters.razon_social==='Il Comendatori'&&['Ruta 26','Colectora'].includes(r.local))).map(r=><p className="text-xs py-1" key={r.local+r.control}>{r.local} · {r.control}: {r.fecha_vencimiento}{r.precision==='mes'?' (día pendiente)':''}</p>)}</Card>}
      <DocumentationPanel key={docRev} filters={filters} anonymize={anonymize} onDataChanged={onDataChanged}/>
      </>}
    </motion.div>
  );
}
