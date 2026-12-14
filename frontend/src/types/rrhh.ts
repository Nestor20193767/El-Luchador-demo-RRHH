export interface CostoLaboral {
  bruto: number | null;
  cargas_patronales: number | null;
  art: number | null;
  provision_sac: number | null;
  cargas_sac: number | null;
  costo_total_mensual: number | null;
  costo_total_anual: number | null;
}

export interface Employee {
  id: string;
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
  aguinaldo_junio: number | null;
  aguinaldo_diciembre: number | null;
  costo_laboral: CostoLaboral;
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
  costo_laboral_mensual: number;
  costo_laboral_anual: number;
  provision_sac_semestral: number;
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
    costo_total_mensual: number;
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
}

export interface VacationBalance {
  employee_id: string;
  nombre: string;
  local: string;
  unidad_negocio: string;
  antiguedad_texto: string;
  dias_lct: number;
  dias_tomados: number;
  dias_pendientes_solicitud: number;
  saldo_disponible: number;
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
  | 'productivity'
  | 'alerts'
  | 'audit'
  | 'agents';
