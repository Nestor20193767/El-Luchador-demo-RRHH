import React, { useEffect, useRef, useState } from 'react';
import { motion } from 'framer-motion';
import { BarChart3, Bot, Lock, Mail, RotateCcw, Send, Sparkles, User } from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api } from '../lib/api';
import type { GlobalFilters, ModuleId } from '../types/rrhh';
import { Badge, Button, Card, Input } from '../components/ui/primitives';

const CHART_COLORS = ['#2563EB', '#EA580C', '#10B981', '#8B5CF6', '#06B6D4', '#F59E0B'];

const FRIENDLY_TOOL_NAMES: Record<string, string> = {
  run_readonly_sql: 'Consulta Relacional 360° (SQL)',
  get_rrhh_kpis: 'Indicadores y Costos',
  get_productivity_and_costs: 'Productividad, Ausentismo y Horas Extras',
  get_schedule_and_coverage: 'Turnos y Dotación Mínima',
  search_employees: 'Legajos Digitales',
  get_pending_alerts: 'Centro de Alertas',
  get_vacation_balances: 'Vacaciones LCT',
  render_visual_report: 'Gráfico Interactivo',
  get_platform_guide: 'Manual de la Plataforma',
};

const QUICK_PROMPTS = [
  '¿Cómo configuro el envío automático de horarios en Excel?',
  '¿Cómo despido a un empleado y calculo su liquidación?',
  'Muéstrame con un gráfico cuántos trabajadores hay por sucursal',
  '¿Qué alertas pendientes tenemos hoy?',
];

type VisualReport = {
  title: string;
  cards?: { label: string; value: string; subtitle?: string }[];
  chart_data?: { name: string; value: number }[];
  value_label?: string;
};

type NavLinkItem = {
  label: string;
  module_id?: ModuleId | 'open_settings';
  url?: string;
};

type ChatMessage = {
  id: string;
  role: 'assistant' | 'user';
  content: string;
  tools?: string[];
  visual?: VisualReport | null;
  navigation_links?: NavLinkItem[];
};

const WELCOME_MESSAGE: ChatMessage = {
  id: 'welcome',
  role: 'assistant',
  content:
    '¡Hola! Soy Lucha, tu asistente de RRHH de El Luchador. Puedes preguntarme en lenguaje natural sobre tu equipo y te responderé con datos actualizados, tarjetas y gráficos interactivos:\n\n' +
    '• Personal y sucursales: cuántos empleados hay por local, puesto o unidad de negocio.\n' +
    '• Costos y salarios: masa salarial mensual, cargas sociales, provisión de aguinaldo (SAC) y anticipos.\n' +
    '• Vacaciones LCT: días correspondientes por antigüedad, saldos disponibles y plus vacacional.\n' +
    '• Alertas operativas: solicitudes pendientes, cobertura ART y confirmación de domicilios.\n\n' +
    'Escribe tu consulta abajo o elige una pregunta rápida para empezar.',
};

export function AgentsHubPage({
  filters,
  onNavigate,
  onOpenSettings,
}: {
  filters: GlobalFilters;
  onNavigate?: (m: ModuleId) => void;
  onOpenSettings?: () => void;
}) {
  const [messages, setMessages] = useState<ChatMessage[]>([WELCOME_MESSAGE]);
  const [prompt, setPrompt] = useState('');
  const [loading, setLoading] = useState(false);
  const [license, setLicense] = useState<any>(null);
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    api.getAgentStatus().then(setLicense).catch(() => {});
  }, []);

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
        visual: res.visual || null,
        navigation_links: (res as any).navigation_links || [],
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
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant="primary">
              <Sparkles className="h-3 w-3" /> Asistente Inteligente
            </Badge>
            {license && !license.licensed && !license.expired && (
              <Badge variant="outline">
                Prueba activa hasta {license.trial_until?.split('-').reverse().join('/')}
              </Badge>
            )}
          </div>
          <h1 className="mt-2 text-2xl font-extrabold tracking-tight text-slate-900 dark:text-white">
            Lucha · Asistente de Recursos Humanos
          </h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            Consultale a Lucha sobre dotación, costos, vacaciones, alertas y gráficos interactivos.
          </p>
        </div>

        {!license?.expired && (
          <Button
            variant="outline"
            size="sm"
            onClick={() => setMessages([WELCOME_MESSAGE])}
            disabled={loading}
          >
            <RotateCcw className="h-3.5 w-3.5" /> Nueva conversación
          </Button>
        )}
      </div>

      {/* Pantalla amigable cuando vence la prueba de Lucha */}
      {license?.expired ? (
        <Card className="relative overflow-hidden p-8 sm:p-12 text-center">
          <div className="pointer-events-none absolute inset-0 bg-gradient-to-br from-blue-600/10 via-transparent to-orange-500/10" />
          <div className="relative mx-auto max-w-lg space-y-5">
            <div className="mx-auto flex h-16 w-16 items-center justify-center rounded-2xl bg-gradient-to-br from-blue-600 to-orange-500 text-white shadow-lg shadow-blue-600/25">
              <Bot className="h-8 w-8" />
            </div>
            <div className="flex justify-center">
              <Badge variant="warning">
                <Lock className="h-3 w-3" /> Período de prueba finalizado
              </Badge>
            </div>
            <h2 className="text-2xl font-extrabold tracking-tight text-slate-900 dark:text-white">
              ¡Si te gustó interactuar con Lucha, contáctate con el equipo para adquirirla!
            </h2>
            <p className="text-sm leading-relaxed text-slate-600 dark:text-slate-300">
              Tu demostración gratuita de Lucha finalizó el{' '}
              <span className="font-mono font-semibold">
                {license.trial_until?.split('-').reverse().join('/')}
              </span>
              . Activa el módulo de Inteligencia Artificial para seguir consultando KPIs, costos laborales,
              horarios y gráficos interactivos en lenguaje natural.
            </p>
            <div className="grid gap-2 text-left text-xs sm:grid-cols-2">
              <div className="rounded-xl border border-slate-200/80 bg-white/70 p-3 dark:border-slate-800 dark:bg-slate-900/60">
                <span className="font-bold text-blue-600 dark:text-blue-400">Consultas ilimitadas</span> sobre nómina, sucursales y vacaciones LCT.
              </div>
              <div className="rounded-xl border border-slate-200/80 bg-white/70 p-3 dark:border-slate-800 dark:bg-slate-900/60">
                <span className="font-bold text-orange-500">Gráficos y tarjetas KPI</span> generados al instante en cada respuesta.
              </div>
            </div>
            <div className="pt-2">
              <a href="mailto:nestor.allende@outlook.com?subject=Adquirir%20Lucha%20-%20Asistente%20IA%20RRHH">
                <Button size="lg">
                  <Mail className="h-4 w-4" /> Contactar al equipo para adquirir Lucha
                </Button>
              </a>
            </div>
          </div>
        </Card>
      ) : (
      /* Chat container */
      <Card className="flex h-[calc(100dvh-13rem)] min-h-[460px] flex-col overflow-hidden sm:h-[68vh]">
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
                <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-blue-600 to-orange-500 text-xs font-extrabold text-white shadow-xs">
                  L
                </div>
              )}

              <div
                className={`max-w-[85%] rounded-2xl px-4 py-3 text-sm leading-relaxed ${
                  m.role === 'user'
                    ? 'bg-blue-600 text-white shadow-sm'
                    : 'border border-slate-200/80 bg-slate-50/90 text-slate-800 dark:border-slate-800 dark:bg-slate-900/70 dark:text-slate-100'
                }`}
              >
                <div className="whitespace-pre-wrap">{m.content}</div>

                {/* Visual report (KPI Cards + BarChart) */}
                {m.visual && (
                  <div className="mt-4 space-y-3 rounded-xl border border-slate-200/80 bg-white p-4 dark:border-slate-800 dark:bg-[#0B0F1A]">
                    <div className="flex items-center gap-2 text-xs font-bold text-slate-800 dark:text-slate-100">
                      <BarChart3 className="h-4 w-4 text-blue-500" />
                      {m.visual.title}
                    </div>

                    {m.visual.cards && m.visual.cards.length > 0 && (
                      <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-4">
                        {m.visual.cards.map((c, idx) => (
                          <div
                            key={idx}
                            className="rounded-xl border border-slate-200/80 bg-slate-50/80 p-3 dark:border-slate-800 dark:bg-slate-900/70"
                          >
                            <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                              {c.label}
                            </div>
                            <div className="mt-1 font-mono text-base font-bold text-slate-900 tabular-nums dark:text-white">
                              {c.value}
                            </div>
                            {c.subtitle && (
                              <div className="mt-0.5 text-[11px] text-slate-500">{c.subtitle}</div>
                            )}
                          </div>
                        ))}
                      </div>
                    )}

                    {m.visual.chart_data && m.visual.chart_data.length > 0 && (
                      <div className="h-52 w-full pt-2">
                        <ResponsiveContainer width="100%" height="100%">
                          <BarChart
                            data={m.visual.chart_data}
                            margin={{ top: 6, right: 12, left: -10, bottom: 0 }}
                          >
                            <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.15)" />
                            <XAxis dataKey="name" tick={{ fontSize: 11, fill: '#94a3b8' }} />
                            <YAxis tick={{ fontSize: 11, fill: '#94a3b8' }} />
                            <Tooltip
                              cursor={{ fill: 'rgba(148, 163, 184, 0.12)' }}
                              contentStyle={{
                                backgroundColor: '#0f172a',
                                border: '1px solid #1e293b',
                                borderRadius: '12px',
                                color: '#f8fafc',
                                fontSize: '12px',
                              }}
                              labelStyle={{ color: '#f8fafc', fontWeight: 700 }}
                              itemStyle={{ color: '#60a5fa', fontWeight: 600 }}
                            />
                            <Bar
                              dataKey="value"
                              name={m.visual.value_label || 'Valor'}
                              radius={[8, 8, 0, 0]}
                            >
                              {m.visual.chart_data.map((_, i) => (
                                <Cell key={i} fill={CHART_COLORS[i % CHART_COLORS.length]} />
                              ))}
                            </Bar>
                          </BarChart>
                        </ResponsiveContainer>
                      </div>
                    )}
                  </div>
                )}

                {m.navigation_links && m.navigation_links.length > 0 && (
                  <div className="mt-3 flex flex-wrap gap-2">
                    {m.navigation_links.map((lnk, idx) =>
                      lnk.url ? (
                        <a
                          key={idx}
                          href={lnk.url}
                          target="_blank"
                          rel="noreferrer"
                          className="inline-flex items-center gap-1 rounded-xl border border-blue-500/40 bg-blue-600/10 px-3 py-1.5 text-xs font-semibold text-blue-600 transition-colors hover:bg-blue-600 hover:text-white dark:text-blue-400"
                        >
                          {lnk.label} ↗
                        </a>
                      ) : lnk.module_id === 'open_settings' && onOpenSettings ? (
                        <button
                          key={idx}
                          type="button"
                          onClick={onOpenSettings}
                          className="inline-flex items-center gap-1 rounded-xl border border-blue-500/40 bg-blue-600/10 px-3 py-1.5 text-xs font-semibold text-blue-600 transition-colors hover:bg-blue-600 hover:text-white dark:text-blue-400 cursor-pointer"
                        >
                          {lnk.label} ⚙
                        </button>
                      ) : lnk.module_id && lnk.module_id !== 'open_settings' && onNavigate ? (
                        <button
                          key={idx}
                          type="button"
                          onClick={() => onNavigate(lnk.module_id as ModuleId)}
                          className="inline-flex items-center gap-1 rounded-xl border border-blue-500/40 bg-blue-600/10 px-3 py-1.5 text-xs font-semibold text-blue-600 transition-colors hover:bg-blue-600 hover:text-white dark:text-blue-400 cursor-pointer"
                        >
                          {lnk.label} →
                        </button>
                      ) : null
                    )}
                  </div>
                )}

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
              <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-gradient-to-br from-blue-600 to-orange-500 text-xs font-extrabold text-white animate-pulse">
                L
              </div>
              <div className="rounded-2xl border border-slate-200/80 bg-slate-50 px-4 py-2.5 text-xs text-slate-500 dark:border-slate-800 dark:bg-slate-900/70 dark:text-slate-400">
                Lucha está analizando los datos...
              </div>
            </div>
          )}
          <div ref={bottomRef} />
        </div>

        {/* Quick prompts */}
        <div className="flex flex-nowrap gap-2 overflow-x-auto border-t border-slate-200/70 bg-slate-50/60 px-4 py-2.5 sm:flex-wrap sm:px-5 dark:border-slate-800/70 dark:bg-slate-900/40">
          {QUICK_PROMPTS.map((q) => (
            <button
              key={q}
              type="button"
              disabled={loading}
              onClick={() => sendPrompt(q)}
              className="shrink-0 rounded-full border border-slate-200 bg-white px-3 py-1 text-xs font-medium text-slate-600 transition-colors hover:border-blue-400 hover:text-blue-600 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-300 dark:hover:border-blue-500 dark:hover:text-blue-400 cursor-pointer disabled:opacity-50"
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
            placeholder="Consultale a Lucha sobre empleados, costos, horarios o gráficos..."
            disabled={loading}
          />
          <Button type="submit" disabled={loading || !prompt.trim()}>
            <Send className="h-4 w-4" />
            Enviar
          </Button>
        </form>
      </Card>
      )}
    </motion.div>
  );
}
