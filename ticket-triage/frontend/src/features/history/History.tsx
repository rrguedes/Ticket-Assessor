import { useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import {
  ArrowRight,
  ChevronRight,
  Clock3,
  RefreshCw,
  Search,
} from 'lucide-react';
import { date, filterRows } from '../../utils';
import type { Row, Evaluation, Check } from '../../types';
import { versions } from '../../services/api';
import { Score, Pager, Empty, Download } from '../../components/Common';
import { Result } from '../evaluation/Result';
const checkLabels: Record<Check, string> = {
  documents: 'Modos de operação',
  requirements: 'Cobertura de requisitos',
  test_cases: 'Casos de teste',
  existing_defects: 'Defeitos similares',
  additional_coverage: 'Cobertura adicional',
  requirement_review: 'Revisão de requisitos',
};

function RecordedChecks({ row }: { row: Row }) {
  const checks = new Set(row.requested_checks);
  if (row.has_proposals) checks.add('additional_coverage');
  if (row.has_requirements) checks.add('requirement_review');
  return (
    <span className="record-checks" aria-label="Consultas adicionais">
      {[...checks].map((key) => (
        <span className="badge neutral" key={key}>
          {checkLabels[key]}
        </span>
      ))}
      {!checks.size && (
        <small>
          {row.requested_checks
            ? 'Sem consultas adicionais'
            : 'Consultas não registradas'}
        </small>
      )}
    </span>
  );
}

export function Records({
  rows,
  recent = false,
}: {
  rows: Row[];
  recent?: boolean;
}) {
  return (
    <div className="records">
      {recent && (
        <div className="row between recent">
          <h2 className="row">
            <Clock3 />
            Avaliações recentes
          </h2>
          <Link to="/history">
            Ver histórico <ArrowRight />
          </Link>
        </div>
      )}
      {rows.length ? (
        <>
          <div className="record heads">
            <span>Ticket e consultas</span>
            <span>Tipo</span>
            <span>Nota</span>
            <span>Avaliado em</span>
          </div>
          {rows.map((r) => (
            <Link
              className="record"
              key={r.id}
              to={'/history/' + r.ticket_id + '/' + r.id}
            >
              <span className="record-info">
                <span className="ticket">
                  <b className="ticket-id">#{r.ticket_id}</b>
                  <span title={r.ticket_title || ''}>
                    {r.ticket_title || 'Sem título'}
                  </span>
                </span>
                <RecordedChecks row={r} />
              </span>
              <span className="type">{r.ticket_type || '—'}</span>
              <Score score={r.score} />
              <time>{date(r.evaluated_at)}</time>
              <ChevronRight />
            </Link>
          ))}
        </>
      ) : (
        <Empty>Nenhuma avaliação encontrada.</Empty>
      )}
    </div>
  );
}
export function History({
  rows,
  refresh,
}: {
  rows: Row[];
  refresh: () => void;
}) {
  const [q, setQuery] = useState(''),
    [days, setDays] = useState(0),
    [band, setBand] = useState(''),
    [sort, setSort] = useState('new'),
    [page, setPage] = useState(0);
  const filtered = filterRows(rows, q, days, band, sort);
  return (
    <div className="stack">
      <div className="row between">
        <h1>Histórico</h1>
        <Link to="/reports?history=1">Consolidar avaliações</Link>
      </div>
      <div className="row filters" onChange={() => setPage(0)}>
        <label className="search">
          <Search />
          <input
            type="search"
            aria-label="Buscar por ID ou título"
            placeholder="Buscar por ID ou título"
            value={q}
            onChange={(e) => setQuery(e.target.value)}
          />
        </label>
        <select
          aria-label="Período"
          value={days}
          onChange={(e) => setDays(+e.target.value)}
        >
          <option value={0}>Todo o período</option>
          {[7, 30, 90].map((n) => (
            <option key={n} value={n}>
              Últimos {n} dias
            </option>
          ))}
        </select>
        <select
          aria-label="Nota"
          value={band}
          onChange={(e) => setBand(e.target.value)}
        >
          <option value="">Todas as notas</option>
          <option value="low">Abaixo de 6</option>
          <option value="mid">6 a menos de 8</option>
          <option value="high">8 ou mais</option>
        </select>
        <select
          aria-label="Ordenar"
          value={sort}
          onChange={(e) => setSort(e.target.value)}
        >
          <option value="new">Mais recentes</option>
          <option value="old">Mais antigas</option>
          <option value="score">Maior nota</option>
          <option value="lowest">Menor nota</option>
        </select>
        <button onClick={refresh} aria-label="Atualizar">
          <RefreshCw />
        </button>
      </div>
      <div className="row between">
        <small>{filtered.length} avaliações</small>
        <Download value={filtered} name="historico" />
      </div>
      <section className="panel">
        <Records rows={filtered.slice(page * 12, page * 12 + 12)} />
        <Pager
          page={page}
          more={filtered.length > (page + 1) * 12}
          onChange={setPage}
        />
      </section>
    </div>
  );
}
export function Detail({
  base,
  repeat,
}: {
  base: string;
  repeat: (i: Evaluation) => void;
}) {
  const { ticket = '', id } = useParams();
  const { data, error } = useQuery({
    queryKey: ['versions', ticket],
    queryFn: () => versions(ticket),
  });
  const [other, setOther] = useState(0);
  const current = data?.find((i) => String(i.id) === id),
    compare = data?.find((i) => i.id === other);
  return (
    <div className="stack">
      <div className="row between">
        <Link to="/history">← Histórico</Link>
        {data && data.length > 1 && (
          <select
            aria-label="Comparar avaliações"
            value={other}
            onChange={(e) => setOther(+e.target.value)}
          >
            <option value={0}>Comparar com outra avaliação</option>
            {data
              .filter((i) => i !== current)
              .map((i) => (
                <option key={i.id} value={i.id}>
                  {date(i.evaluated_at)} · Nota {i.score}
                </option>
              ))}
          </select>
        )}
      </div>
      {current ? (
        <div className={compare ? 'comparison' : ''}>
          <Result historical item={current} base={base} repeat={repeat} />
          {compare && <Result historical item={compare} base={base} />}
        </div>
      ) : (
        <Empty>
          {error?.message ||
            (data ? 'Registro não encontrado.' : 'Carregando…')}
        </Empty>
      )}
    </div>
  );
}
