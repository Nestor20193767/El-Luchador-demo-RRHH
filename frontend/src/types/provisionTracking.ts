export type TrackingConcept = 'sac' | 'cargas_sociales' | 'vacaciones_liquidez' | 'art';
export type MovementKind = 'ahorro' | 'pago' | 'retiro';
export interface TrackingReference {
  centavos: number | null;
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
export interface TrackingItem {
  local:string;
  concepto:TrackingConcept;
  referencia:TrackingReference;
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
