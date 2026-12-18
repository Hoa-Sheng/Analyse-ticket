/** Retour là où l'on était, mais jamais vers un autre site (« //hote » ou « /\hote » seraient externes). */
export function safePath(next: unknown): string {
  return typeof next === 'string' && /^\/(?![/\\])/.test(next) ? next : '/'
}
