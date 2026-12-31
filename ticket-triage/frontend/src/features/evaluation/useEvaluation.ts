import { t as tr } from "../../i18n";
import { useEffect, useRef, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { evaluate } from "../../services/api";
import type { Check, Evaluation } from "../../types";
export function useEvaluation() {
  const client = useQueryClient();
  const ref = useRef<AbortController | null>(null);
  const [item, setItem] = useState<Evaluation>(),
    [error, setError] = useState(""),
    [preview, setPreview] = useState(""),
    [steps, setSteps] = useState<string[]>([]),
    [started, setStarted] = useState(0);
  useEffect(() => () => ref.current?.abort(), []);
  async function run(id: string, checks: Check[], incremental = false) {
    if (ref.current) return;
    const controller = new AbortController();
    ref.current = controller;
    setStarted(Date.now());
    setItem(undefined);
    setError("");
    setPreview("");
    setSteps([]);
    try {
      const result = await evaluate(
        id,
        checks,
        controller.signal,
        (e) => {
          if (e.type === "status") setSteps((prev) => [...prev, e.data]);
          if (e.type === "preview") setPreview(e.data);
        },
        incremental,
      );
      const selected = new Set(checks);
      if (selected.has("additional_coverage")) selected.add("test_cases");
      setItem({ ...result, requested_checks: [...selected] });
      client.invalidateQueries();
    } catch (e) {
      setError(
        controller.signal.aborted
          ? tr("ui.evaluationCanceled")
          : e instanceof Error
            ? e.message
            : tr("ui.evaluationFailed"),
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
