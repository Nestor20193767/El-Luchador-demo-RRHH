import {UserCheck} from 'lucide-react';
import type {AutoPlannerConfig} from '../types/planner';
import {Badge,Button} from './ui/primitives';

type EnableInput={locales:string[];fingerprints:Record<string,string>};

export function BulkRosterEnable({configs,busy,onEnable}:{configs:AutoPlannerConfig[];busy:boolean;onEnable:(payload:EnableInput)=>void}){
  const roster=configs.flatMap(c=>c.roster??[]);
  const pending=roster.filter(r=>r.estado==='pendiente');
  const blocked=roster.filter(r=>r.estado==='bloqueado').length;
  const excluded=roster.filter(r=>r.estado==='excluido').length;
  if(!configs.length)return null;
  const enable=()=>{
    if(!pending.length||busy)return;
    const scope=configs.length===1?configs[0].local:`${configs.length} sucursales seleccionadas`;
    if(!window.confirm(`¿Habilitar ${pending.length} trabajadores pendientes de ${scope} para generar horarios? Se mantienen bloqueados y excluidos. No se guardan turnos ni se cambia la situación laboral.`))return;
    onEnable({locales:configs.map(c=>c.local),fingerprints:Object.fromEntries(pending.map(r=>[r.employee_id,r.fingerprint]))});
  };
  return <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-900/40 p-3">
    <div className="space-y-1">
      <h3 className="font-semibold text-sm">Padrón operativo</h3>
      <div className="flex flex-wrap items-center gap-2 text-xs">
        <Badge variant="success">{configs.reduce((n,c)=>n+c.personal,0)} habilitados</Badge>
        <Badge variant={pending.length?'warning':'outline'}>{pending.length} por confirmar</Badge>
        {blocked>0&&<Badge variant="danger">{blocked} bloqueados</Badge>}
        {excluded>0&&<Badge variant="outline">{excluded} excluidos</Badge>}
      </div>
      <p className="text-xs text-slate-500">{pending.length?'Habilita de una vez a los trabajadores pendientes de las sucursales seleccionadas.':''}{blocked||excluded?' Los bloqueos y exclusiones se mantienen; revisalos en el padrón.':''}</p>
    </div>
    <Button disabled={busy||!pending.length} onClick={enable} size="sm"><UserCheck size={16}/> Habilitar a todos{pending.length>0?` (${pending.length})`:''}</Button>
  </div>;
}
