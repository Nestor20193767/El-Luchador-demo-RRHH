export type DayMode='normal'|'cerrado'|'medio_dia'|'alta_demanda';
export interface DayConfig {mode:DayMode;desde:string;hasta:string;nota:string;configurado?:boolean}
export interface OfficialHoliday {nombre:string;tipo:'feriado'|'no_laborable'|'turistico';fuente:string;traslado_pendiente:boolean}
export interface CalendarDay {feriados:OfficialHoliday[];sucursales:Record<string,DayConfig>}
export interface RosterRecord {employee_id:string;nombre:string;local:string;razon_social:string;area:string;estado:'habilitado'|'pendiente'|'bloqueado'|'excluido';motivo:string;decision?:string;fingerprint:string}
export interface OvertimeConflict {id:number;employee_id:string;nombre:string;local:string;razon_social:string;area:string;fecha:string;motivo:string}
export interface PlanShift {
  employee_id:string; nombre:string; fecha:string; local:string; origen:string; razon_social:string; area:string; rol:string;
  turno:string; tipo:'laboral'|'descanso'|'vacaciones'|'licencia'|'ausencia'|'pendiente'; clase:'Completo'|'Cortado'|'Doble'; intervalos:[number,number][];
  dia_modo?:DayMode; dia_configurado?:boolean; feriados?:OfficialHoliday[]; conflicto_operativo?:string|null; ajuste_operativo?:boolean; turno_original?:string|null;
  intervalos_extra_aprobados?:[number,number][]; horas_extra_ids?:number[];
  confirmado:boolean; identificado:boolean; fuente:string; traslado:boolean; vacacion?:string; ausencia?:string; area_cobertura?:string|null; solicitud_pendiente?:boolean; auto_generado?:boolean;
}
export interface CoverageSlot {
  fecha:string; local:string; razon_social:string; area:string; inicio:number; fin:number; minimo:number;
  confirmados:number; proyectados:number; deficit_confirmado:number; deficit_proyectado:number;
  nombres_extra?:string[]; nombres:string[]; simulados:string[]; ausentes:string[]; antes_confirmados?:number; antes_proyectados?:number; empeora?:boolean;
}
export interface PendingShift {employee_id:string;nombre:string;local:string;area:string;razon_social:string;fecha:string;motivo:string}
export interface PlannerWeek {roster?:RosterRecord[];extras_conflictos?:OvertimeConflict[];extras_error?:string|null;calendario_dias?:Record<string,CalendarDay>;dates:string[];slots:[number,number][];shifts:PlanShift[];coverage:CoverageSlot[];pending:PendingShift[];transfers:PlanShift[];rules:Record<string,{razon_social:string;minimos_area:Record<string,number>}>}
export interface TransferPreview {employee:PlanShift;origen:string;destino:string;impacto:CoverageSlot[];empeora:boolean;seguro:string}
export interface VacationCalendar {extras_error?:string|null;dates:string[];aprobadas:PlanShift[];pendientes:PlanShift[];ausencias:PlanShift[];conflictos:CoverageSlot[]}

export interface AutoPlannerConfig {
  roster?:RosterRecord[];
  start:string; dates:string[]; local:string; razon_social:string; areas:string[];
  day_configs:Record<string,DayConfig>; feriados:Record<string,OfficialHoliday[]>; hoy:string; feriados_fuente:string; feriados_revisados_hasta:string;
  minimos:Record<string,number[]>; habituales:Record<string,number[]>; personal:number; semanal_guardado:boolean;
}
export interface AutoPlannerInput {
  start:string; local:string; minimos:Record<string,number[]>; incluir_pendientes:boolean; day_configs?:Record<string,DayConfig>; solo_configuracion?:boolean;
}
export interface DailyCoverage {
  fecha:string; area:string; requerido_minutos:number; cubierto_minutos:number;
  deficit_minutos:number; pico_deficit:number; minutos_franja:number; minutos_franja_completa:number;
  franjas_criticas:{inicio:number;fin:number;faltan:number}[];
}
export interface AutoPlannerResult {
  start:string; local:string; minimos:Record<string,number[]>; token:string; day_configs?:Record<string,DayConfig>;
  plan:PlannerWeek; antes:DailyCoverage[]; despues:DailyCoverage[]; advertencias:string[];
  limites:{diario_horas:number;semanal_horas:number;descanso_horas:number;max_dias:number};
  cantidad_propuestas:number; horas_extra_estimadas?:OvertimeEstimate|null;
}
export interface AutoBatchResult {
  start:string;token:string;cantidad_propuestas:number;sucursales:AutoPlannerResult[];
}
export interface OvertimeEstimate {
  estado:'estimado'|'no_verificado';
  faltante_minutos_original:number; minutos_cubiertos_estimados:number; faltante_minutos_restante:number;
  total_conocido_ars:number; costos_pendientes:number; horas_base_mes:number; tope_simulacion_dia_horas:number;
  propuestas:{employee_id:string;nombre:string;fecha:string;area:string;inicio:number;fin:number;horas:number;recargo_pct:number;
    sueldo_mensual_ars:number|null;valor_hora_base:number|null;valor_hora_extra:number|null;costo_ars:number|null;
    alertas:string[];jornada_confirmada:boolean}[];
}
