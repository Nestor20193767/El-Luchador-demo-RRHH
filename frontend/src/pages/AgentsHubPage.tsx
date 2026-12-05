import React, { useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import { Bot, Cpu, Send, Sparkles, Terminal } from 'lucide-react';
import { api } from '../lib/api';
import type { GlobalFilters } from '../types/rrhh';
import { Badge, Button, Card, Input } from '../components/ui/primitives';

export function AgentsHubPage({ filters }: { filters: GlobalFilters }) {
  const [manifest, setManifest] = useState<any>(null);
  const [tools, setTools] = useState<any[]>([]);
  const [prompt, setPrompt] = useState('¿Cuál es la masa salarial mensual y el costo laboral total?');
  const [response, setResponse] = useState<any>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    api.getAgentManifest().then(setManifest);
    api.getAgentTools().then((res) => setTools(res.tools));
  }, []);

  const handleQuery = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!prompt.trim()) return;
    setLoading(true);
    try {
      const res = await api.queryAgent(prompt, filters);
      setResponse(res);
    } finally {
      setLoading(false);
    }
  };

  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="space-y-6">
      <div>
        <Badge variant="primary">FastAPI Agent Gateway</Badge>
        <h1 className="mt-2 text-2xl font-extrabold tracking-tight text-slate-900 dark:text-white">
          Hub de Integración para Agentes IA
        </h1>
        <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
          Endpoints REST y esquemas JSON Tool Calling listos para conectar agentes (Azure AI Foundry, Copilot Studio, LangGraph o MCP).
        </p>
      </div>

      {/* Consola de prueba */}
      <Card className="p-5">
        <div className="mb-3 flex items-center gap-2 text-sm font-bold text-slate-900 dark:text-white">
          <Sparkles className="h-4 w-4 text-blue-500" />
          Probar Endpoint <code className="font-mono text-xs text-blue-600 dark:text-blue-400">POST /api/v1/agents/query</code>
        </div>
        <form onSubmit={handleQuery} className="flex gap-2">
          <Input
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            placeholder="Ej: ¿Cuántas alertas activas hay? o busca un empleado..."
          />
          <Button type="submit" disabled={loading}>
            <Send className="h-4 w-4" />
            {loading ? 'Consultando...' : 'Ejecutar'}
          </Button>
        </form>

        {response && (
          <div className="mt-4 space-y-3 rounded-xl border border-blue-500/20 bg-blue-500/5 p-4">
            <div className="flex items-center gap-2">
              <Bot className="h-4 w-4 text-blue-500" />
              <span className="text-xs font-bold uppercase tracking-wider text-blue-600 dark:text-blue-400">
                Respuesta del Gateway
              </span>
              {response.tools_used?.map((t: string) => (
                <Badge key={t} variant="outline">
                  tool: {t}
                </Badge>
              ))}
            </div>
            <p className="text-sm font-medium text-slate-900 dark:text-white">{response.answer}</p>
          </div>
        )}
      </Card>

      {/* Herramientas y Endpoints */}
      <div className="grid gap-4 lg:grid-cols-2">
        <Card className="p-5">
          <div className="mb-3 flex items-center gap-2 text-sm font-bold text-slate-900 dark:text-white">
            <Cpu className="h-4 w-4 text-orange-500" />
            Herramientas Expuestas ({tools.length})
          </div>
          <div className="space-y-2.5">
            {tools.map((t) => (
              <div key={t.name} className="rounded-xl border border-slate-200/80 p-3 dark:border-slate-800">
                <div className="font-mono text-xs font-bold text-blue-600 dark:text-blue-400">{t.name}</div>
                <p className="mt-1 text-xs text-slate-600 dark:text-slate-400">{t.description}</p>
              </div>
            ))}
          </div>
        </Card>

        <Card className="p-5">
          <div className="mb-3 flex items-center gap-2 text-sm font-bold text-slate-900 dark:text-white">
            <Terminal className="h-4 w-4 text-emerald-500" />
            Manifiesto de Endpoints
          </div>
          <pre className="overflow-x-auto rounded-xl bg-slate-950 p-4 font-mono text-xs text-slate-200">
            {JSON.stringify(manifest || { loading: true }, null, 2)}
          </pre>
        </Card>
      </div>
    </motion.div>
  );
}
