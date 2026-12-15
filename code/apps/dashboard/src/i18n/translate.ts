import vi from "./vi.json";

const table = vi as Record<string, string>;

export function translate(key: string, params?: Record<string, string | number>): string {
  const template = table[key] ?? key;
  if (!params) {
    return template;
  }
  return template.replace(/\{(\w+)\}/g, (_, name: string) => String(params[name] ?? ""));
}

export function hasKey(key: string): boolean {
  return Object.prototype.hasOwnProperty.call(table, key);
}
