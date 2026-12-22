export interface PlanShift {
  employee_id:string; nombre:string; fecha:string; local:string; origen:string; razon_social:string; area:string; rol:string;
  turno:string; tipo:'laboral'|'descanso'|'vacaciones'|'licencia'|'ausencia'|'pendiente'; clase:'Completo'|'Cortado'|'Doble'; intervalos:[number,number][];
  confirmado:boolean; identificado:boolean; fuente:string; traslado:boolean; vacacion?:string; ausencia?:string; area_cobertura?:string|null; solicitud_pendiente?:boolean; auto_generado?:boolean;
}
export interface CoverageSlot {
  fecha:string; local:string; razon_social:string; area:string; inicio:number; fin:number; minimo:number;
  confirmados:number; proyectados:number; deficit_confirmado:number; deficit_proyectado:number;
  nombres:string[]; simulados:string[]; ausentes:string[]; antes_confirmados?:number; antes_proyectados?:number; empeora?:boolean;
}
export interface PendingShift {employee_id:string;nombre:string;local:string;area:string;razon_social:string;fecha:string;motivo:string}
export interface PlannerWeek {dates:string[];slots:[number,number][];shifts:PlanShift[];coverage:CoverageSlot[];pending:PendingShift[];transfers:PlanShift[];rules:Record<string,{razon_social:string;minimos_area:Record<string,number>}>}
export interface TransferPreview {employee:PlanShift;origen:string;destino:string;impacto:CoverageSlot[];empeora:boolean;seguro:string}
export interface VacationCalendar {dates:string[];aprobadas:PlanShift[];pendientes:PlanShift[];ausencias:PlanShift[];conflictos:CoverageSlot[]}

export interface AutoPlannerConfig {
  start:string; dates:string[]; local:string; razon_social:string; areas:string[];
  minimos:Record<string,number[]>; habituales:Record<string,number[]>; personal:number; semanal_guardado:boolean;
}
export interface AutoPlannerInput {
  start:string; local:string; minimos:Record<string,number[]>; incluir_pendientes:boolean;
}
export interface DailyCoverage {
  fecha:string; area:string; requerido_minutos:number; cubierto_minutos:number;
  deficit_minutos:number; pico_deficit:number; minutos_franja:number; minutos_franja_completa:number;
  franjas_criticas:{inicio:number;fin:number;faltan:number}[];
}
export interface AutoPlannerResult {
  start:string; local:string; minimos:Record<string,number[]>; token:string;
  plan:PlannerWeek; antes:DailyCoverage[]; despues:DailyCoverage[]; advertencias:string[];
  limites:{diario_horas:number;semanal_horas:number;descanso_horas:number;max_dias:number};
  cantidad_propuestas:number;
}
