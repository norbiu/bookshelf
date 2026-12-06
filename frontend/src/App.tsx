import { useQueryClient } from "@tanstack/react-query";
import { useEffect } from "react";
import { Route, Routes } from "react-router";
import { meKey } from "./api/auth";
import { setUnauthorizedHandler } from "./api/client";
import { Layout } from "./components/Layout";
import { LoginPage } from "./features/auth/LoginPage";
import { RequireAuth } from "./features/auth/RequireAuth";
import { BookDetailsPage } from "./features/books/BookDetailsPage";
import { EditBookPage, NewBookPage } from "./features/books/BookFormPage";
import { CataloguePage } from "./features/catalogue/CataloguePage";
import { NotFoundPage } from "./pages/NotFoundPage";

export function App() {
  const queryClient = useQueryClient();
  useEffect(() => {
    // An expired or revoked session sends the user back to the login screen.
    setUnauthorizedHandler(() => queryClient.setQueryData(meKey, null));
    return () => setUnauthorizedHandler(null);
  }, [queryClient]);

  return (
    <Routes>
      <Route path="/autentificare" element={<LoginPage />} />
      <Route element={<RequireAuth />}>
        <Route element={<Layout />}>
          <Route index element={<CataloguePage />} />
          <Route path="carti/noua" element={<NewBookPage />} />
          <Route path="carti/:id" element={<BookDetailsPage />} />
          <Route path="carti/:id/editare" element={<EditBookPage />} />
          <Route path="*" element={<NotFoundPage />} />
        </Route>
      </Route>
    </Routes>
  );
}
