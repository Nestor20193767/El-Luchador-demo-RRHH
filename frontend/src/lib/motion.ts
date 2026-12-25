export const EASE_SMOOTH: [number, number, number, number] = [0.22, 1, 0.36, 1];

export const PAGE_TRANSITION = {
  initial: { opacity: 0, y: 8 },
  animate: { opacity: 1, y: 0 },
  exit: { opacity: 0, y: -4 },
  transition: { duration: 0.18, ease: EASE_SMOOTH },
};

export const POPOVER_MOTION = {
  initial: { opacity: 0, y: -6, scale: 0.97 },
  animate: { opacity: 1, y: 0, scale: 1 },
  exit: { opacity: 0, y: -4, scale: 0.97 },
  transition: { duration: 0.16, ease: EASE_SMOOTH },
};

export const BOTTOM_SHEET_MOTION = {
  initial: { opacity: 0, y: 40 },
  animate: { opacity: 1, y: 0 },
  exit: { opacity: 0, y: 32 },
  transition: { duration: 0.2, ease: EASE_SMOOTH },
};

export const SPRING_TAB = {
  type: 'spring' as const,
  stiffness: 420,
  damping: 32,
  mass: 0.7,
};
