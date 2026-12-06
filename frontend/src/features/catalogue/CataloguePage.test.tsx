import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { makeBook, mockFetch, renderWithProviders, requestUrl } from "../../test/utils";
import { CataloguePage } from "./CataloguePage";

const page = (items = [makeBook()], total = items.length) => ({
  body: { items, page: 1, page_size: 20, total },
});

afterEach(() => vi.unstubAllGlobals());

describe("CataloguePage", () => {
  it("lists books with authors, age and badges", async () => {
    mockFetch(page([makeBook({ owned: true, discovery_eligible: false, cover_url: null })]));
    renderWithProviders(<CataloguePage />);
    expect(screen.getByRole("status")).toHaveTextContent("Se încarcă");
    expect(await screen.findByText("Povești")).toBeInTheDocument();
    expect(screen.getByText("Ion Creangă")).toBeInTheDocument();
    expect(screen.getByText("3–6 ani")).toBeInTheDocument();
    expect(screen.getByText("Deținută")).toBeInTheDocument();
    expect(screen.getByText("1 carte")).toBeInTheDocument();
  });

  it("shows the empty catalogue state", async () => {
    mockFetch(page([]));
    renderWithProviders(<CataloguePage />);
    expect(await screen.findByText("Biblioteca e goală. Adaugă prima carte!")).toBeInTheDocument();
  });

  it("shows a filtered empty state", async () => {
    mockFetch(page([]));
    renderWithProviders(<CataloguePage />, { route: "/?owned=true" });
    expect(
      await screen.findByText("Nicio carte nu se potrivește căutării sau filtrelor."),
    ).toBeInTheDocument();
  });

  it("shows the server error and retries", async () => {
    const fetchMock = mockFetch(
      { status: 500, body: { error: { code: "internal_error", message: "Eroare de server." } } },
      page(),
    );
    renderWithProviders(<CataloguePage />);
    expect(await screen.findByRole("alert")).toHaveTextContent("Eroare de server.");
    await userEvent.click(screen.getByRole("button", { name: "Încearcă din nou" }));
    expect(await screen.findByText("Povești")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });

  it("sends filters from the URL to the API", async () => {
    const fetchMock = mockFetch(page());
    renderWithProviders(<CataloguePage />, {
      route: "/?search=povesti&owned=false&missing_age_range=true&sort=-created_at&page=2",
    });
    await screen.findByText("Povești");
    const url = requestUrl(fetchMock);
    expect(url.pathname).toBe("/api/books");
    expect(Object.fromEntries(url.searchParams)).toEqual({
      search: "povesti",
      owned: "false",
      missing_age_range: "true",
      sort: "-created_at",
      page: "2",
      page_size: "20",
    });
  });

  it("applies a filter and resets to the first page", async () => {
    const user = userEvent.setup();
    const fetchMock = mockFetch(page());
    renderWithProviders(<CataloguePage />, { route: "/?page=3" });
    await screen.findByText("Povești");
    await user.click(screen.getByRole("button", { name: /Filtre/ }));
    await user.selectOptions(screen.getByLabelText("Împrumutate acum"), "true");
    await waitFor(() => {
      expect(requestUrl(fetchMock).searchParams.get("currently_borrowed")).toBe("true");
    });
    expect(requestUrl(fetchMock).searchParams.get("page")).toBe("1");
    expect(screen.getByTestId("location")).toHaveTextContent("/?currently_borrowed=true");
  });

  it("filters by age entered as years and months", async () => {
    const user = userEvent.setup();
    const fetchMock = mockFetch(page());
    renderWithProviders(<CataloguePage />);
    await screen.findByText("Povești");
    await user.click(screen.getByRole("button", { name: /Filtre/ }));
    await user.type(screen.getByLabelText("Vârstă de la – ani"), "2");
    await user.type(screen.getByLabelText("Vârstă de la – luni"), "6");
    await waitFor(() => {
      expect(requestUrl(fetchMock).searchParams.get("age_min_months")).toBe("30");
    });
    expect(requestUrl(fetchMock).searchParams.get("age_max_months")).toBeNull();
  });

  it("debounces search input into the query", async () => {
    const user = userEvent.setup();
    const fetchMock = mockFetch(page());
    renderWithProviders(<CataloguePage />);
    await screen.findByText("Povești");
    await user.type(screen.getByRole("searchbox"), "Creangă");
    await waitFor(() => {
      expect(requestUrl(fetchMock).searchParams.get("search")).toBe("Creangă");
    });
  });

  it("changes the sort order", async () => {
    const user = userEvent.setup();
    const fetchMock = mockFetch(page());
    renderWithProviders(<CataloguePage />);
    await screen.findByText("Povești");
    await user.selectOptions(screen.getByLabelText("Ordonează"), "author");
    await waitFor(() => expect(requestUrl(fetchMock).searchParams.get("sort")).toBe("author"));
  });

  it("paginates", async () => {
    const user = userEvent.setup();
    window.scrollTo = vi.fn();
    const fetchMock = mockFetch(page([makeBook()], 45));
    renderWithProviders(<CataloguePage />);
    expect(await screen.findByText("Pagina 1 din 3")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /Înainte/ }));
    await waitFor(() => expect(requestUrl(fetchMock).searchParams.get("page")).toBe("2"));
  });

  it("shows and removes the author filter chip", async () => {
    const user = userEvent.setup();
    const fetchMock = mockFetch(page());
    renderWithProviders(<CataloguePage />, { route: "/?author=a1&author_name=Ion%20Creang%C4%83" });
    await screen.findByText("Autor: Ion Creangă");
    expect(requestUrl(fetchMock).searchParams.get("author")).toBe("a1");
    await user.click(screen.getByRole("button", { name: "Elimină filtrul de autor" }));
    await waitFor(() => expect(requestUrl(fetchMock).searchParams.get("author")).toBeNull());
  });
});
