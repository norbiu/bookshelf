import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { makeBook, mockFetch, renderWithProviders } from "../../test/utils";
import { NewBookPage } from "./BookFormPage";

afterEach(() => vi.unstubAllGlobals());

function bodyOf(fetchMock: ReturnType<typeof mockFetch>, call: number) {
  return JSON.parse(String(fetchMock.mock.calls[call]?.[1]?.body));
}

describe("book form", () => {
  it("requires a title before sending anything", async () => {
    const fetchMock = mockFetch({ body: {} });
    renderWithProviders(<NewBookPage />);
    await userEvent.click(screen.getByRole("button", { name: "Salvează" }));
    expect(screen.getByText("Titlul este obligatoriu.")).toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("sends ages in months and empty fields as null", async () => {
    const user = userEvent.setup();
    const fetchMock = mockFetch({ status: 201, body: makeBook({ id: "new" }) });
    renderWithProviders(<NewBookPage />);
    await user.type(screen.getByLabelText("Titlu *"), "Povești");
    await user.type(screen.getByLabelText("Autorul 1"), "Ion Creangă");
    const [pubMinYears] = screen.getAllByLabelText("De la – ani");
    await user.type(pubMinYears!, "3");
    const [, customMaxMonths] = screen.getAllByLabelText("Până la – luni");
    await user.type(customMaxMonths!, "9");
    await user.click(screen.getByLabelText("Deținem cartea"));
    await user.click(screen.getByRole("button", { name: "Salvează" }));

    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
    const body = bodyOf(fetchMock, 0);
    expect(body).toMatchObject({
      title: "Povești",
      subtitle: null,
      isbn: null,
      owned: true,
      has_read: false,
      wishlist_override: null,
      publisher_age_min_months: 36,
      publisher_age_max_months: null,
      custom_age_min_months: null,
      custom_age_max_months: 9,
      authors: [{ name: "Ion Creangă" }],
    });
    await waitFor(() => expect(screen.getByTestId("location")).toHaveTextContent("/carti/new"));
  });

  it("asks the user to resolve an author collision and resends the choice", async () => {
    const user = userEvent.setup();
    const fetchMock = mockFetch(
      {
        status: 409,
        body: {
          error: {
            code: "author_name_collision",
            message: "Există deja un autor cu un nume asemănător.",
            details: {
              collisions: [
                { index: 0, name: "Ion Creanga", candidates: [{ id: "a1", name: "Ion Creangă" }] },
              ],
            },
          },
        },
      },
      { status: 201, body: makeBook({ id: "new" }) },
    );
    renderWithProviders(<NewBookPage />);
    await user.type(screen.getByLabelText("Titlu *"), "Amintiri");
    await user.type(screen.getByLabelText("Autorul 1"), "Ion Creanga");
    await user.click(screen.getByRole("button", { name: "Salvează" }));

    const dialog = await screen.findByRole("dialog", { name: "Autori cu nume asemănătoare" });
    const existing = screen.getByLabelText("Folosește autorul existent „Ion Creangă”");
    expect(existing).toBeChecked(); // the proposed default
    expect(dialog).toBeInTheDocument();
    await user.click(screen.getByLabelText("Creează un autor nou, separat: „Ion Creanga”"));
    await user.click(screen.getByRole("button", { name: "Confirmă și salvează" }));

    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(2));
    expect(bodyOf(fetchMock, 1).authors).toEqual([{ name: "Ion Creanga", create_new: true }]);
  });

  it("reuses the chosen existing author by id", async () => {
    const user = userEvent.setup();
    const fetchMock = mockFetch(
      {
        status: 409,
        body: {
          error: {
            code: "author_name_collision",
            message: "x",
            details: {
              collisions: [
                { index: 0, name: "ion creanga", candidates: [{ id: "a1", name: "Ion Creangă" }] },
              ],
            },
          },
        },
      },
      { status: 201, body: makeBook({ id: "new" }) },
    );
    renderWithProviders(<NewBookPage />);
    await user.type(screen.getByLabelText("Titlu *"), "Amintiri");
    await user.type(screen.getByLabelText("Autorul 1"), "ion creanga");
    await user.click(screen.getByRole("button", { name: "Salvează" }));
    await user.click(await screen.findByRole("button", { name: "Confirmă și salvează" }));
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(2));
    expect(bodyOf(fetchMock, 1).authors).toEqual([{ id: "a1" }]);
  });

  it("shows server-side ISBN errors on the field", async () => {
    const user = userEvent.setup();
    mockFetch({
      status: 422,
      body: { error: { code: "invalid_isbn", message: "ISBN-ul nu este valid." } },
    });
    renderWithProviders(<NewBookPage />);
    await user.type(screen.getByLabelText("Titlu *"), "X");
    await user.type(screen.getByLabelText("ISBN"), "123");
    await user.click(screen.getByRole("button", { name: "Salvează" }));
    expect(await screen.findByText("ISBN-ul nu este valid.")).toBeInTheDocument();
    expect(screen.getByLabelText("ISBN")).toHaveAttribute("aria-invalid", "true");
  });

  it("links to the existing book on a duplicate ISBN", async () => {
    const user = userEvent.setup();
    mockFetch({
      status: 409,
      body: { error: { code: "duplicate_isbn", message: "x", details: { book_id: "b7" } } },
    });
    renderWithProviders(<NewBookPage />);
    await user.type(screen.getByLabelText("Titlu *"), "X");
    await user.click(screen.getByRole("button", { name: "Salvează" }));
    expect(await screen.findByRole("link", { name: "Deschide cartea existentă" })).toHaveAttribute(
      "href",
      "/carti/b7",
    );
  });
});
