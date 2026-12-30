import type {VacationCashSummary} from "./rrhh";
export type TrackingConcept = 'sac' | 'cargas_sociales' | 'vacaciones_liquidez' | 'art';
export type MovementKind = 'ahorro' | 'pago' | 'retiro';
export interface TrackingReference {
  centavos: number | null;
  meta_ciclo_centavos?:number|null;
  vacation_cash_summary?:VacationCashSummary|null;
  trabajadores: number;
  con_base: number;
  sin_base: number;
  sin_salario: number;
  sin_art: number;
  sin_dias_vacaciones: number;
  sin_empleador: number;
  tasas: Record<string,{patronal_pct:number;art_pct:number|null}>;
  metodo: string;
  con_base_remunerativa?: number;
  con_bruto_sin_desglose?: number;
  con_base_total_provisional?: number;
}
export interface TrackingTarget {
  local:string;
  concepto:TrackingConcept;
  mes:string;
  fecha_limite:string;
  version:number;
  centavos:number;
  base:TrackingReference;
  motivo:string;
  creado_en:string;
}
export interface TrackingMovement {
  id:string;
  fecha:string;
  tipo:MovementKind|'reversion';
  centavos:number;
  nota:string;
  creado_en:string;
  reversa_de:string|null;
  revertido:boolean;
}
export interface TrackingDay {
  fecha:string;
  meta:number|null;
  ahorro:number|null;
  pago:number|null;
  retiro:number|null;
  meta_acumulada:number|null;
  saldo:number|null;
  pendiente:number|null;
  sugerido_inicio:number|null;
}
export interface TrackingWeek {
  inicio:string;
  fin:string;
  meta:number|null;
  ahorro:number|null;
  pago:number|null;
  retiro:number|null;
  pendiente:number|null;
}
export interface FundingPlan {
  meta_ciclo_centavos:number; aportes_netos_ciclo_centavos:number;
  saldo_anterior_no_asignado_centavos:number; faltante_centavos:number;
  meses_restantes:number; dias_restantes_mes:number; fecha_limite:string;
  cuota_mes_centavos:number|null; cuota_diaria_centavos:number|null;
  vencido:boolean; parcial:boolean; sin_base:number;
}
export interface Reconciliation {
  id:string; local:string; concepto:TrackingConcept; fecha:string;
  saldo_externo_centavos:number; saldo_sistema_centavos:number;
  diferencia_centavos:number; nota:string; creado_en:string;
}
export interface TrackingItem {
  local:string;
  concepto:TrackingConcept;
  referencia:TrackingReference;
  plan_ajustado?:FundingPlan|null;
  conciliaciones?:Reconciliation[];
  agenda_vacacional?:{
    periodos:{employee_id:string;nombre:string;inicio:string;fin:string;dias:number;fecha_objetivo:string;objetivo_centavos:number|null;acumulado_centavos:number|null}[];
    vencidos_por_verificar:number; sin_base:number; conflictos:number; total_centavos:number|null; saldo_disponible_centavos:number;
    faltante_centavos:number|null; diario_referencia_centavos:number|null;
  }|null;
  fecha_limite_sugerida:string;
  objetivo:TrackingTarget|null;
  versiones:TrackingTarget[];
  inicio_seguimiento:string|null;
  meses_sin_objetivo:string[];
  meta_mes:number|null;
  meta_mes_al_corte:number|null;
  meta_acumulada:number|null;
  ahorro_acumulado:number;
  retiros_acumulados:number;
  financiado_acumulado:number;
  pagos_acumulados:number;
  saldo_reserva:number;
  pendiente:number|null;
  excedente:number|null;
  sugerido_inicio:number|null;
  sugerido_restante:number|null;
  ciclo:{inicio:string;fin:string;meta_al_corte:number|null;aporte_neto:number;pagos:number;meses_sin_objetivo:string[]};
  dias:TrackingDay[];
  semanas:TrackingWeek[];
  movimientos:TrackingMovement[];
}
export interface TrackingResponse {
  mes:string;
  corte:string;
  hoy:string;
  modo:'sqlite_local_manual';
  items:TrackingItem[];
}
export interface CaptureTargetInput {
  local:string;concepto:TrackingConcept;mes:string;version:number;centavos:number;motivo:string;confirmar:boolean;fecha_limite:string;
}
export interface RegisterMovementInput {
  id:string;local:string;concepto:TrackingConcept;fecha:string;tipo:MovementKind;importe:string;nota:string;
}
