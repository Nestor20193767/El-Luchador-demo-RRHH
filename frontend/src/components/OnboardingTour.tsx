import React, { useEffect, useLayoutEffect, useState } from 'react';
import { ChevronLeft, ChevronRight, HelpCircle, Sparkles, X } from 'lucide-react';
import { Button } from './ui/primitives';

export const TOUR_STORAGE_KEY = 'luchador_rrhh_tour_seen_v1';

interface TourStep {
  id: string;
  /** Selectores en orden de prioridad; se usa el primero que esté visible en pantalla */
  selectors: string[];
  title: string;
  description: string;
}

const TOUR_STEPS: TourStep[] = [
  {
    id: 'nav',
    selectors: ['[data-tour="nav"]', '[data-tour="mobile-menu"]'],
    title: 'Menú de Módulos RRHH',
    description:
      'Desde aquí accedes a todos los módulos: Resumen Ejecutivo, Documentación y habilitaciones, Legajos Digitales, Altas & Bajas, Turnos, Vacaciones y ausentismo, Salarios, Alertas y Auditoría.',
  },
  {
    id: 'filters',
    selectors: ['[data-tour="filters"]', '[data-tour="mobile-filters"]'],
    title: 'Filtros Globales (Razón Social y Sucursal)',
    description:
      'Filtra toda la plataforma al instante por Razón Social (Misión o Il Comendatori) y por Sucursal (Entrada, Ruta 26, Colectora o Savio). Los gráficos y tablas se actualizan automáticamente.',
  },
  {
    id: 'search',
    selectors: ['[data-tour="search"]'],
    title: 'Búsqueda Rápida (Ctrl + K)',
    description:
      'Encuentra cualquier trabajador por nombre o DNI, o salta directamente a cualquier módulo de la plataforma en segundos.',
  },
  {
    id: 'settings',
    selectors: ['[data-tour="settings"]'],
    title: 'Configuración Integral',
    description:
      'Abre la ventana de configuración para cambiar el tema (oscuro/claro), activar el Modo Privacidad, gestionar correos de administradores, programar el envío de horarios en Excel (link 24h), reglas de sucursales y reactivar estas instrucciones.',
  },
  {
    id: 'lucha',
    selectors: ['[data-tour="lucha"]', '[data-tour="main"]'],
    title: 'Lucha · Asistente IA y Manual Interactivo',
    description:
      '¿Tienes dudas sobre cómo hacer un proceso o necesitas un gráfico rápido? Pregúntale a Lucha en lenguaje natural: consulta datos reales y te guía paso a paso con botones directos.',
  },
  {
    id: 'main',
    selectors: ['[data-tour="main"]'],
    title: 'Panel de Trabajo Activo',
    description:
      'Aquí verás los KPIs, gráficos interactivos, legajos completos y acciones del módulo seleccionado. ¡Ya estás listo para usar El Luchador RRHH!',
  },
];

function findVisibleElement(selectors: string[]): HTMLElement | null {
  for (const sel of selectors) {
    const el = document.querySelector<HTMLElement>(sel);
    if (el) {
      const rect = el.getBoundingClientRect();
      if (rect.width > 0 && rect.height > 0) {
        return el;
      }
    }
  }
  return null;
}

export function OnboardingTour({
  open,
  onClose,
}: {
  open: boolean;
  onClose: () => void;
}) {
  const [stepIdx, setStepIdx] = useState(0);
  const [rect, setRect] = useState<DOMRect | null>(null);

  useEffect(() => {
    if (open) {
      setStepIdx(0);
    }
  }, [open]);

  const step = TOUR_STEPS[stepIdx] || TOUR_STEPS[0];

  const updateRect = () => {
    if (!open) return;
    const el = findVisibleElement(step.selectors);
    if (el) {
      el.scrollIntoView({ behavior: 'smooth', block: 'nearest', inline: 'nearest' });
      const r = el.getBoundingClientRect();
      setRect(r);
    } else {
      setRect(null);
    }
  };

  useLayoutEffect(() => {
    if (!open) return;
    updateRect();
    const timer = setTimeout(updateRect, 220);
    window.addEventListener('resize', updateRect);
    window.addEventListener('scroll', updateRect, true);
    return () => {
      clearTimeout(timer);
      window.removeEventListener('resize', updateRect);
      window.removeEventListener('scroll', updateRect, true);
    };
  }, [open, stepIdx]);

  if (!open) return null;

  const finishTour = () => {
    try {
      localStorage.setItem(TOUR_STORAGE_KEY, '1');
    } catch {
      // ignore storage errors
    }
    onClose();
  };

  const vw = typeof window !== 'undefined' ? window.innerWidth : 1024;
  const vh = typeof window !== 'undefined' ? window.innerHeight : 768;
  const bubbleWidth = Math.min(340, vw - 24);

  // Calcular posición segura de la burbuja sin salirse de la pantalla (desktop y móvil)
  let top = Math.max(16, (vh - 220) / 2);
  let left = Math.max(12, (vw - bubbleWidth) / 2);
  let arrowPos: 'top' | 'bottom' | 'left' | 'none' = 'none';

  if (rect) {
    const spaceBelow = vh - rect.bottom;
    const spaceAbove = rect.top;
    const spaceRight = vw - rect.right;

    if (vw >= 768 && rect.width < 320 && spaceRight > bubbleWidth + 24) {
      // A la derecha del elemento (ej. sidebar en desktop)
      left = rect.right + 16;
      top = Math.min(Math.max(16, rect.top + 12), vh - 250);
      arrowPos = 'left';
    } else if (spaceBelow >= 220) {
      // Debajo del elemento
      top = rect.bottom + 14;
      left = Math.min(Math.max(12, rect.left + rect.width / 2 - bubbleWidth / 2), vw - bubbleWidth - 12);
      arrowPos = 'top';
    } else if (spaceAbove >= 220) {
      // Encima del elemento
      top = Math.max(12, rect.top - 210);
      left = Math.min(Math.max(12, rect.left + rect.width / 2 - bubbleWidth / 2), vw - bubbleWidth - 12);
      arrowPos = 'bottom';
    } else {
      // Centrado seguro (por ejemplo en el área principal)
      top = Math.max(16, (vh - 220) / 2);
      left = Math.max(12, (vw - bubbleWidth) / 2);
      arrowPos = 'none';
    }
  }

  const pad = 6;
  const isLast = stepIdx === TOUR_STEPS.length - 1;

  return (
    <div className="fixed inset-0 z-[100]" role="dialog" aria-modal="true" aria-label="Instrucciones de la plataforma">
      {/* Fondo oscurecido */}
      <div className="fixed inset-0 bg-slate-950/65 backdrop-blur-[1px]" onClick={finishTour} />

      {/* Resaltado del elemento señalado */}
      {rect && (
        <div
          className="pointer-events-none fixed z-[101] rounded-2xl border-2 border-blue-400 shadow-[0_0_0_9999px_rgba(2,6,23,0.45),0_0_24px_rgba(59,130,246,0.65)] transition-all duration-300"
          style={{
            top: Math.max(4, rect.top - pad),
            left: Math.max(4, rect.left - pad),
            width: Math.min(vw - 8, rect.width + pad * 2),
            height: Math.min(vh - 8, rect.height + pad * 2),
          }}
        />
      )}

      {/* Burbuja de comentario */}
      <div
        className="fixed z-[102] rounded-2xl border border-blue-500/40 bg-white p-4 shadow-2xl transition-all duration-300 dark:bg-[#111827] dark:text-slate-100"
        style={{ top, left, width: bubbleWidth }}
      >
        {/* Flecha decorativa */}
        {arrowPos === 'top' && (
          <div className="absolute -top-2 left-1/2 h-4 w-4 -translate-x-1/2 rotate-45 border-l border-t border-blue-500/40 bg-white dark:bg-[#111827]" />
        )}
        {arrowPos === 'bottom' && (
          <div className="absolute -bottom-2 left-1/2 h-4 w-4 -translate-x-1/2 rotate-45 border-b border-r border-blue-500/40 bg-white dark:bg-[#111827]" />
        )}
        {arrowPos === 'left' && (
          <div className="absolute -left-2 top-6 h-4 w-4 rotate-45 border-b border-l border-blue-500/40 bg-white dark:bg-[#111827]" />
        )}

        <div className="flex items-start justify-between gap-2">
          <div className="flex items-center gap-2">
            <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-xl bg-blue-600 text-white">
              {stepIdx === 0 ? <Sparkles className="h-4 w-4" /> : <HelpCircle className="h-4 w-4" />}
            </div>
            <div>
              <div className="text-[10px] font-bold uppercase tracking-wider text-blue-600 dark:text-blue-400">
                Instrucciones · Paso {stepIdx + 1} de {TOUR_STEPS.length}
              </div>
              <h3 className="text-sm font-bold text-slate-900 dark:text-white">{step.title}</h3>
            </div>
          </div>
          <button
            type="button"
            onClick={finishTour}
            aria-label="Cerrar instrucciones"
            className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700 dark:hover:bg-slate-800 dark:hover:text-slate-200 cursor-pointer"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <p className="mt-2.5 text-xs leading-relaxed text-slate-600 dark:text-slate-300">
          {step.description}
        </p>

        {/* Indicadores de progreso */}
        <div className="mt-3 flex items-center gap-1">
          {TOUR_STEPS.map((s, idx) => (
            <button
              key={s.id}
              type="button"
              onClick={() => setStepIdx(idx)}
              aria-label={`Ir al paso ${idx + 1}`}
              className={`h-1.5 rounded-full transition-all cursor-pointer ${
                idx === stepIdx
                  ? 'w-6 bg-blue-600'
                  : idx < stepIdx
                  ? 'w-2 bg-blue-400/60'
                  : 'w-2 bg-slate-300 dark:bg-slate-700'
              }`}
            />
          ))}
        </div>

        <div className="mt-4 flex items-center justify-between gap-2">
          <button
            type="button"
            onClick={finishTour}
            className="text-[11px] font-medium text-slate-500 hover:text-slate-800 dark:text-slate-400 dark:hover:text-slate-200 cursor-pointer"
          >
            Omitir
          </button>

          <div className="flex items-center gap-1.5">
            {stepIdx > 0 && (
              <Button
                type="button"
                size="sm"
                variant="outline"
                onClick={() => setStepIdx((i) => Math.max(0, i - 1))}
              >
                <ChevronLeft className="mr-0.5 h-3.5 w-3.5" />
                Anterior
              </Button>
            )}
            <Button
              type="button"
              size="sm"
              onClick={() => {
                if (isLast) {
                  finishTour();
                } else {
                  setStepIdx((i) => Math.min(TOUR_STEPS.length - 1, i + 1));
                }
              }}
            >
              {isLast ? 'Finalizar' : 'Siguiente'}
              {!isLast && <ChevronRight className="ml-0.5 h-3.5 w-3.5" />}
            </Button>
          </div>
        </div>
      </div>
    </div>
  );
}
