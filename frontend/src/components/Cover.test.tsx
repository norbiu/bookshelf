import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { Cover } from "./Cover";

describe("Cover", () => {
  it("shows a placeholder when there is no cover", () => {
    render(<Cover url={null} title="Povești" />);
    expect(screen.getByRole("img", { name: "Fără copertă" })).toHaveTextContent("P");
  });

  it("falls back to the placeholder when the image fails to load", () => {
    render(<Cover url="https://example.org/x.jpg" title="Amintiri" />);
    const image = screen.getByAltText("Coperta cărții „Amintiri”");
    fireEvent.error(image);
    expect(screen.getByRole("img", { name: "Fără copertă" })).toBeInTheDocument();
  });
});
