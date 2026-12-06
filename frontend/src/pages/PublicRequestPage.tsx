import React, { useState } from 'react';
import { motion } from 'framer-motion';
import { CalendarDays, CheckCircle2, Mail, Send, ShieldCheck } from 'lucide-react';
import { toast } from 'sonner';
import { api } from '../lib/api';
import { Badge, Button, Card, Input, Select } from '../components/ui/primitives';

export function PublicRequestPage() {
  const [identificador, setIdentificador] = useState('');
  const [tipo, setTipo] = useState('Solicitud de Feriado');
  const [fecha, setFecha] = useState(() => new Date().toISOString().slice(0, 10));
  const [horario, setHorario] = useState('Apertura (07:00-15:00)');
  const [monto, setMonto] = useState('150000');
  const [motivo, setMotivo] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [receipt, setReceipt] = useState<any>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!identificador.trim()) return;
    setSubmitting(true);
    try {
      const res = await api.createPublicRequest({
        identificador: identificador.trim(),
        tipo,
        fecha,
        horario_solicitado: tipo === 'Cambio de Horario' ? horario : undefined,
        monto_solicitado: tipo === 'Anticipo de Sueldo' ? Number(monto) : undefined,
        motivo: motivo.trim(),
      });
      setReceipt(res);
      toast.success(`Solicitud ${res.ticket} enviada correctamente`);
    } catch (err: any) {
      toast.error(err.message || 'No se pudo enviar la solicitud');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-[#090C14] px-4 py-10 text-slate-100">
      <motion.div
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        className="w-full max-w-lg"
      >
        <div className="mb-6 flex items-center justify-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-blue-600 to-orange-500 font-extrabold text-white shadow-lg shadow-blue-600/25">
            EL
          </div>
          <div>
            <div className="text-base font-extrabold tracking-tight text-white">El Luchador · RRHH</div>
            <div className="text-xs text-slate-400">Portal de Solicitudes para Personal</div>
          </div>
        </div>

        <Card className="p-6">
          {receipt ? (
            <div className="space-y-4 text-center py-4">
              <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-full bg-emerald-500/15 text-emerald-400">
                <CheckCircle2 className="h-8 w-8" />
              </div>
              <div>
                <Badge variant="success">Solicitud Recibida</Badge>
                <h2 className="mt-2 text-xl font-extrabold text-white">Ticket {receipt.ticket}</h2>
                <p className="mt-1 text-sm text-slate-400">
                  Hola <span className="font-semibold text-white">{receipt.empleado}</span>, tu solicitud quedó registrada para revisión de RRHH.
                </p>
              </div>
              <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-3 text-xs text-slate-400">
                <div className="flex items-center justify-center gap-1.5 text-slate-300">
                  <Mail className="h-3.5 w-3.5 text-blue-400" />
                  Notificado a: <span className="font-mono">{receipt.notificado_a?.join(', ')}</span>
                </div>
              </div>
              <Button
                variant="outline"
                onClick={() => {
                  setReceipt(null);
                  setMotivo('');
                }}
              >
                Enviar otra solicitud
              </Button>
            </div>
          ) : (
            <form onSubmit={handleSubmit} className="space-y-4">
              <div>
                <Badge variant="primary">Formulario Oficial</Badge>
                <h1 className="mt-2 text-xl font-extrabold text-white">
                  Solicitar Feriado o Cambio de Horario
                </h1>
                <p className="mt-1 text-xs text-slate-400">
                  Completa tus datos. El área de RRHH recibirá una notificación con el análisis de cobertura de tu sucursal.
                </p>
              </div>

              <div>
                <label className="mb-1 block text-xs font-medium text-slate-300">
                  Tu DNI o Código de Empleado (ej. S1-E01)
                </label>
                <Input
                  value={identificador}
                  onChange={(e) => setIdentificador(e.target.value)}
                  placeholder="Ingresa tu DNI o código (ej. S1-E01)"
                  required
                />
              </div>

              <div className="grid gap-3 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-300">Tipo de Solicitud</label>
                  <Select value={tipo} onChange={(e) => setTipo(e.target.value)} className="w-full">
                    <option value="Solicitud de Feriado">Solicitud de Feriado</option>
                    <option value="Cambio de Horario">Cambio de Horario</option>
                    <option value="Vacaciones LCT">Vacaciones LCT</option>
                    <option value="Anticipo de Sueldo">Anticipo de Sueldo</option>
                  </Select>
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-300">Fecha solicitada</label>
                  <Input
                    type="date"
                    value={fecha}
                    onChange={(e) => setFecha(e.target.value)}
                    required
                  />
                </div>
              </div>

              {tipo === 'Cambio de Horario' && (
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-300">Horario deseado</label>
                  <Select value={horario} onChange={(e) => setHorario(e.target.value)} className="w-full">
                    <option value="Apertura (07:00-15:00)">Apertura (07:00-15:00)</option>
                    <option value="Cierre (14:00-22:00)">Cierre (14:00-22:00)</option>
                    <option value="Cortado (08:30-12:30 / 16:30-20:30)">Cortado (08:30-12:30 / 16:30-20:30)</option>
                    <option value="Refuerzo (10:00-18:00)">Refuerzo (10:00-18:00)</option>
                    <option value="Descanso">Descanso</option>
                  </Select>
                </div>
              )}

              {tipo === 'Anticipo de Sueldo' && (
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-300">Monto solicitado (ARS)</label>
                  <Input
                    type="number"
                    min={1000}
                    step={1000}
                    value={monto}
                    onChange={(e) => setMonto(e.target.value)}
                    required
                  />
                </div>
              )}

              <div>
                <label className="mb-1 block text-xs font-medium text-slate-300">Motivo / Observación</label>
                <Input
                  value={motivo}
                  onChange={(e) => setMotivo(e.target.value)}
                  placeholder="Ej. Trámite personal, cambio con compañero..."
                />
              </div>

              <Button type="submit" size="lg" className="w-full" disabled={submitting}>
                <Send className="h-4 w-4" />
                {submitting ? 'Enviando solicitud...' : 'Enviar Solicitud a RRHH'}
              </Button>

              <div className="flex items-center justify-center gap-1.5 pt-2 text-[11px] text-slate-500">
                <ShieldCheck className="h-3.5 w-3.5 text-emerald-500" />
                Tus datos se validan de forma segura sin exponer información de otros empleados.
              </div>
            </form>
          )}
        </Card>
      </motion.div>
    </div>
  );
}
