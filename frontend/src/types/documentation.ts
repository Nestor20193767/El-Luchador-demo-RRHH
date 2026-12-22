export type DocumentStatus = 'Vencida' | 'Próxima' | 'Vigente' | 'Sin registrar' | 'Sin vencimiento informado' | 'No requerido';

export interface DocumentControl {
  employee_id: string;
  nombre: string;
  local: string;
  razon_social: string;
  unidad_negocio: string;
  rol: string;
  categoria_key: string;
  categoria: string;
  requerida: boolean;
  fecha_emision: string | null;
  fecha_vencimiento: string | null;
  clases: string;
  estado: DocumentStatus;
  dias_restantes: number | null;
  archivos: number;
  adjuntos: { id: string; nombre_archivo: string }[];
}

export interface DocumentationResponse {
  items: DocumentControl[];
  alerta_dias: number;
  hoy: string;
  empleados: { id: string; nombre: string; local: string; razon_social: string; rol: string }[];
}

export interface DocumentControlInput {
  categoria: string;
  requerida: boolean;
  fecha_emision: string | null;
  fecha_vencimiento: string | null;
  clases: string;
  rol: string;
}
