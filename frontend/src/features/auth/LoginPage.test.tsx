import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { mockFetch, renderWithProviders } from "../../test/utils";
import { LoginPage } from "./LoginPage";

afterEach(() => vi.unstubAllGlobals());

describe("LoginPage", () => {
  it("shows the generic Romanian error on wrong credentials", async () => {
    const user = userEvent.setup();
    mockFetch(
      { status: 401, body: { error: { code: "not_authenticated", message: "x" } } }, // /auth/me
      {
        status: 401,
        body: {
          error: { code: "invalid_credentials", message: "Numele de utilizator sau parola sunt greșite." },
        },
      },
    );
    renderWithProviders(<LoginPage />, { route: "/autentificare" });
    await user.type(await screen.findByLabelText("Nume de utilizator"), "familia");
    await user.type(screen.getByLabelText("Parolă"), "gresit");
    await user.click(screen.getByRole("button", { name: "Intră" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Numele de utilizator sau parola sunt greșite.",
    );
  });

  it("logs in and leaves the login page", async () => {
    const user = userEvent.setup();
    const fetchMock = mockFetch(
      { status: 401, body: { error: { code: "not_authenticated", message: "x" } } },
      { body: { user: { username: "familia" }, csrf_token: "t" } },
    );
    renderWithProviders(<LoginPage />, { route: "/autentificare" });
    await user.type(await screen.findByLabelText("Nume de utilizator"), "familia");
    await user.type(screen.getByLabelText("Parolă"), "parola-buna");
    await user.click(screen.getByRole("button", { name: "Intră" }));
    await waitFor(() => expect(screen.getByTestId("location")).toHaveTextContent(/^\/$/));
    expect(JSON.parse(String(fetchMock.mock.calls[1]?.[1]?.body))).toEqual({
      username: "familia",
      password: "parola-buna",
    });
  });
});
