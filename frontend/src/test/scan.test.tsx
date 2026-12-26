import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen } from "@testing-library/react";
import { expect, test, vi } from "vitest";
import { ToastProvider } from "../components/toast";
import { api } from "../lib/api";
import { ComparePage } from "../pages/ComparePage";

test("marks only the places above the limit", async () => {
  URL.createObjectURL = vi.fn(() => "blob:picture");
  URL.revokeObjectURL = vi.fn();
  const post = vi.spyOn(api, "post").mockResolvedValue({
    before: "data:image/jpeg;base64,AA",
    after: "data:image/jpeg;base64,BB",
    cells: [
      { x: 0.2, y: 0.3, probability: 0.9 },
      { x: 0.5, y: 0.5, probability: 0.1 },
      { x: 0.7, y: 0.3, probability: 0.5 },
    ],
    cell: 0.06,
    limit: 0.45,
  });
  render(
    <QueryClientProvider client={new QueryClient()}>
      <ToastProvider>
        <ComparePage />
      </ToastProvider>
    </QueryClientProvider>,
  );
  fireEvent.click(screen.getByRole("button", { name: "Whole area" }));
  const file = new File(["x"], "area.jpg", { type: "image/jpeg" });
  for (const label of ["Picture before", "Picture after"])
    fireEvent.change(screen.getByLabelText(label), {
      target: { files: [file] },
    });
  fireEvent.change(screen.getByLabelText(/^Width of the first picture/), {
    target: { value: "250" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Scan the area" }));
  expect(
    await screen.findByText("2 of 3 places may have a destroyed building"),
  ).toBeVisible();
  expect(post.mock.calls[0][0]).toBe("/scan?width=250");
  expect(screen.getByTitle("90%")).toHaveStyle({ width: "6%" });
  expect(screen.queryByTitle("10%")).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Before" }));
  expect(screen.getByAltText("The area before the disaster")).toBeVisible();
});
