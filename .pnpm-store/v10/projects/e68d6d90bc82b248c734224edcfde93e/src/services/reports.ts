export type Filters = {
  dataset: 'evaluation' | 'production';
  perspective: string;
  batch?: number;
  period: string;
  start?: string;
  end?: string;
  filters: Record<string, string>;
};
export type DataRow = Record<
  string,
  string | number | boolean | null | (string | number)[]
>;
export type Report = {
  project: string;
  url: string;
  choices: Record<string, string[]>;
  tables: Record<string, DataRow[]>;
};
async function request(path: string, body: unknown, signal?: AbortSignal) {
  const res = await fetch('/triage/reports' + path, {
    method: path.startsWith('/production/') ? 'PUT' : 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
    signal,
  });
  if (!res.ok)
    throw Error(
      'Não foi possível concluir a operação. Confira o lote e os filtros.',
    );
  return res;
}
export async function readReport(
  filters: Filters,
  signal: AbortSignal,
): Promise<Report> {
  return (await request('', filters, signal)).json();
}
export async function review(data: {
  id: number;
  confirmed: boolean;
  comment: string;
}) {
  await request('/production/' + data.id, {
    confirmed: data.confirmed,
    comment: data.comment,
  });
}
export async function download({
  filters,
  kind,
}: {
  filters: Filters;
  kind: string;
}) {
  const file = await (await request('/export/' + kind, filters)).blob();
  const a = document.createElement('a');
  a.href = URL.createObjectURL(file);
  a.download = 'relatorio.' + kind;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
