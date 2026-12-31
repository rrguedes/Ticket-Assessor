import { locale, t } from '../i18n';
import type messages from '../i18n/pt-BR/services.json';

export async function apiFetch(
  path: string,
  fallback: keyof typeof messages,
  init?: RequestInit,
): Promise<Response> {
  const headers = new Headers(init?.headers);
  headers.set('Accept-Language', locale());
  const response = await fetch(path, { ...init, headers });
  if (response.ok) return response;

  const body = await response.json().catch(() => null);
  const detail = Array.isArray(body?.detail)
    ? body.detail.map((issue: { msg?: string }) => issue?.msg).filter(Boolean).join(' ')
    : body?.detail;
  throw new Error(
    typeof detail === 'string' && detail.trim() && response.status !== 500
      ? detail
      : t(`services.${fallback}`),
  );
}
