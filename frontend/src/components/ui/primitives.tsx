import React, { useEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { AnimatePresence, motion } from 'framer-motion';
import { Info, X } from 'lucide-react';
import { cn } from '../../lib/utils';
import { BOTTOM_SHEET_MOTION, EASE_SMOOTH, POPOVER_MOTION } from '../../lib/motion';

export function Card({
  className,
  children,
  ...props
}: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn(
        'rounded-2xl border border-slate-200/80 bg-white/95 shadow-[0_1px_2px_rgba(15,23,42,0.04)] backdrop-blur-sm transition-colors dark:border-slate-800/80 dark:bg-[#111623]/95',
        className
      )}
      {...props}
    >
      {children}
    </div>
  );
}

export function Badge({
  variant = 'default',
  className,
  children,
}: {
  variant?: 'default' | 'primary' | 'success' | 'warning' | 'danger' | 'outline';
  className?: string;
  children: React.ReactNode;
}) {
  const styles: Record<string, string> = {
    default: 'bg-slate-100 text-slate-700 dark:bg-slate-800/80 dark:text-slate-300',
    primary: 'bg-blue-50 text-blue-700 border border-blue-200/70 dark:bg-blue-500/15 dark:text-blue-300 dark:border-blue-500/30',
    success: 'bg-emerald-50 text-emerald-700 border border-emerald-200/70 dark:bg-emerald-500/15 dark:text-emerald-300 dark:border-emerald-500/30',
    warning: 'bg-amber-50 text-amber-700 border border-amber-200/70 dark:bg-amber-500/15 dark:text-amber-300 dark:border-amber-500/30',
    danger: 'bg-rose-50 text-rose-700 border border-rose-200/70 dark:bg-rose-500/15 dark:text-rose-300 dark:border-rose-500/30',
    outline: 'border border-slate-200 text-slate-600 dark:border-slate-700 dark:text-slate-300',
  };
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-semibold tracking-tight',
        styles[variant],
        className
      )}
    >
      {children}
    </span>
  );
}

export function Button({
  variant = 'primary',
  size = 'md',
  className,
  ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: 'primary' | 'secondary' | 'ghost' | 'danger' | 'outline';
  size?: 'sm' | 'md' | 'lg';
}) {
  const variants: Record<string, string> = {
    primary:
      'bg-blue-600 text-white hover:bg-blue-500 active:scale-[0.98] shadow-sm shadow-blue-600/20',
    secondary:
      'bg-slate-100 text-slate-900 hover:bg-slate-200/80 dark:bg-slate-800 dark:text-slate-100 dark:hover:bg-slate-700',
    outline:
      'border border-slate-200 bg-white text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900/50 dark:text-slate-200 dark:hover:bg-slate-800',
    ghost:
      'text-slate-600 hover:bg-slate-100 hover:text-slate-900 dark:text-slate-300 dark:hover:bg-slate-800/70 dark:hover:text-white',
    danger:
      'bg-rose-600 text-white hover:bg-rose-500 active:scale-[0.98]',
  };
  const sizes: Record<string, string> = {
    sm: 'h-8 px-3 text-xs rounded-lg',
    md: 'h-9 px-4 text-sm rounded-xl',
    lg: 'h-11 px-5 text-sm rounded-xl',
  };
  return (
    <button
      className={cn(
        'inline-flex items-center justify-center gap-2 font-medium transition-all duration-150 disabled:pointer-events-none disabled:opacity-50 cursor-pointer',
        variants[variant],
        sizes[size],
        className
      )}
      {...props}
    />
  );
}

export function Input({
  className,
  ...props
}: React.InputHTMLAttributes<HTMLInputElement>) {
  return (
    <input
      className={cn(
        'h-9 w-full rounded-xl border border-slate-200 bg-white px-3 text-sm text-slate-900 placeholder:text-slate-400 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20 dark:border-slate-700/80 dark:bg-slate-900/70 dark:text-slate-100 dark:placeholder:text-slate-500',
        className
      )}
      {...props}
    />
  );
}

export function Select({
  className,
  children,
  ...props
}: React.SelectHTMLAttributes<HTMLSelectElement>) {
  return (
    <select
      className={cn(
        'h-9 rounded-xl border border-slate-200 bg-white px-3 text-sm text-slate-900 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20 dark:border-slate-700/80 dark:bg-slate-900/80 dark:text-slate-100 cursor-pointer',
        className
      )}
      {...props}
    >
      {children}
    </select>
  );
}

export function Skeleton({ className }: { className?: string }) {
  return (
    <div
      className={cn(
        'animate-pulse rounded-xl bg-slate-200/80 dark:bg-slate-800/70',
        className
      )}
    />
  );
}

export function Drawer({
  open,
  onClose,
  title,
  subtitle,
  children,
}: {
  open: boolean;
  onClose: () => void;
  title: string;
  subtitle?: string;
  children: React.ReactNode;
}) {
  const [expandedMobile, setExpandedMobile] = useState(false);

  useEffect(() => {
    if (!open) setExpandedMobile(false);
  }, [open]);

  if (typeof document === 'undefined') return null;

  return createPortal(
    <AnimatePresence>
      {open && (
        <div className="fixed inset-0 z-[80] flex items-end justify-center p-0 sm:items-center sm:p-6">
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.16 }}
            onClick={onClose}
            className="fixed inset-0 bg-slate-950/70 backdrop-blur-xs"
          />
          <motion.div
            initial={{ opacity: 0, y: 36, scale: 0.98 }}
            animate={{
              opacity: 1,
              y: 0,
              scale: 1,
            }}
            exit={{ opacity: 0, y: 36, scale: 0.98 }}
            transition={{ type: 'spring', stiffness: 360, damping: 32 }}
            className={cn(
              'relative z-10 flex w-full max-w-4xl flex-col overflow-hidden rounded-t-3xl border border-slate-200 bg-white shadow-2xl transition-[height,max-height] duration-300 ease-out sm:h-auto sm:max-h-[90vh] sm:rounded-2xl dark:border-slate-700/80 dark:bg-[#0E1320]',
              expandedMobile ? 'h-[94dvh] max-h-[94dvh]' : 'h-[78dvh] max-h-[78dvh]'
            )}
          >
            {/* Manija táctil con gesto drag="y" para expandir (94vh) / contraer (78vh) / cerrar en móvil */}
            <motion.div
              drag="y"
              dragConstraints={{ top: 0, bottom: 0 }}
              dragElastic={0.25}
              onDragEnd={(_, info) => {
                if (info.offset.y < -45) {
                  setExpandedMobile(true);
                } else if (info.offset.y > 70) {
                  if (expandedMobile) setExpandedMobile(false);
                  else onClose();
                }
              }}
              onClick={() => setExpandedMobile((v) => !v)}
              className="flex cursor-grab flex-col items-center py-2.5 sm:hidden active:cursor-grabbing"
              title="Arrastra hacia arriba para expandir o hacia abajo para cerrar"
            >
              <div className="h-1.5 w-11 rounded-full bg-slate-300 dark:bg-slate-600" />
            </motion.div>

            <div className="flex items-start justify-between border-b border-slate-200 px-5 pb-3.5 pt-1 sm:px-6 sm:py-4 dark:border-slate-800">
              <div className="min-w-0 pr-4">
                <h2 className="truncate text-lg font-bold tracking-tight text-slate-900 dark:text-white">
                  {title}
                </h2>
                {subtitle && (
                  <p className="mt-0.5 truncate text-xs text-slate-500 dark:text-slate-400">
                    {subtitle}
                  </p>
                )}
              </div>
              <button
                onClick={onClose}
                aria-label="Cerrar"
                className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700 dark:hover:bg-slate-800 dark:hover:text-slate-200 cursor-pointer"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <div className="flex-1 overflow-y-auto overscroll-contain p-5 sm:p-6">{children}</div>
          </motion.div>
        </div>
      )}
    </AnimatePresence>,
    document.body
  );
}

export function InfoTip({
  title,
  text,
  position = 'top',
  onOpenChange,
  className,
}: {
  title?: string;
  text: React.ReactNode;
  align?: 'left' | 'right' | 'center';
  position?: 'top' | 'bottom';
  onOpenChange?: (open: boolean) => void;
  className?: string;
}) {
  const [open, setOpen] = useState(false);
  const [coords, setCoords] = useState<{ top: number; left: number; width: number; placeBottom: boolean } | null>(null);
  const btnRef = useRef<HTMLButtonElement>(null);

  const computeCoords = () => {
    const el = btnRef.current;
    if (!el || typeof window === 'undefined') return;
    const rect = el.getBoundingClientRect();
    const vw = window.innerWidth;
    const vh = window.innerHeight;
    const margin = 12;
    const tipWidth = vw < 640 ? Math.min(vw - margin * 2, 340) : 288;
    const left =
      vw < 640
        ? Math.max(margin, (vw - tipWidth) / 2)
        : Math.max(margin, Math.min(rect.left + rect.width / 2 - tipWidth / 2, vw - tipWidth - margin));
    const preferBottom = position === 'bottom' || rect.top < 140;
    const placeBottom = preferBottom && rect.bottom + 140 < vh ? true : rect.top < 140;
    const top = placeBottom ? rect.bottom + 10 : Math.max(margin, rect.top - 10);
    setCoords({ top, left, width: tipWidth, placeBottom });
  };

  const toggleOpen = (next: boolean) => {
    if (next) computeCoords();
    setOpen(next);
    onOpenChange?.(next);
  };

  useEffect(() => {
    if (!open) return;
    const onScrollOrResize = () => computeCoords();
    window.addEventListener('scroll', onScrollOrResize, true);
    window.addEventListener('resize', onScrollOrResize);
    return () => {
      window.removeEventListener('scroll', onScrollOrResize, true);
      window.removeEventListener('resize', onScrollOrResize);
    };
  }, [open]);

  return (
    <span
      className={cn('relative inline-flex items-center align-middle', className)}
      onMouseEnter={(e) => {
        e.stopPropagation();
        toggleOpen(true);
      }}
      onMouseLeave={(e) => {
        e.stopPropagation();
        toggleOpen(false);
      }}
    >
      <button
        ref={btnRef}
        type="button"
        aria-label={title || 'Más información'}
        onClick={(e) => {
          e.stopPropagation();
          toggleOpen(!open);
        }}
        onFocus={() => toggleOpen(true)}
        onBlur={() => toggleOpen(false)}
        className="inline-flex h-5 w-5 items-center justify-center rounded-full text-slate-400 transition-all duration-150 hover:scale-110 hover:bg-blue-500/15 hover:text-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/30 dark:text-slate-400 dark:hover:text-blue-400 cursor-help"
      >
        <Info className="h-3.5 w-3.5" />
      </button>
      {typeof document !== 'undefined' &&
        createPortal(
          <AnimatePresence>
            {open && coords && (
              <motion.div
                role="tooltip"
                {...POPOVER_MOTION}
                style={{
                  position: 'fixed',
                  top: coords.top,
                  left: coords.left,
                  width: coords.width,
                  transform: coords.placeBottom ? 'none' : 'translateY(-100%)',
                }}
                className="pointer-events-none z-[120] rounded-xl border border-blue-400/40 bg-[#172033] p-3 text-left text-xs font-normal normal-case tracking-normal leading-relaxed text-slate-100 shadow-[0_20px_50px_-12px_rgba(0,0,0,0.85)] ring-1 ring-blue-500/25"
              >
                {title && <div className="mb-1 font-bold text-blue-300">{title}</div>}
                <div className="text-slate-200">{text}</div>
              </motion.div>
            )}
          </AnimatePresence>,
          document.body
        )}
    </span>
  );
}

/**
 * Tooltip rico en React Portal (reemplaza title="..." nativo de Windows/navegador).
 */
export function RichTooltip({
  content,
  children,
  className,
}: {
  content: React.ReactNode;
  children: React.ReactNode;
  className?: string;
}) {
  const [open, setOpen] = useState(false);
  const [coords, setCoords] = useState<{ top: number; left: number; width: number; placeBottom: boolean } | null>(null);
  const wrapRef = useRef<HTMLDivElement>(null);

  const updatePos = () => {
    const el = wrapRef.current;
    if (!el || typeof window === 'undefined') return;
    const rect = el.getBoundingClientRect();
    const vw = window.innerWidth;
    const vh = window.innerHeight;
    const margin = 12;
    const width = Math.min(310, vw - margin * 2);
    const left = Math.max(margin, Math.min(rect.left + rect.width / 2 - width / 2, vw - width - margin));
    const placeBottom = rect.top < 170 && rect.bottom + 170 < vh;
    const top = placeBottom ? rect.bottom + 10 : Math.max(margin, rect.top - 10);
    setCoords({ top, left, width, placeBottom });
  };

  return (
    <div
      ref={wrapRef}
      className={className}
      onMouseEnter={() => {
        updatePos();
        setOpen(true);
      }}
      onMouseLeave={() => setOpen(false)}
    >
      {children}
      {typeof document !== 'undefined' &&
        createPortal(
          <AnimatePresence>
            {open && coords && (
              <motion.div
                {...POPOVER_MOTION}
                style={{
                  position: 'fixed',
                  top: coords.top,
                  left: coords.left,
                  width: coords.width,
                  transform: coords.placeBottom ? 'none' : 'translateY(-100%)',
                }}
                className="pointer-events-none z-[115] rounded-2xl border border-blue-400/35 bg-[#172033] p-3 text-left text-xs text-slate-100 shadow-[0_24px_60px_-12px_rgba(0,0,0,0.9)] ring-1 ring-blue-500/20"
              >
                {content}
              </motion.div>
            )}
          </AnimatePresence>,
          document.body
        )}
    </div>
  );
}

/**
 * Panel flotante Nivel 3 (Desktop: popover elevado con flecha y sombra profunda;
 * Mobile < 640px: Bottom Sheet en document.body con gesto drag="y" para cerrar).
 */
export function ElevatedPopover({
  open,
  onClose,
  title,
  subtitle,
  align = 'left',
  widthClass = 'sm:w-80',
  children,
}: {
  open: boolean;
  onClose: () => void;
  title?: string;
  subtitle?: string;
  align?: 'left' | 'right';
  widthClass?: string;
  children: React.ReactNode;
}) {
  return (
    <>
      {/* Mobile Bottom Sheet montado en document.body (siempre anclado al viewport real) */}
      {typeof document !== 'undefined' &&
        createPortal(
          <AnimatePresence>
            {open && (
              <div className="sm:hidden">
                <motion.div
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  exit={{ opacity: 0 }}
                  transition={{ duration: 0.15 }}
                  onClick={(e) => {
                    e.stopPropagation();
                    onClose();
                  }}
                  className="fixed inset-0 z-[85] bg-slate-950/70 backdrop-blur-xs"
                />
                <motion.div
                  {...BOTTOM_SHEET_MOTION}
                  drag="y"
                  dragConstraints={{ top: 0, bottom: 0 }}
                  dragElastic={0.25}
                  onDragEnd={(_, info) => {
                    if (info.offset.y > 65) onClose();
                  }}
                  onClick={(e) => e.stopPropagation()}
                  className="fixed inset-x-0 bottom-0 z-[90] max-h-[75dvh] overflow-y-auto overscroll-contain rounded-t-3xl border-t border-blue-400/30 bg-white p-4 shadow-2xl dark:bg-[#172033]"
                >
                  <div className="mx-auto mb-3 h-1.5 w-10 rounded-full bg-slate-300 dark:bg-slate-600" />
                  {(title || subtitle) && (
                    <div className="mb-3 flex items-start justify-between gap-2 border-b border-slate-200 pb-2.5 dark:border-slate-700/80">
                      <div>
                        {title && <div className="text-sm font-bold text-slate-900 dark:text-white">{title}</div>}
                        {subtitle && <div className="text-[11px] text-slate-500 dark:text-slate-400">{subtitle}</div>}
                      </div>
                      <button
                        type="button"
                        onClick={onClose}
                        aria-label="Cerrar"
                        className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700 dark:hover:bg-slate-800 dark:hover:text-white cursor-pointer"
                      >
                        <X className="h-4 w-4" />
                      </button>
                    </div>
                  )}
                  {children}
                </motion.div>
              </div>
            )}
          </AnimatePresence>,
          document.body
        )}

      {/* Desktop Floating Panel Nivel 3 (>= 640px) */}
      <AnimatePresence>
        {open && (
          <motion.div
            {...POPOVER_MOTION}
            onClick={(e) => e.stopPropagation()}
            className={cn(
              'hidden sm:block absolute top-full z-[75] pt-2.5',
              align === 'right' ? 'right-0' : 'left-0',
              widthClass
            )}
          >
            <div className="relative rounded-2xl border border-blue-400/35 bg-white p-3.5 shadow-[0_24px_60px_-12px_rgba(0,0,0,0.55)] ring-1 ring-blue-500/20 dark:bg-[#172033] dark:shadow-[0_24px_64px_-12px_rgba(0,0,0,0.9)]">
              <div
                className={cn(
                  'absolute -top-1.5 h-3 w-3 rotate-45 border-l border-t border-blue-400/35 bg-white dark:bg-[#172033]',
                  align === 'right' ? 'right-6' : 'left-6'
                )}
              />
              {(title || subtitle) && (
                <div className="mb-2.5 flex items-start justify-between gap-2 border-b border-slate-200 pb-2 dark:border-slate-700/80">
                  <div>
                    {title && <div className="text-xs font-bold text-slate-900 dark:text-white">{title}</div>}
                    {subtitle && <div className="text-[10px] text-slate-500 dark:text-slate-400">{subtitle}</div>}
                  </div>
                </div>
              )}
              {children}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </>
  );
}
