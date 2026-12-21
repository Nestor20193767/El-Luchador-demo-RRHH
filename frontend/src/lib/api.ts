import type { PlannerWeek, TransferPreview, VacationCalendar } from '../types/planner';
import type {
  AdvanceItem,
  AlertItem,
  AuditEntry,
  Employee,
  GlobalFilters,
  KpiResponse,
  ScheduleResponse,
  VacationBalance,
  VacationRequest,
} from '../types/rrhh';

const API_BASE = import.meta.env.VITE_API_BASE_URL || '';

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
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { 'Content-Type': 'application/json', ...(init?.headers || {}) },
    ...init,
  });
  if (!res.ok) {
    const txt = await res.text();
    throw new Error(txt || `Error HTTP ${res.status}`);
  }
  return res.json();
}

export const api = {
  getPlannerWeek: (start?:string) => request<PlannerWeek>(`/api/v1/planner/week${buildQuery({start})}`),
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
  getEmployees: (f: Partial<GlobalFilters> & { search?: string }) =>
    request<{ total: number; items: Employee[] }>(
      `/api/v1/employees${buildQuery({
        razon_social: f.razon_social,
        local: f.local,
        unidad: f.unidad,
        search: f.search,
      })}`
    ),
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
  getVacations: (local?: string) =>
    request<{ solicitudes: VacationRequest[]; saldos: VacationBalance[] }>(
      `/api/v1/vacations${buildQuery({ local })}`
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
        anonymize: anonymize ? 'true' : 'false',
        mes,
      })}`
    ),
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
  getProductivitySummary: (f: Partial<GlobalFilters>) =>
    request<any>(
      `/api/v1/productivity/summary${buildQuery({
        razon_social: f.razon_social,
        local: f.local,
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
  getLaborParams: () => request<any>('/api/v1/settings/labor-params'),
  updateLaborParams: (payload: Record<string, unknown>) =>
    request<any>('/api/v1/settings/labor-params', {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),
  getDataQuality: () => request<any>('/api/v1/settings/data-quality'),
  sendTestEmail: (usuario?: string) =>
    request<any>('/api/v1/settings/test-email', {
      method: 'POST',
      body: JSON.stringify({ usuario }),
    }),
};
