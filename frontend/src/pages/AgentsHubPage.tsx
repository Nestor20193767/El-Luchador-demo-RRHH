import React, { useRef, useState } from 'react';
import { motion } from 'framer-motion';
import { Bot, RotateCcw, Send, Sparkles, User } from 'lucide-react';
import { api } from '../lib/api';
import type { GlobalFilters } from '../types/rrhh';
import { Badge, Button, Card, Input } from '../components/ui/primitives';

const FRIENDLY_TOOL_NAMES: Record<string, string> = {
  run_readonly_sql: 'Consulta de Nómina',
  get_rrhh_kpis: 'Indicadores y Costos',
  search_employees: 'Legajos Digitales',
  get_pending_alerts: 'Centro de Alertas',
  get_vacation_balances: 'Vacaciones LCT',
};

const QUICK_PROMPTS = [
  '¿Cuántos cortadores hay y en qué sucursales están?',
  '¿Cuál es la masa salarial mensual y el costo laboral total?',
  '¿Qué alertas pendientes tenemos hoy?',
  '¿Quiénes tienen más días de vacaciones disponibles?',
];

type ChatMessage = {
  id: string;
  role: 'assistant' | 'user';
  content: string;
  tools?: string[];
};

const WELCOME_MESSAGE: ChatMessage = {
  id: 'welcome',
  role: 'assistant',
  content:
    '¡Hola! Soy el Asistente de RRHH de El Luchador. Puedes preguntarme en lenguaje natural sobre tu equipo y te responderé con datos actualizados:\n\n' +
    '• Personal y sucursales: cuántos empleados hay por local, puesto o unidad de negocio.\n' +
    '• Costos y salarios: masa salarial mensual, cargas sociales, provisión de aguinaldo (SAC) y anticipos.\n' +
    '• Vacaciones LCT: días correspondientes por antigüedad, saldos disponibles y plus vacacional.\n' +
    '• Alertas operativas: solicitudes pendientes, cobertura ART y confirmación de domicilios.\n\n' +
    'Escribe tu consulta abajo o elige una pregunta rápida para empezar.',
};

export function AgentsHubPage({ filters }: { filters: GlobalFilters }) {
  const [messages, setMessages] = useState<ChatMessage[]>([WELCOME_MESSAGE]);
  const [prompt, setPrompt] = useState('');
  const [loading, setLoading] = useState(false);
  const bottomRef = useRef<HTMLDivElement>(null);

  const sendPrompt = async (text: string) => {
    const clean = text.trim();
    if (!clean || loading) return;

    const userMsg: ChatMessage = {
      id: `u-${Date.now()}`,
      role: 'user',
      content: clean,
    };
    setMessages((prev) => [...prev, userMsg]);
    setPrompt('');
    setLoading(true);
    setTimeout(() => bottomRef.current?.scrollIntoView({ behavior: 'smooth' }), 50);

    try {
      const res = await api.queryAgent(clean, filters);
      const botMsg: ChatMessage = {
        id: `a-${Date.now()}`,
        role: 'assistant',
        content: res.answer || 'No encontré información suficiente para responder esa consulta.',
        tools: res.tools_used || [],
      };
      setMessages((prev) => [...prev, botMsg]);
    } catch {
      setMessages((prev) => [
        ...prev,
        {
          id: `e-${Date.now()}`,
          role: 'assistant',
          content: 'Hubo un problema al consultar los datos. Intenta nuevamente en unos segundos.',
        },
      ]);
    } finally {
      setLoading(false);
      setTimeout(() => bottomRef.current?.scrollIntoView({ behavior: 'smooth' }), 80);
    }
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    sendPrompt(prompt);
  };

  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <Badge variant="primary">
            <Sparkles className="h-3 w-3" /> Asistente Inteligente
          </Badge>
          <h1 className="mt-2 text-2xl font-extrabold tracking-tight text-slate-900 dark:text-white">
            Asistente de Recursos Humanos
          </h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            Consulta indicadores, dotación, vacaciones y alertas conversando de forma simple.
          </p>
        </div>

        <Button
          variant="outline"
          size="sm"
          onClick={() => setMessages([WELCOME_MESSAGE])}
          disabled={loading}
        >
          <RotateCcw className="h-3.5 w-3.5" /> Nueva conversación
        </Button>
      </div>

      {/* Chat container */}
      <Card className="flex h-[65vh] min-h-[480px] flex-col overflow-hidden">
        {/* Messages */}
        <div className="flex-1 space-y-4 overflow-y-auto p-5">
          {messages.map((m) => (
            <motion.div
              key={m.id}
              initial={{ opacity: 0, y: 6 }}
              animate={{ opacity: 1, y: 0 }}
              className={`flex gap-3 ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}
            >
              {m.role === 'assistant' && (
                <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-blue-600 text-white shadow-xs">
                  <Bot className="h-4 w-4" />
                </div>
              )}

              <div
                className={`max-w-[82%] rounded-2xl px-4 py-3 text-sm leading-relaxed ${
                  m.role === 'user'
                    ? 'bg-blue-600 text-white shadow-sm'
                    : 'border border-slate-200/80 bg-slate-50/90 text-slate-800 dark:border-slate-800 dark:bg-slate-900/70 dark:text-slate-100'
                }`}
              >
                <div className="whitespace-pre-wrap">{m.content}</div>

                {m.tools && m.tools.length > 0 && (
                  <div className="mt-2.5 flex flex-wrap items-center gap-1.5 border-t border-slate-200/60 pt-2 dark:border-slate-800/80">
                    <span className="text-[11px] font-medium text-slate-400">Fuente consultada:</span>
                    {m.tools.map((t) => (
                      <Badge key={t} variant="primary" className="text-[11px]">
                        {FRIENDLY_TOOL_NAMES[t] || t}
                      </Badge>
                    ))}
                  </div>
                )}
              </div>

              {m.role === 'user' && (
                <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-slate-200 text-slate-700 dark:bg-slate-800 dark:text-slate-200">
                  <User className="h-4 w-4" />
                </div>
              )}
            </motion.div>
          ))}

          {loading && (
            <div className="flex items-center gap-3">
              <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-blue-600 text-white">
                <Bot className="h-4 w-4 animate-pulse" />
              </div>
              <div className="rounded-2xl border border-slate-200/80 bg-slate-50 px-4 py-2.5 text-xs text-slate-500 dark:border-slate-800 dark:bg-slate-900/70 dark:text-slate-400">
                Consultando información de RRHH...
              </div>
            </div>
          )}
          <div ref={bottomRef} />
        </div>

        {/* Quick prompts */}
        <div className="flex flex-wrap gap-2 border-t border-slate-200/70 bg-slate-50/60 px-5 py-2.5 dark:border-slate-800/70 dark:bg-slate-900/40">
          {QUICK_PROMPTS.map((q) => (
            <button
              key={q}
              type="button"
              disabled={loading}
              onClick={() => sendPrompt(q)}
              className="rounded-full border border-slate-200 bg-white px-3 py-1 text-xs font-medium text-slate-600 transition-colors hover:border-blue-400 hover:text-blue-600 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-300 dark:hover:border-blue-500 dark:hover:text-blue-400 cursor-pointer disabled:opacity-50"
            >
              {q}
            </button>
          ))}
        </div>

        {/* Input */}
        <form
          onSubmit={handleSubmit}
          className="flex gap-2 border-t border-slate-200/80 bg-white p-4 dark:border-slate-800/80 dark:bg-[#0E1320]"
        >
          <Input
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            placeholder="Escribe tu pregunta sobre empleados, horarios, vacaciones o costos..."
            disabled={loading}
          />
          <Button type="submit" disabled={loading || !prompt.trim()}>
            <Send className="h-4 w-4" />
            Enviar
          </Button>
        </form>
      </Card>
    </motion.div>
  );
}
