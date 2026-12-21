export interface PlanShift {
  employee_id:string; nombre:string; fecha:string; local:string; origen:string; razon_social:string; area:string; rol:string;
  turno:string; tipo:'laboral'|'descanso'|'vacaciones'|'licencia'|'ausencia'; clase:'Completo'|'Cortado'|'Doble'; intervalos:[number,number][];
  confirmado:boolean; identificado:boolean; fuente:string; traslado:boolean; vacacion?:string; ausencia?:string;
}
export interface CoverageSlot {
  fecha:string; local:string; razon_social:string; area:string; inicio:number; fin:number; minimo:number;
  confirmados:number; proyectados:number; deficit_confirmado:number; deficit_proyectado:number;
  nombres:string[]; simulados:string[]; ausentes:string[]; antes_confirmados?:number; antes_proyectados?:number; empeora?:boolean;
}
export interface PendingShift {employee_id:string;nombre:string;local:string;area:string;razon_social:string;fecha:string;motivo:string}
export interface PlannerWeek {dates:string[];slots:[number,number][];shifts:PlanShift[];coverage:CoverageSlot[];pending:PendingShift[];transfers:PlanShift[];rules:Record<string,{razon_social:string;minimos_area:Record<string,number>}>}
export interface TransferPreview {employee:PlanShift;origen:string;destino:string;impacto:CoverageSlot[];empeora:boolean;seguro:string}
export interface VacationCalendar {dates:string[];aprobadas:PlanShift[];pendientes:PlanShift[];conflictos:CoverageSlot[]}
