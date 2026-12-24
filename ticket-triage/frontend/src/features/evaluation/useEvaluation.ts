import { useEffect, useRef, useState } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { evaluate } from '../../services/api';
import type { Check, Evaluation } from '../../types';
export function useEvaluation() {
  const client = useQueryClient();
  const ref = useRef<AbortController | null>(null);
  const [item, setItem] = useState<Evaluation>(),
    [error, setError] = useState(''),
    [preview, setPreview] = useState(''),
    [steps, setSteps] = useState<string[]>([]),
    [started, setStarted] = useState(0);
  useEffect(() => () => ref.current?.abort(), []);
  async function run(id: string, checks: Check[]) {
    if (ref.current) return;
    const controller = new AbortController();
    ref.current = controller;
    setStarted(Date.now());
    setItem(undefined);
    setError('');
    setPreview('');
    setSteps([]);
    try {
      const result = await evaluate(id, checks, controller.signal, (e) => {
        if (e.type === 'status') setSteps((prev) => [...prev, e.data]);
        if (e.type === 'preview') setPreview(e.data);
      });
      setItem(
        checks.includes('additional_coverage')
          ? {
              ...result,
              requested_checks: Array.from(
                new Set<Check>([...checks, 'test_cases']),
              ),
            }
          : result,
      );
      client.invalidateQueries();
    } catch (e) {
      setError(
        controller.signal.aborted
          ? 'Avaliação cancelada.'
          : e instanceof Error
            ? e.message
            : 'Falha na avaliação.',
      );
    } finally {
      ref.current = null;
      setStarted(0);
    }
  }
  return {
    run,
    item,
    error,
    preview,
    steps,
    started,
    cancel: () => ref.current?.abort(),
  };
}
