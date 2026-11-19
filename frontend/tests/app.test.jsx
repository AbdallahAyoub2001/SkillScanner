import React from "react";
import { beforeEach, afterEach, expect, test, vi } from "vitest";
import { render, screen, waitFor, cleanup } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { App } from "../src/App";
beforeEach(() => {
  vi.stubGlobal(
    "fetch",
    vi.fn((url) =>
      Promise.resolve({
        ok: true,
        json: async () =>
          url.endsWith("health")
            ? { model_status: "ready" }
            : { name: "hello", files: [{ path: "SKILL.md", size: 50 }] },
      }),
    ),
  );
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});
test("validate before showing submit, then display a prediction", async () => {
  const user = userEvent.setup();
  render(<App />);
  expect(screen.queryByRole("button", { name: /Inspect skill/ })).toBeNull();
  await user.upload(
    screen.getByLabelText("Choose skill files"),
    new File(["test"], "SKILL.md", { type: "text/markdown" }),
  );
  const submit = await screen.findByRole("button", { name: /Inspect skill/ });
  fetch.mockResolvedValueOnce({
    ok: true,
    json: async () => ({
      name: "hello",
      file_count: 1,
      label: "Normal",
      confidence: 0.8,
      probabilities: { Normal: 0.8, Suspicious: 0.15, Malicious: 0.05 },
      features: [],
      explanation_note: "No explanations available.",
    }),
  });
  await user.click(submit);
  expect(
    await screen.findByRole("heading", { name: "Analysis results" }),
  ).toBeTruthy();
  expect(screen.getByText("80%")).toBeTruthy();
  await user.click(screen.getByRole("button", { name: /Inspect another/ }));
  expect(screen.queryByRole("button", { name: /Inspect skill/ })).toBeNull();
});
test("show validation errors without exposing submit", async () => {
  const user = userEvent.setup();
  render(<App />);
  await waitFor(() => expect(screen.getByText("Model connected")).toBeTruthy());
  fetch.mockResolvedValueOnce({
    ok: false,
    json: async () => ({ detail: "Select exactly one SKILL.md." }),
  });
  await user.upload(
    screen.getByLabelText("Choose skill files"),
    new File(["x"], "main.py"),
  );
  expect(await screen.findByRole("alert")).toBeTruthy();
  expect(screen.queryByRole("button", { name: /Inspect skill/ })).toBeNull();
});
