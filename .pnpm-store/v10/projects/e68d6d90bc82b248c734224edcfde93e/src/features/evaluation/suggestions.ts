import type { TicketSuggestion } from '../../types';

const normalize = (value: string) =>
  value.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase();

export function ticketIndex(
  history: TicketSuggestion[],
  cached: TicketSuggestion[],
) {
  const items = new Map<string, TicketSuggestion>();
  for (const ticket of history)
    if (!items.has(ticket.ticket_id)) items.set(ticket.ticket_id, ticket);
  for (const ticket of cached)
    if (ticket.ticket_title || !items.has(ticket.ticket_id))
      items.set(ticket.ticket_id, ticket);
  return Array.from(items.values(), (ticket) => ({
    ticket_id: ticket.ticket_id,
    ticket_title: ticket.ticket_title,
    search: normalize(ticket.ticket_id + ' ' + (ticket.ticket_title ?? '')),
  }));
}

export function matches(index: ReturnType<typeof ticketIndex>, input: string) {
  const query = normalize(input.trim().replace(/^#/, ''));
  if (!query) return index.slice(0, 8);
  const words = query.split(/\s+/);
  const rank = (id: string) =>
    id === query ? 0 : id.startsWith(query) ? 1 : 2;
  return index
    .filter((item) => words.every((w) => item.search.includes(w)))
    .sort((a, b) => rank(a.ticket_id) - rank(b.ticket_id))
    .slice(0, 8);
}
