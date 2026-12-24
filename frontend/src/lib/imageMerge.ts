/**
 * Combina múltiples fotos (ej. DNI Frente + Dorso, o Libreta Sanitaria 2 páginas)
 * verticalmente en una única imagen JPEG nítida y liviana lista para subir como 1 documento.
 */
export async function mergeImagesToSingleFile(
  files: File[],
  outputBaseName = 'documento_unificado'
): Promise<File> {
  const bitmaps: HTMLImageElement[] = [];

  for (const f of files) {
    const url = URL.createObjectURL(f);
    try {
      const img = await new Promise<HTMLImageElement>((resolve, reject) => {
        const el = new Image();
        el.onload = () => resolve(el);
        el.onerror = () => reject(new Error(`No se pudo leer la imagen ${f.name}`));
        el.src = url;
      });
      bitmaps.push(img);
    } finally {
      URL.revokeObjectURL(url);
    }
  }

  const maxTargetWidth = 1400;
  const padding = 24;
  const targetWidth = Math.min(
    maxTargetWidth,
    Math.max(...bitmaps.map((b) => b.naturalWidth || b.width || 800))
  );

  const scaled = bitmaps.map((img) => {
    const w = img.naturalWidth || img.width || targetWidth;
    const h = img.naturalHeight || img.height || 600;
    const ratio = targetWidth / w;
    return { img, w: targetWidth, h: Math.round(h * ratio) };
  });

  const totalHeight =
    scaled.reduce((acc, s) => acc + s.h, 0) + padding * (scaled.length + 1);

  const canvas = document.createElement('canvas');
  canvas.width = targetWidth + padding * 2;
  canvas.height = totalHeight;
  const ctx = canvas.getContext('2d');
  if (!ctx) throw new Error('No se pudo inicializar el lienzo para unir imágenes.');

  ctx.fillStyle = '#FFFFFF';
  ctx.fillRect(0, 0, canvas.width, canvas.height);

  let y = padding;
  for (const s of scaled) {
    ctx.drawImage(s.img, padding, y, s.w, s.h);
    y += s.h + padding;
  }

  const blob = await new Promise<Blob>((resolve, reject) => {
    canvas.toBlob(
      (b) => (b ? resolve(b) : reject(new Error('Error al generar imagen unificada.'))),
      'image/jpeg',
      0.86
    );
  });

  const safeName = outputBaseName.replace(/[^a-zA-Z0-9_-]/g, '_');
  return new File([blob], `${safeName}_${Date.now()}.jpg`, { type: 'image/jpeg' });
}
