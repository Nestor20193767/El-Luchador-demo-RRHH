import type { SacBudgetEmployee } from './sacBudget';
export type PaymentRules=Record<string,{frecuencia:'semanal'|'quincenal'|'mensual';dia_pago:number}>;
export interface PaymentCalendar {
  mes:string;
  frecuencia:'semanal'|'quincenal'|'mensual';
  dia_pago:number|null;
  dia_nombre:string;
  fechas_pago:string[];
  cantidad_pagos:number;
  pagos_anio:number;
  fuente_importe?:string;
  semanal_ars?:number|null;
  quincenal_ars?:number|null;
  mensual_ficha_ars?:number|null;
  mensual_proyectado_ars?:number|null;
  anual_proyectado_ars?:number|null;
  promedio_mensual_ars?:number|null;
}
export interface PatronalCatalogItem {
  codigo:string; concepto:string; tipo:'fijo'|'variable'; grupo:'ordinaria'|'adicional'|'art';
}
export interface PatronalConcept extends PatronalCatalogItem {
  tasa_pct:number|null; base_ars:number|null; importe_ars:number; ajuste_formula_ars:number;
  sobre_sac_ars?:number|null; sobre_plus_ars?:number|null; reserva_mensual_ars?:number|null;
}
export interface PatronalProfile {
  periodo:string; empleador:string; fuente:'recibo'|'manual'; conceptos:PatronalConcept[];
  base_incremental_ars:number|null; total_base_ars:number; nota:string;
  recibo?:{periodo:string; archivo:string; pagina:number; subtotal_contribuciones_ars:number}|null;
}
export interface PatronalDetail {
  periodo_perfil:string; fuente:'recibo'|'manual'; empleador:string;
  estado_base:'recibo_confirmado'|'proyeccion_referencia'; conceptos:PatronalConcept[];
  no_informados:string[]; subtotal_ordinario_ars:number|null; subtotal_ordinario_pct:number|null;
  total_base_ars:number|null; total_reserva_ars:number|null; base_incremental_ars:number|null;
  no_art_sac_ars:number|null; no_art_plus_ars:number|null; art_sac_ars:number|null; art_plus_ars:number|null;
}
export interface PatronalProfilesResponse { perfiles:PatronalProfile[]; catalogo:PatronalCatalogItem[]; }
export interface CostoLaboral {
  patronal_detalle?:PatronalDetail;
  plus_vacacional_plan?:{base_mensual_ars:number|null;dias:number|null;dia_habitual_ars:number|null;dia_vacacional_ars:number|null;importe_habitual_ars:number|null;importe_vacacional_ars:number|null;plus_total_ars:number|null;reserva_mensual_ars:number|null};
  vacation_reserve_status?:{anio:number;fecha_base_antiguedad:string|null;antiguedad_texto:string;criterio:string;dias_derecho:number|null;dias_imputados:number;dias_tomados_confirmados:number;dias_pagados_confirmados:number;dias_pendientes_imputados:number;dias_calendario_sin_periodo:number;saldo_periodo:number|null};
  bruto: number | null;
  cargas_patronales: number | null;
  art: number | null;
  provision_sac: number | null;
  cargas_sac: number | null;
  cargas_plus?: number | null;
  costo_total_mensual: number | null;
  costo_total_anual: number | null;
  empleador_calculo?: string | null;
  patronal_pct?: number | null;
  art_pct?: number | null;
  sac_pct?: number;
  factor_base?: number | null;
  factor_total?: number | null;
  provision_cargas_sociales?: number | null;
  provision_art?: number | null;
  provision_plus_vacacional?: number | null;
  provision_vacaciones_liquidez?: number | null;
  vacation_cash_plan?: {
    base_ars:number|null;
    frecuencia:'semanal'|'quincenal'|'mensual';
    divisor_base:number;
    fuente_importe:string;
    dias_vacaciones:number|null;
    meses_ahorro:number;
    dias_mes:number;
    objetivo_ars:number|null;
    mensual_ars:number|null;
    diario_ars:number|null;
    anio?:number;
    inicio?:string;
    fecha_objetivo?:string;
    fecha_ingreso?:string|null;
    fecha_base_antiguedad?:string|null;
    fuente_antiguedad?:string|null;
    criterio?:string;
    dias_pagados_confirmados?:number;
    dias_a_financiar?:number|null;
    total_ars?:number|null;
    inicio_ahorro?:string|null;
    pendiente?:string|null;
  };
  dias_vacaciones_referencia?: number | null;
  reserva_adicional_mensual?: number | null;
  advertencias?: string[];
  base_sac_ars?: number | null;
  base_patronal_ars?: number | null;
  base_plus_patronal_mensual_ars?: number | null;
  bruto_declarado_ars?: number | null;
  remunerativo_declarado_ars?: number | null;
  fuente_base_sac?: string;
  fuente_base_patronal?: string;
  patronal_excluida_caja?: boolean;
  fuente_exclusion_patronal?: 'registral_confirmada'|'padron_excel_provisional'|null;
  periodo_base_declarada?: string | null;
  sac_nr_historico_2026_s2_ars?: number | null;
  fecha_base_antiguedad?: string | null;
  fuente_antiguedad?: string | null;
  escenario_total?: Record<string, number | null>;
  calendario_pago?: PaymentCalendar;
  sac_plan?: Omit<SacBudgetEmployee,'employee_id'|'nombre'|'local'|'razon_social'>;
  provision_sac_semestral?:number|null;
  salario_anual_proyectado_ars?:number|null;
  salario_semanal_ars?:number|null;
}

export interface Employee {
  id: string;
  numero_legajo?:string|null;
  legajo_interno?:string;
  fila_excel: number;
  nombre: string;
  nombre_excel: string;
  apellido: string;
  identidad_completa: boolean;
  dni: string;
  cuil: string;
  razon_social: string;
  sucursal: string;
  local: string;
  unidad_negocio: string;
  rol: string;
  atiende_publico: string;
  fecha_nacimiento: string | null;
  edad: number | null;
  fecha_ingreso: string | null;
  fecha_antiguedad_reconocida?:string|null;
  fecha_antiguedad_recibo?:string|null;
  fecha_reingreso_1: string | null;
  fecha_reingreso_2: string | null;
  antiguedad_anios: number | null;
  antiguedad_meses: number | null;
  antiguedad_dias: number | null;
  antiguedad_texto: string;
  dias_vacaciones_lct: number | null;
  domicilio: string;
  localidad: string;
  celular: string;
  telefono_fijo: string;
  horas_diarias: number | null;
  horas_semanales: number | null;
  jornada_horaria: string;
  dias_laborables: string;
  salario_recibo: number | null;
  mensual_ars: number | null;
  mensual_real_ars: number | null;
  semanal_real_ars: number | null;
  semanal_excel_ars?: number | null;
  semanal_ars?:number|null;
  quincenal_ars?:number|null;
  frecuencia_pago?:'heredar'|'semanal'|'quincenal'|'mensual';
  meses_ahorro_vacaciones?:number;
  aguinaldo_junio: number | null;
  aguinaldo_diciembre: number | null;
  costo_laboral: CostoLaboral;
  patronal_perfiles?:PatronalProfile[];
  art_aseguradora: string;
  art_poliza: string;
  art_vencimiento: string | null;
  obra_social: string;
  prepaga: string;
  contacto_emergencia: string;
  estado_laboral: string;
  ultima_confirmacion_domicilio: string | null;
}

export interface KpiResponse {
  headcount: number;
  edad_promedio: number | null;
  antiguedad_promedio: number | null;
  masa_salarial_mensual: number;
  masa_salarial_semanal: number;
  mes_proyeccion_nomina?:string;
  calendarios_pago?:Record<string,PaymentCalendar>;
  costo_laboral_mensual: number;
  costo_laboral_anual: number;
  provision_sac_semestral: number;
  provision_sac_mensual?: number | null;
  costos_y_provisiones?: LaborSummary;
  base_registral_desconocida?: number;
  anticipos_en_circulacion: number;
  vacaciones_pendientes: number;
  vacaciones_aprobadas: number;
  cobertura_operativa_pct: number;
  semaforo: {
    sin_art: number;
    sin_domicilio_confirmado: number;
    identidad_incompleta: number;
  };
  por_sucursal: {
    local: string;
    razon_social: string;
    headcount: number;
    masa_mensual: number;
    sueldos_con_base?:number;
    salario_promedio_mensual?:number|null;
    masa_salarial_pct?:number|null;
    costo_total_mensual: number;
    provision_sac_mensual?: number;
    provision_sac_semestral?:number;
  }[];
  por_unidad: {
    unidad: string;
    headcount: number;
    masa_mensual: number;
  }[];
}

export interface ScheduleResponse {
  start_date: string;
  fechas: {
    fecha: string;
    dia_semana: string;
    es_feriado: boolean;
    feriado_nombre: string | null;
  }[];
  feriados: Record<string, string>;
  matrix: {
    employee_id: string;
    nombre: string;
    local: string;
    unidad_negocio: string;
    rol: string;
    cells: {
      fecha: string;
      es_feriado: boolean;
      feriado_nombre: string | null;
      turno: string;
      tipo: 'laboral' | 'descanso' | 'licencia' | 'reemplazo';
      reemplazo_por: string;
    }[];
  }[];
  cobertura: {
    local: string;
    unidad: string;
    activos: number;
    minimo: number;
    cumple: boolean;
  }[];
}

export interface VacationRequest {
  id: string;
  auto_vacaciones?: boolean;
  lote_planificacion?: string;
  employee_id: string;
  nombre: string;
  local: string;
  unidad_negocio: string;
  tipo: string;
  inicio: string;
  fin: string;
  dias: number;
  estado: 'Pendiente' | 'Aprobada' | 'Rechazada';
  observacion: string;
  creado_en: string;
  resuelto_por: string | null;
  periodo_vacacional?: number | null;
  disfrute_confirmado?: boolean;
  pago_confirmado?: boolean;
}

export interface VacationBalance {
  employee_id: string;
  nombre: string;
  local: string;
  unidad_negocio: string;
  antiguedad_texto: string;
  anio: number;
  fecha_corte: string;
  fecha_base_antiguedad?: string | null;
  fuente_antiguedad?: string | null;
  fecha_ingreso: string | null;
  criterio: string;
  dias_escala: number | null;
  dias_computables?: number | null;
  dias_habiles?: number | null;
  dias_lct: number | null;
  dias_aprobados: number;
  dias_programados: number;
  dias_transcurridos_sin_confirmar: number;
  dias_tomados: number;
  dias_pagados: number;
  dias_pendientes_solicitud: number;
  dias_sin_periodo_asignado: number;
  dias_imputados: number;
  dias_pendientes_imputados: number;
  saldo_periodo: number | null;
  exceso_periodo: number | null;
  exceso_calendario: number | null;
  saldo_disponible: number | null;
  jornal_vacacional: number | null;
  monto_vacaciones_est: number | null;
  plus_vacacional_est: number | null;
}

export interface AdvanceItem {
  id: string;
  employee_id: string;
  nombre: string;
  local: string;
  monto: number;
  porcentaje_sueldo: number | null;
  supera_tope_30: boolean;
  fecha_solicitud: string;
  fecha_pago_prevista: string;
  motivo: string;
  estado: string;
  saldo_pendiente: number;
  creado_en: string;
}

export interface AlertItem {
  id: string;
  tipo: string;
  prioridad: 'Alta' | 'Media' | 'Baja';
  local: string;
  empleado: string;
  employee_id: string | null;
  mensaje: string;
  estado: 'Pendiente' | 'En_Proceso' | 'Resuelto';
  enviada_whatsapp: boolean;
  solo_local?: boolean;
  whatsapp_enviado_en?: string | null;
}

export interface AuditEntry {
  id: string;
  timestamp: string;
  usuario: string;
  rol: string;
  accion: string;
  entidad: string;
  detalle: string;
}

export interface GlobalFilters {
  razon_social: string;
  local: string;
  unidad: string;
  role: string;
}

export type ModuleId =
  | 'dashboard'
  | 'monitor'
  | 'employees'
  | 'hiring'
  | 'schedule'
  | 'requests'
  | 'vacations'
  | 'payroll'
  | 'legal'
  | 'productivity'
  | 'alerts'
  | 'audit'
  | 'agents';


export type LaborRates = Record<string, { patronal_pct: number; art_pct: number | null }>;
export type ProvisionPeriod = 'diario' | 'semanal' | 'mensual';
export type ProvisionKey = 'sac' | 'cargas_sociales' | 'art' | 'plus_vacacional' | 'vacaciones_liquidez' | 'reserva_adicional';
export type Provisions = Record<ProvisionKey, Record<ProvisionPeriod, number | null>>;
export interface MonthlyCostBreakdown {
  bruto:number|null;
  provision_sac:number|null;
  provision_cargas_sociales:number|null;
  provision_art:number|null;
  provision_plus_vacacional:number|null;
  total:number|null;
  ajuste_redondeo:number|null;
  trabajadores_incluidos:number;
  trabajadores_sin_total:number;
  sin_art:number;
  sin_plus:number;
}
export interface VacationCashCycle {
  anio:number;
  inicio:string;
  fecha_objetivo:string;
}
export interface VacationCashSummary extends VacationCashCycle {
  objetivo_ars:number|null;
  total_ars:number|null;
  con_meta:number;
  pendientes:number;
  sin_fecha:number;
}
export interface LaborSummary {
  vacation_cash_summary?:VacationCashSummary|null;
  con_perfil_patronal?:number;
  sin_perfil_patronal?:number;
  sin_desembolso_patronal_previsto?:number;
  sin_desembolso_patronal_excel?:number;
  sueldos_con_base?:number;
  salario_promedio_mensual?:number|null;
  desglose_costo_mensual?:MonthlyCostBreakdown;
  trabajadores: number;
  con_base_remunerativa?: number;
  con_recibo_registrado?: number;
  con_patronal_documentada?: number;
  patronal_documentada?: Record<ProvisionPeriod, number | null>;
  patronal_provisional?: Record<ProvisionPeriod, number | null>;
  con_bruto_sin_desglose?: number;
  con_base_total_provisional?: number;
  escenario_total?: Record<string, number | null>;
  sin_salario: number;
  sin_art: number;
  sin_dias_vacaciones: number;
  sin_empleador: number;
  costos: Record<string, number | null>;
  provisiones: Provisions;
}
export interface LaborProvisionRow {
  employee_id: string;
  nombre: string;
  local: string;
  razon_social_operativa: string;
  empleador_calculo: string | null;
  unidad_negocio: string;
  situacion_registral: string | null;
  clasificacion_registral_excel: string | null;
  costo: CostoLaboral;
  provisiones: Provisions;
}
export interface LaborProvisionsResponse {
  vacation_cash_cycle?:VacationCashCycle|null;
  mes: string;
  dias_mes: number;
  payment_rules:PaymentRules;
  calendarios_pago:Record<string,PaymentCalendar>;
  rates: LaborRates;
  sac_pct: number;
  items: LaborProvisionRow[];
  resumen: LaborSummary;
  por_sucursal: (LaborSummary & {local: string})[];
  por_empleador: (LaborSummary & {empleador: string})[];
  metodologia: string;
}
