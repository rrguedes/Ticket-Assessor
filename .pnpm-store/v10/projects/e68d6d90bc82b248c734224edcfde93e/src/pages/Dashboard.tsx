import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { Link } from 'react-router-dom';
import type { Row } from '../types';
import { number } from '../utils';
import { Records } from '../features/history/History';
export default function Dashboard({ rows }: { rows: Row[] }) {
  const timed = rows.filter((r) => r.duration_seconds != null),
    cached = rows.filter((r) => r.cache_hit != null);
  const days = new Map<string, number[]>();
  for (const r of rows.slice().reverse()) {
    const d = new Date(r.evaluated_at).toLocaleDateString('pt-BR');
    days.set(d, [...(days.get(d) ?? []), r.score]);
  }
  const avg = (scores: number[]) =>
    scores.reduce((a, b) => a + b, 0) / scores.length;
  const series = Array.from(days, ([date, values]) => ({
    date,
    nota: +avg(values).toFixed(2),
  })).slice(-30);
  const cards = [
    ['Avaliações', rows.length],
    ['Nota média', rows.length ? number(avg(rows.map((r) => r.score))) : '—'],
    ['Notas abaixo de 6', rows.filter((r) => r.score < 6).length],
    ['Alta similaridade', rows.filter((r) => r.high_similarity).length],
    ['Cobertura consultada', rows.filter((r) => r.coverage_checked).length],
    [
      'Tempo médio',
      timed.length
        ? number(avg(timed.map((r) => r.duration_seconds!))) + ' s'
        : '—',
    ],
    [
      'Uso do cache',
      cached.length
        ? Math.round(
            (100 * cached.filter((r) => r.cache_hit).length) / cached.length,
          ) + '%'
        : '—',
    ],
  ];
  return (
    <div className="stack">
      <div className="row between">
        <h1>Visão geral</h1>
        <Link to="/reports">Ver indicadores</Link>
      </div>
      <div className="metrics">
        {cards.map(([label, value]) => (
          <article className="panel" key={label}>
            <small>{label}</small>
            <h2>{value}</h2>
          </article>
        ))}
      </div>
      <small>
        Tempo e cache do ticket consideram apenas avaliações com essas métricas.
        Alta similaridade indica uma possível duplicidade.
      </small>
      {series.length > 0 && (
        <section className="panel padded">
          <h2>Nota média por dia</h2>
          <small>Últimos 30 dias com avaliações</small>
          <ResponsiveContainer height={230} width="100%">
            <AreaChart data={series} margin={{ top: 24, right: 20, left: -24 }}>
              <CartesianGrid vertical={false} stroke="var(--line)" />
              <XAxis dataKey="date" tick={{ fontSize: 11 }} />
              <YAxis domain={[0, 10]} />
              <Tooltip contentStyle={{ background: 'var(--surface)' }} />
              <Area
                type="linear"
                dataKey="nota"
                name="Nota média"
                stroke="var(--accent)"
                fill="var(--soft)"
                strokeWidth={3}
                dot
              />
            </AreaChart>
          </ResponsiveContainer>
        </section>
      )}
      <div className="panel">
        <Records rows={rows.slice(0, 5)} recent />
      </div>
    </div>
  );
}
