import { expect, it, vi, afterEach } from "vitest";
import { detect } from "./index";
import pt from "./pt-BR/ui.json";
import en from "./en-US/ui.json";
import ptServices from "./pt-BR/services.json";
import enServices from "./en-US/services.json";
import { apiFetch } from "../services/http";

afterEach(() => vi.unstubAllGlobals());
it("synchronizes both catalogs", () => {
  for (const [a, b] of [
    [pt, en],
    [ptServices, enServices],
  ]) {
    expect(Object.keys(a).sort()).toEqual(Object.keys(b).sort());
    expect(
      Object.values(a)
        .concat(Object.values(b))
        .every((value) => value.trim()),
    ).toBe(true);
  }
});
it("detects supported regions and defaults to Portuguese", () => {
  expect(detect(["fr", "en-GB"])).toBe("en-US");
  expect(detect(["pt-PT", "en"])).toBe("pt-BR");
  expect(detect(["fr"])).toBe("pt-BR");
});
it("preserves cancellation, content type and validation messages", async () => {
  const request = vi
    .fn()
    .mockResolvedValue(
      Response.json({ detail: [{ msg: "Bad ID" }] }, { status: 422 }),
    );
  vi.stubGlobal("fetch", request);
  const signal = new AbortController().signal;
  await expect(
    apiFetch("/triage", "read", {
      signal,
      headers: { "Content-Type": "application/json" },
    }),
  ).rejects.toThrow("Bad ID");
  const init = request.mock.calls[0][1];
  expect(init.signal).toBe(signal);
  expect(init.headers.get("Content-Type")).toBe("application/json");
  expect(init.headers.get("Accept-Language")).toMatch(/^(pt-BR|en-US)$/);
});
