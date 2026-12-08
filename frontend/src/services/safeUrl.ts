/** Only http(s) links are rendered as links: a source URL such as `javascript:alert(1)` is shown as plain text instead. */
export const safeHref = (u: string): string | null => {
  try { const x = new URL(u); return x.protocol === "http:" || x.protocol === "https:" ? x.href : null; } catch { return null; }
};
