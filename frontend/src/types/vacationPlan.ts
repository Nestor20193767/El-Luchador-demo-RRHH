export interface VacationPlanInput {
  periodo_vacacional: number;
  inicio: string;
  fin: string;
  local: string;
  razon_social: string;
  unidad: string;
  cobertura: 'confirmada' | 'proyectada';
  completa: boolean;
  acuerdo_fraccionamiento: boolean;
  acuerdo_fuera_periodo: boolean;
}

export interface VacationPlanBalance {
  employee_id: string;
  nombre: string;
  local: string;
  razon_social: string;
  area: string;
  derecho: number | null;
  aprobados: number;
  pendientes: number;
  saldo: number | null;
  criterio: string;
  motivo: string | null;
}

export interface VacationPlanRow {
  employee_id: string;
  nombre: string;
  local: string;
  razon_social: string;
  area: string;
  inicio: string;
  fin: string;
  dias: number;
  periodo_vacacional: number;
  fraccionado: boolean;
  prioridad_verano: boolean;
  derecho: number;
  saldo_previo: number;
}

export interface VacationAreaCoverage {
  local: string;
  area: string;
  requerido_minutos: number;
  deficit_confirmado_antes: number;
  deficit_confirmado_despues: number;
  deficit_proyectado_antes: number;
  deficit_proyectado_despues: number;
  pico_deficit: number;
  dias_con_brecha: number;
}

export interface VacationPlanResult {
  inicio: string;
  fin: string;
  periodo_vacacional: number;
  cobertura: VacationPlanInput['cobertura'];
  completa: boolean;
  propuestas: VacationPlanRow[];
  sin_programar: VacationPlanBalance[];
  saldos: VacationPlanBalance[];
  cobertura_areas: VacationAreaCoverage[];
  trabajadores: number;
  dias_propuestos: number;
  token: string;
}
