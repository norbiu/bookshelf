import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { makeBook, mockFetch, renderWithProviders, requestUrl } from "../../test/utils";
import { DeleteBook } from "./DeleteBook";

afterEach(() => vi.unstubAllGlobals());

describe("DeleteBook", () => {
  it("asks again when the book has loan history, then confirms it", async () => {
    const user = userEvent.setup();
    const fetchMock = mockFetch(
      {
        status: 409,
        body: { error: { code: "book_has_loan_history", message: "x", details: { loan_count: 2 } } },
      },
      { status: 204 },
    );
    renderWithProviders(<DeleteBook book={makeBook()} />, { route: "/carti/b1" });
    await user.click(screen.getByRole("button", { name: "Șterge" }));
    await user.click(within_dialog_button("Șterge"));
    expect(await screen.findByText(/are 2 împrumuturi în istoric/)).toBeInTheDocument();
    expect(requestUrl(fetchMock, 0).searchParams.get("confirm_delete_history")).toBeNull();

    await user.click(screen.getByRole("button", { name: "Șterge cartea și istoricul" }));
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(2));
    expect(requestUrl(fetchMock, 1).searchParams.get("confirm_delete_history")).toBe("true");
    expect(fetchMock.mock.calls[1]?.[1]?.method).toBe("DELETE");
    await waitFor(() => expect(screen.getByTestId("location")).toHaveTextContent(/^\/$/));
  });

  it("disables deletion while the book is borrowed", () => {
    mockFetch({ status: 204 });
    renderWithProviders(<DeleteBook book={makeBook({ currently_borrowed: true })} />);
    expect(screen.getByRole("button", { name: "Șterge" })).toBeDisabled();
    expect(screen.getByText(/împrumutată acum/)).toBeInTheDocument();
  });

  it("shows the backend refusal for an active loan", async () => {
    const user = userEvent.setup();
    mockFetch({
      status: 409,
      body: { error: { code: "book_has_active_loan", message: "Cartea este împrumutată acum." } },
    });
    renderWithProviders(<DeleteBook book={makeBook()} />);
    await user.click(screen.getByRole("button", { name: "Șterge" }));
    await user.click(within_dialog_button("Șterge"));
    expect(await screen.findByRole("alert")).toHaveTextContent("Cartea este împrumutată acum.");
  });
});

function within_dialog_button(name: string): HTMLElement {
  const dialog = screen.getByRole("dialog");
  const button = Array.from(dialog.querySelectorAll("button")).find((b) => b.textContent === name);
  if (!button) throw new Error(`button ${name} not found`);
  return button;
}
