import type { LegalCase, LegalDetail, LegalCaseInput } from "../types/legal";
import type { LegajoQuality } from '../types/legajoQuality';
import type { SacBudgetResponse, SacMonthInput } from '../types/sacBudget';
import type { TrackingResponse, CaptureTargetInput, RegisterMovementInput, TrackingConcept } from '../types/provisionTracking';
import type { VacationPlanInput, VacationPlanResult } from '../types/vacationPlan';
import type { DocumentationResponse, DocumentControlInput } from '../types/documentation';
import type { PlannerWeek, TransferPreview, VacationCalendar, AutoPlannerConfig, AutoPlannerInput, AutoPlannerResult, AutoBatchResult } from '../types/planner';
import type {
  AdvanceItem,
  AlertItem,
  AuditEntry,
  Employee,
  GlobalFilters,
  KpiResponse,
  LaborProvisionsResponse,
  PaymentRules,
  PatronalProfilesResponse,
  PatronalProfile,
  LaborRates,
  ScheduleResponse,
  VacationBalance,
  VacationRequest,
} from '../types/rrhh';

const API_BASE = import.meta.env.VITE_API_BASE_URL || '';
// Vite's local /api proxy avoids a cross-site request from localhost:5173
// when the development API base is explicitly 127.0.0.1:8000.
const LEGAL_API_BASE = import.meta.env.DEV && ['localhost','127.0.0.1','[::1]'].includes(window.location.hostname) ? '' : API_BASE;
const apiBaseFor = (path:string) => path.startsWith('/api/v1/legal/') ? LEGAL_API_BASE : API_BASE;

export const LEGAL_KEY_STORAGE = 'rrhh_legal_access_key';
export const LEGAL_USER_STORAGE = 'rrhh_current_user_label';

export function getLegalAccessKey(): string {
  try { return sessionStorage.getItem(LEGAL_KEY_STORAGE) || ''; } catch { return ''; }
}
export function setLegalAccessKey(key: string) {
  try {
    if (key.trim()) sessionStorage.setItem(LEGAL_KEY_STORAGE, key.trim());
    else sessionStorage.removeItem(LEGAL_KEY_STORAGE);
  } catch { /* ignore storage restrictions */ }
}
export function clearLegalAccessKey() {
  try { sessionStorage.removeItem(LEGAL_KEY_STORAGE); } catch { /* ignore */ }
}
function legalHeaders(path: string): Record<string, string> {
  if (!path.startsWith('/api/v1/legal/')) return {};
  const h: Record<string, string> = {};
  const key = getLegalAccessKey();
  if (key) h['X-Legal-Access-Key'] = key;
  try {
    const u = sessionStorage.getItem(LEGAL_USER_STORAGE);
    if (u) h['X-Legal-User'] = u;
  } catch { /* ignore */ }
  return h;
}


function buildQuery(params: Record<string, string | number | undefined>) {
  const qs = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== '' && v !== 'Todas') {
      qs.set(k, String(v));
    }
  });
  const str = qs.toString();
  return str ? `?${str}` : '';
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${apiBaseFor(path)}${path}`, {
    headers: { 'Content-Type': 'application/json', ...legalHeaders(path), ...(init?.headers || {}) },
    ...init,
  });
  if (!res.ok) {
    const txt = await res.text();
    let detail = txt;
    try {
      const parsed = JSON.parse(txt);
      if (typeof parsed.detail === 'string') detail = parsed.detail;
    } catch { /* Non-JSON response: preserve its original text. */ }
    throw new Error(detail || `Error HTTP ${res.status}`);
  }
  return res.json();
}

export const api = {
  getLegalStatus: () => request<{mode:string;disabled:boolean;configured:boolean;requires_key:boolean;swa_auth:boolean;blob_storage:boolean}>('/api/v1/legal/status'),
  getLegalCases: (f:Partial<GlobalFilters>) => request<{items:LegalCase[]}>(`/api/v1/legal/cases${buildQuery({razon_social:f.razon_social,local:f.local})}`),
  getLegalCase: (id:string) => request<LegalDetail>(`/api/v1/legal/cases/${encodeURIComponent(id)}`),
  saveLegalCase: (payload:LegalCaseInput,id?:string) => request<LegalDetail>(`/api/v1/legal/cases${id?'/'+encodeURIComponent(id):''}`,{method:id?'PUT':'POST',body:JSON.stringify(payload)}),
  addLegalEvent: (id:string,payload:{tipo:string;fecha:string;detalle:string}) =>
    request<{id:string}>(`/api/v1/legal/cases/${encodeURIComponent(id)}/events`,{method:'POST',body:JSON.stringify(payload)}),
  uploadLegalAttachment: async (id:string,event:string,file:File) => {
    const data=new FormData();data.append('file',file);
    const path=`/api/v1/legal/cases/${encodeURIComponent(id)}/events/${encodeURIComponent(event)}/attachments`;
    const res=await fetch(`${LEGAL_API_BASE}${path}`,{method:'POST',headers:legalHeaders(path),body:data});
    if(!res.ok){const j=await res.json().catch(()=>null);throw new Error(j?.detail||'No se pudo guardar el adjunto.');}
    return res.json();
  },
  downloadLegalAttachment: async (id:string,doc:string,name:string) => {
    const path=`/api/v1/legal/cases/${encodeURIComponent(id)}/attachments/${encodeURIComponent(doc)}`;
    const res=await fetch(`${LEGAL_API_BASE}${path}`,{headers:legalHeaders(path)});
    if(!res.ok)throw new Error('No se pudo descargar este adjunto.');
    const url=URL.createObjectURL(await res.blob());const a=document.createElement('a');
    a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
  },
  addLegalTask: (id:string,payload:{tarea:string;fecha_limite:string}) => request<{ok:boolean}>(`/api/v1/legal/cases/${encodeURIComponent(id)}/tasks`,{method:'POST',body:JSON.stringify(payload)}),
  setLegalTask: (id:string,task:string,completada:boolean) => request<{ok:boolean}>(`/api/v1/legal/cases/${encodeURIComponent(id)}/tasks/${encodeURIComponent(task)}`,{method:'PUT',body:JSON.stringify({completada})}),
  addLegalMovement: (id:string,payload:{tipo:string;fecha:string;importe_ars:string;nota:string}) => request<{ok:boolean}>(`/api/v1/legal/cases/${encodeURIComponent(id)}/movements`,{method:'POST',body:JSON.stringify(payload)}),
  reverseLegalMovement: (id:string,movement:string,motivo:string) => request<{ok:boolean}>(`/api/v1/legal/cases/${encodeURIComponent(id)}/movements/${encodeURIComponent(movement)}/reverse`,{method:'POST',body:JSON.stringify({motivo})}),
  getPatronalProfiles: (id:string) => request<PatronalProfilesResponse>(`/api/v1/employees/${encodeURIComponent(id)}/patronal`),
  savePatronalProfile: (id:string,period:string,payload:Record<string,unknown>) =>
    request<{ok:boolean;perfil:PatronalProfile}>(`/api/v1/employees/${encodeURIComponent(id)}/patronal/${encodeURIComponent(period)}`,{method:'PUT',body:JSON.stringify(payload)}),
  getProvisionTracking: (mes:string) => request<TrackingResponse>(`/api/v1/provision-tracking${buildQuery({mes})}`),
  saveProvisionReconciliation: (payload:{id:string;local:string;concepto:TrackingConcept;fecha:string;saldo_externo_ars:string;saldo_sistema_centavos:number;nota:string}) =>
    request<unknown>('/api/v1/provision-tracking/conciliaciones',{method:'POST',body:JSON.stringify(payload)}),
  captureProvisionTarget: (payload:CaptureTargetInput) =>
    request<{ok:boolean;version:number}>('/api/v1/provision-tracking/objetivos',{method:'POST',body:JSON.stringify(payload)}),
  registerProvisionMovement: (payload:RegisterMovementInput) =>
    request<{ok:boolean;id:string}>('/api/v1/provision-tracking/movimientos',{method:'POST',body:JSON.stringify(payload)}),
  reverseProvisionMovement: (movementId:string, payload:{id:string;local:string;concepto:TrackingConcept;nota:string}) =>
    request<{ok:boolean;id:string}>(`/api/v1/provision-tracking/movimientos/${encodeURIComponent(movementId)}/revertir`,{method:'POST',body:JSON.stringify(payload)}),
  getPlannerWeek: (start?:string) => request<PlannerWeek>(`/api/v1/planner/week${buildQuery({start})}`),
  previewAutoBatch: (items:AutoPlannerInput[]) => request<AutoBatchResult>('/api/v1/planner/auto/batch/preview',{method:'POST',body:JSON.stringify({items})}),
  applyAutoBatch: (payload:{items:AutoPlannerInput[];token:string;confirmar:boolean;revisar_riesgos:boolean;solo_configuracion?:boolean}) =>
    request<{ok:boolean;cantidad:number;sucursales:number}>('/api/v1/planner/auto/batch/apply',{method:'POST',body:JSON.stringify(payload)}),
  getAutoPlannerConfig: (start:string,local:string) => request<AutoPlannerConfig>(`/api/v1/planner/auto/config${buildQuery({start,local})}`),
  reviewPlannerRoster: (payload:{local:string;employee_ids:string[];action:'confirmar'|'excluir'|'restablecer';motivo:string;fingerprints:Record<string,string>}) => request<{ok:boolean;cantidad:number}>('/api/v1/planner/auto/roster',{method:'POST',body:JSON.stringify(payload)}),
  enableAllPlannerRoster: (payload:{locales:string[];fingerprints:Record<string,string>}) =>
    request<{ok:boolean;cantidad:number;sucursales:Record<string,{roster:NonNullable<AutoPlannerConfig['roster']>;personal:number}>}>('/api/v1/planner/auto/roster/enable-all',{method:'POST',body:JSON.stringify(payload)}),
  previewAutoPlanner: (payload:AutoPlannerInput) => request<AutoPlannerResult>('/api/v1/planner/auto/preview',{method:'POST',body:JSON.stringify(payload)}),
  applyAutoPlanner: (payload:AutoPlannerInput & {token:string;confirmar:boolean;revisar_riesgos:boolean}) =>
    request<{ok:boolean;cantidad:number}>('/api/v1/planner/auto/apply',{method:'POST',body:JSON.stringify(payload)}),
  downloadAutoPlannerPdf: async (payload:AutoPlannerInput & {token:string}) => {
    const res=await fetch(`${API_BASE}/api/v1/planner/auto/pdf`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
    if(!res.ok)throw new Error(await res.text());
    const url=URL.createObjectURL(await res.blob());const a=document.createElement('a');
    a.href=url;a.download=`Propuesta_${payload.local}_${payload.start}.pdf`;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
  },
  savePlannerAssignment: (payload:Record<string,unknown>) => request<any>('/api/v1/planner/assignment',{method:'PUT',body:JSON.stringify(payload)}),
  previewTransfer: (payload:Record<string,unknown>) => request<TransferPreview>('/api/v1/planner/transfer/preview',{method:'POST',body:JSON.stringify(payload)}),
  saveTransfer: (payload:Record<string,unknown>) => request<any>('/api/v1/planner/transfer',{method:'POST',body:JSON.stringify(payload)}),
  removeTransfer: (id:string,date:string) => request<any>(`/api/v1/planner/transfer/${encodeURIComponent(id)}/${date}`,{method:'DELETE'}),
  getVacationCalendar: (month:string) => request<VacationCalendar>(`/api/v1/planner/vacations${buildQuery({month})}`),
  downloadPlannerPdf: async (params:Record<string,string|undefined>) => {
    const res=await fetch(`${API_BASE}/api/v1/planner/pdf${buildQuery(params)}`);
    if(!res.ok) throw new Error(await res.text());
    const blob=await res.blob(); const url=URL.createObjectURL(blob);
    const a=document.createElement('a'); a.href=url; a.download=`Horario_${params.start || 'semana'}.pdf`; a.click(); setTimeout(()=>URL.revokeObjectURL(url),1000);
  },
  getCleaning: (params:Record<string,string|undefined>)=>request<any>(`/api/v1/planner/cleaning${buildQuery(params)}`),
  downloadCleaningPdf: async (params:Record<string,string|undefined>)=>{
    const res=await fetch(`${API_BASE}/api/v1/planner/cleaning/pdf${buildQuery(params)}`);
    if(!res.ok)throw new Error(await res.text());
    const url=URL.createObjectURL(await res.blob()); const a=document.createElement('a'); a.href=url;a.download=`Limpieza_${params.start||'semana'}.pdf`;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
  },
  getSiteExpirations: () => request<{items:any[]}>('/api/v1/planner/site-expirations'),
  createSiteExpiration: (payload: Record<string, unknown>) =>
    request<any>('/api/v1/planner/site-expirations', { method: 'POST', body: JSON.stringify(payload) }),
  deleteSiteExpiration: (id: string) =>
    request<any>(`/api/v1/planner/site-expirations/${encodeURIComponent(id)}`, { method: 'DELETE' }),
  confirmBranchWeek: (payload: { local: string; start: string; usuario?: string }) =>
    request<any>('/api/v1/planner/confirm-branch', { method: 'POST', body: JSON.stringify(payload) }),
  createPlannerOvertimeTickets: (payload: { items: any[]; usuario?: string }) =>
    request<any>('/api/v1/planner/overtime-tickets', { method: 'POST', body: JSON.stringify(payload) }),
  getEmployeeInsights: (id: string, role?: string) =>
    request<any>(`/api/v1/employees/${encodeURIComponent(id)}/insights${buildQuery({ role })}`),
  getSacDates: () => request<any>('/api/v1/settings/sac-dates'),
  saveSacDates: (payload: Record<string, unknown>) =>
    request<any>('/api/v1/settings/sac-dates', { method: 'PUT', body: JSON.stringify(payload) }),
  getMeta: () => request<any>('/api/v1/meta'),
  getKpis: (f: Partial<GlobalFilters> & { situacion_registral?: string }) =>
    request<KpiResponse>(
      `/api/v1/kpis${buildQuery({
        razon_social: f.razon_social,
        local: f.local,
        unidad: f.unidad,
        situacion_registral: f.situacion_registral,
      })}`
    ),
  getBirthdayCard:()=>request<{card:{mime:string;image:string}|null;envio_automatico:boolean}>('/api/v1/settings/birthday-card'),
  saveBirthdayCard:(payload:{mime:string;image:string})=>request<{card:{mime:string;image:string}|null;envio_automatico:boolean}>('/api/v1/settings/birthday-card',{method:'PUT',body:JSON.stringify(payload)}),
  getStaffByUnit: (f:Partial<GlobalFilters>, branches:string[]|null) =>
    request<{headcount:number;por_unidad:{unidad:string;headcount:number;personas:{id:string;nombre:string;local:string}[]}[]}>(`/api/v1/staff-by-unit${buildQuery({razon_social:f.razon_social,local:f.local,unidad:f.unidad,locales:branches===null?undefined:branches.join('|')||'__none__'})}`),
  getLegajoQuality: (f: Partial<GlobalFilters>) =>
    request<LegajoQuality>(`/api/v1/employees/legajo-quality/summary${buildQuery({razon_social:f.razon_social,local:f.local,unidad:f.unidad})}`),
  getEmployees: (f: Partial<GlobalFilters> & { search?: string }) =>
    request<{ total: number; items: Employee[] }>(
      `/api/v1/employees${buildQuery({
        razon_social: f.razon_social,
        local: f.local,
        unidad: f.unidad,
        search: f.search,
      })}`
    ),
  getEmployeeById:(id:string)=>request<Employee>(`/api/v1/employees/${encodeURIComponent(id)}`),
  updateEmployee: (id: string, payload: Record<string, unknown>) =>
    request<Employee>(`/api/v1/employees/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
  getSchedule: (f: Partial<GlobalFilters> & { start_date?: string; days?: number }) =>
    request<ScheduleResponse>(
      `/api/v1/schedule${buildQuery({
        razon_social: f.razon_social,
        local: f.local,
        unidad: f.unidad,
        start_date: f.start_date,
        days: f.days,
      })}`
    ),
  createReplacement: (payload: Record<string, unknown>) =>
    request<any>('/api/v1/schedule/replacements', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  checkSchedule: (employee_id: string, fecha: string, target_branch?: string) =>
    request<any>(`/api/v1/schedule/check${buildQuery({ employee_id, fecha, target_branch })}`),
  previewVacationPlan: (payload: VacationPlanInput) =>
    request<VacationPlanResult>('/api/v1/planner/vacation-plan/preview', {method:'POST',body:JSON.stringify(payload)}),
  applyVacationPlan: (payload: VacationPlanInput & {token:string;employee_ids:string[];revisar:boolean;rol:string}) =>
    request<{ok:boolean;lote:string;cantidad:number;dias:number;estado:string}>('/api/v1/planner/vacation-plan/apply',{method:'POST',body:JSON.stringify(payload)}),
  exportVacationPlanPdf: async (payload: VacationPlanInput & {token:string;anonymize:boolean}) => {
    const res=await fetch(`${API_BASE}/api/v1/planner/vacation-plan/pdf`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
    if(!res.ok)throw new Error(await res.text());
    const url=URL.createObjectURL(await res.blob());
    const a=document.createElement('a');a.href=url;a.download=`Vacaciones_propuesta_${payload.periodo_vacacional}.pdf`;a.click();
    setTimeout(()=>URL.revokeObjectURL(url),1000);
  },
  getVacations: (local?: string, anio?: number, razon_social?: string, unidad?: string) =>
    request<{ anio: number; hoy: string; solicitudes: VacationRequest[]; saldos: VacationBalance[] }>(
      `/api/v1/vacations${buildQuery({ local, anio, razon_social, unidad })}`
    ),
  createVacation: (payload: Record<string, unknown>) =>
    request<VacationRequest>('/api/v1/vacations', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  resolveVacation: (id: string, payload: Record<string, unknown>) =>
    request<VacationRequest>(`/api/v1/vacations/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
  saveVacationEligibility: (id: string, year: number, payload: Record<string, unknown>) =>
    request<any>(`/api/v1/vacation-eligibility/${id}/${year}`, {method: 'PUT', body: JSON.stringify(payload)}),
  followUpVacation: (id: string, payload: Record<string, unknown>) =>
    request<VacationRequest>(`/api/v1/vacations/${id}/seguimiento`, {method: 'PATCH', body: JSON.stringify(payload)}),
  getAdvances: (local?: string) =>
    request<{ items: AdvanceItem[] }>(`/api/v1/advances${buildQuery({ local })}`),
  createAdvance: (payload: Record<string, unknown>) =>
    request<AdvanceItem>('/api/v1/advances', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  resolveAdvance: (id: string, payload: Record<string, unknown>) =>
    request<AdvanceItem>(`/api/v1/advances/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
  getAlerts: (local?: string) =>
    request<{ total: number; items: AlertItem[] }>(`/api/v1/alerts${buildQuery({ local })}`),
  resolveAlert: (id: string, payload: Record<string, unknown>) =>
    request<any>(`/api/v1/alerts/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
  createCustomAlert: (payload: Record<string, unknown>) =>
    request<any>('/api/v1/alerts/custom', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  dispatchAlertsDigest: () =>
    request<any>('/api/v1/alerts/dispatch-digest', { method: 'POST' }),
  getEmployeeDocuments: (id: string) => request<any>(`/api/v1/employees/${id}/documents`),
  uploadEmployeeDocument: async (id: string, formData: FormData) => {
    const res = await fetch(`${API_BASE}/api/v1/employees/${id}/documents`, {
      method: 'POST',
      body: formData,
    });
    if (!res.ok) throw new Error(await res.text());
    return res.json();
  },
  deleteEmployeeDocument: (id: string, docId: string) =>
    request<any>(`/api/v1/employees/${id}/documents/${docId}`, { method: 'DELETE' }),
  getEmployeeUniforms: (id: string) => request<any>(`/api/v1/employees/${id}/uniforms`),
  createEmployeeUniform: (id: string, payload: Record<string, unknown>) =>
    request<any>(`/api/v1/employees/${id}/uniforms`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  getEmployeeHistory: (id: string) => request<any>(`/api/v1/employees/${id}/history`),
  createEmployeeHistory: (id: string, payload: Record<string, unknown>) =>
    request<any>(`/api/v1/employees/${id}/history`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  getAudit: (limit = 100) =>
    request<{ items: AuditEntry[] }>(`/api/v1/audit?limit=${limit}`),
  getProductivity: (local?: string) =>
    request<{ items: any[] }>(`/api/v1/productivity${buildQuery({ local })}`),
  getAgentStatus: () => request<any>('/api/v1/agents/status'),
  getAgentManifest: () => request<any>('/api/v1/agents/manifest'),
  getAgentTools: () => request<{ tools: any[] }>('/api/v1/agents/tools'),
  queryAgent: (prompt: string, filters?: Partial<GlobalFilters>) =>
    request<any>('/api/v1/agents/query', {
      method: 'POST',
      body: JSON.stringify({ prompt, role: filters?.role || 'Gerente de Recursos Humanos', filters }),
    }),
  getRequestsConfig: () => request<any>('/api/v1/requests/config'),
  getRequests: (local?: string, estado?: string) =>
    request<{ total: number; pendientes: number; items: any[] }>(
      `/api/v1/requests${buildQuery({ local, estado })}`
    ),
  createPublicRequest: (payload: Record<string, unknown>) =>
    request<any>('/api/v1/requests/public', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  resolveRequest: (id: string, payload: Record<string, unknown>) =>
    request<any>(`/api/v1/requests/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
  getAbsenteeismMonitor: (f: Partial<GlobalFilters>, anonymize = false, mes?:string) =>
    request<any>(
      `/api/v1/monitor/absenteeism${buildQuery({
        razon_social: f.razon_social,
        local: f.local,
        unidad: f.unidad,
        anonymize: anonymize ? 'true' : 'false',
        mes,
      })}`
    ),
  getDocumentation: (f: Partial<GlobalFilters>, anonymize = false) =>
    request<DocumentationResponse>(`/api/v1/monitor/documentation${buildQuery({
      razon_social: f.razon_social, local: f.local, unidad: f.unidad, anonymize: String(anonymize),
    })}`),
  saveDocumentControl: (id: string, payload: DocumentControlInput) =>
    request<{ok: boolean}>(`/api/v1/monitor/documentation/${encodeURIComponent(id)}`, {
      method: 'PUT', body: JSON.stringify(payload),
    }),
  documentDownloadUrl: (id: string, docId: string) =>
    `${API_BASE}/api/v1/employees/${encodeURIComponent(id)}/documents/${encodeURIComponent(docId)}/download`,
  getSanitaryMonitor: (f: Partial<GlobalFilters>, anonymize = false) =>
    request<any>(
      `/api/v1/monitor/sanitary${buildQuery({
        razon_social: f.razon_social,
        local: f.local,
        anonymize: anonymize ? 'true' : 'false',
      })}`
    ),
  getAbsences: (f: Partial<GlobalFilters>, mes?: string, horas_semanales_ref = 48) =>
    request<any>(
      `/api/v1/productivity/absences${buildQuery({
        razon_social: f.razon_social,
        local: f.local,
        mes,
        horas_semanales_ref,
      })}`
    ),
  createAbsence: (payload: Record<string, unknown>) =>
    request<any>('/api/v1/productivity/absences', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  reviewAbsence:(id:number,payload:Record<string,unknown>)=>request<any>(`/api/v1/productivity/absences/${id}/review`,{method:"PATCH",body:JSON.stringify(payload)}),
  getOvertime: (f: Partial<GlobalFilters>, mes?: string, horas_semanales_ref = 48) =>
    request<any>(
      `/api/v1/productivity/overtime${buildQuery({
        razon_social: f.razon_social,
        local: f.local,
        mes,
        horas_semanales_ref,
      })}`
    ),
  createOvertime: (payload: Record<string, unknown>) =>
    request<any>('/api/v1/productivity/overtime', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  updateOvertimeStatus: (id: number, estado: string) =>
    request<any>(`/api/v1/productivity/overtime/${id}`, {
      method: 'PATCH',
      body: JSON.stringify({ estado }),
    }),
  getProductivitySummary: (f: Partial<GlobalFilters>, soloReales = false) =>
    request<any>(
      `/api/v1/productivity/summary${buildQuery({
        razon_social: f.razon_social,
        local: f.local,
        unidad: f.unidad,
        solo_reales: soloReales ? "true" : undefined,
      })}`
    ),
  hireEmployee: (payload: Record<string, unknown>) =>
    request<any>('/api/v1/employees', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  terminateEmployee: (id: string, payload: Record<string, unknown>) =>
    request<any>(`/api/v1/employees/${id}/terminate`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  reactivateEmployee: (id: string, payload: Record<string, unknown>) =>
    request<any>(`/api/v1/employees/${id}/reactivate`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  updateEmployeeProfile: (id: string, payload: Record<string, unknown>) =>
    request<any>(`/api/v1/employees/${id}/profile`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
  addEmployeeUniformsBatch: (
    id: string,
    payload: {
      fecha: string;
      items: { tipo_epp: string; cantidad: number; talle?: string; observacion?: string }[];
      usuario?: string;
      rol?: string;
    }
  ) =>
    request<any>(`/api/v1/employees/${encodeURIComponent(id)}/uniforms/batch`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  logAuditEvent: (payload: { usuario: string; seccion: string; accion: string; detalle?: string }) =>
    request<any>('/api/v1/audit/events', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  getNotificationSettings: () => request<{ emails: string[]; source: string }>('/api/v1/settings/notifications'),
  updateNotificationSettings: (emails: string[], usuario?: string) =>
    request<{ ok: boolean; emails: string[] }>('/api/v1/settings/notifications', {
      method: 'PUT',
      body: JSON.stringify({ emails, usuario }),
    }),
  getScheduleDispatchSettings: () => request<any>('/api/v1/settings/schedule-dispatch'),
  updateScheduleDispatchSettings: (payload: Record<string, unknown>) =>
    request<any>('/api/v1/settings/schedule-dispatch', {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),
  dispatchWeeklySchedules: (payload?: Record<string, unknown>) =>
    request<any>('/api/v1/schedule/dispatch-weekly', {
      method: 'POST',
      body: JSON.stringify({
        api_base_url: API_BASE,
        ...(payload || {}),
      }),
    }),
  getBranchRules: () => request<Record<string, any>>('/api/v1/settings/branch-rules'),
  updateBranchRules: (rules: Record<string, any>, usuario?: string) =>
    request<any>('/api/v1/settings/branch-rules', {
      method: 'PUT',
      body: JSON.stringify({ rules, usuario }),
    }),
  getSacBudget: (f:Partial<GlobalFilters>,mes:string) => request<SacBudgetResponse>(`/api/v1/sac-budget${buildQuery({mes,razon_social:f.razon_social,local:f.local,unidad:f.unidad})}`),
  saveSacMonth: (id:string,mes:string,payload:SacMonthInput & {rol:string}) =>
    request<{ok:boolean}>(`/api/v1/sac-budget/${encodeURIComponent(id)}/months/${encodeURIComponent(mes)}`,{method:'PUT',body:JSON.stringify(payload)}),
  getLaborProvisions: (f: Partial<GlobalFilters> & { situacion_registral?: string }, mes?: string, empleador_legal?: string) =>
    request<LaborProvisionsResponse>(`/api/v1/labor-provisions${buildQuery({ razon_social:f.razon_social, local:f.local, unidad:f.unidad, situacion_registral:f.situacion_registral, mes, empleador_legal })}`),
  updatePaymentCalendar: (rules:PaymentRules, usuario?:string) =>
    request<{rules:PaymentRules}>('/api/v1/settings/payment-calendar',{method:'PUT',body:JSON.stringify({rules,usuario})}),
  updateLaborCostRates: (rates: LaborRates, usuario?: string) =>
    request<{rates: LaborRates; sac_pct: number; provisional: boolean}>('/api/v1/settings/labor-costs', {
      method: 'PUT', body: JSON.stringify({rates, usuario}),
    }),
  getLaborParams: () => request<any>('/api/v1/settings/labor-params'),
  updateLaborParams: (payload: Record<string, unknown>) =>
    request<any>('/api/v1/settings/labor-params', {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),
  getDataQuality: () => request<any>('/api/v1/settings/data-quality'),
  getDynamicCatalogs: () => request<{ unidades: string[]; roles: string[] }>('/api/v1/settings/catalogs'),
  getMpReminderSettings: () => request<any>('/api/v1/settings/mp-reminder'),
  updateMpReminderSettings: (payload: Record<string, unknown>) =>
    request<any>('/api/v1/settings/mp-reminder', {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),
  dispatchMpReminderNow: (payload: Record<string, unknown>) =>
    request<any>('/api/v1/settings/mp-reminder/dispatch', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  sendTestEmail: (usuario?: string) =>
    request<any>('/api/v1/settings/test-email', {
      method: 'POST',
      body: JSON.stringify({ usuario }),
    }),
};
