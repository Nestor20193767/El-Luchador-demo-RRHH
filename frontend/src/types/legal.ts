export type LegalStage='Negociación'|'Conciliación'|'Judicial'|'Acuerdo'|'Cerrado';
export interface LegalReserve {
  estimado_centavos:number|null;
  pagado_centavos:number;
  saldo_centavos:number;
  pendiente_centavos:number|null;
  faltante_centavos:number|null;
  diario_centavos:number|null;
  semanal_centavos:number|null;
  mes_restante_centavos:number|null;
  dias_restantes:number|null;
  vencido:boolean;
  fecha_objetivo:string|null;
  fecha_calculo:string;
}
export interface LegalAttachment {id:string;nombre:string;tipo:string;bytes:number;creado_en:string}
export interface LegalEvent {id:string;tipo:string;fecha:string;detalle:string;creado_en:string;adjuntos:LegalAttachment[]}
export interface LegalTask {id:string;tarea:string;fecha_limite:string|null;completada:boolean;completada_en:string|null}
export interface LegalMovement {id:string;tipo:string;fecha:string;centavos:number;nota:string;reversa_de:string|null}
export interface LegalCase {
  id:string;version:number;razon_social:string;local:string|null;fase:LegalStage;
  reclamante:string;asunto:string;reclamo:string;fecha_apertura:string;
  abogado:string;demandados:string;juzgado:string;expediente:string;
  estimado_centavos:number|null;minimo_centavos:number|null;maximo_centavos:number|null;
  fecha_estimacion:string|null;nota_estimacion:string;fecha_objetivo:string|null;
  creado_en:string;actualizado_en:string;reserva:LegalReserve;tareas_pendientes:number;tareas_vencidas:number;
}
export interface LegalDetail extends LegalCase {eventos:LegalEvent[];tareas:LegalTask[];movimientos:LegalMovement[]}
export interface LegalCaseInput {
  razon_social:string;local:string|null;fase:LegalStage;reclamante:string;asunto:string;
  reclamo:string;fecha_apertura:string;abogado:string;demandados:string;juzgado:string;expediente:string;
  estimado_ars:string;minimo_ars:string;maximo_ars:string;fecha_estimacion:string;
  nota_estimacion:string;fecha_objetivo:string;version?:number;
}
