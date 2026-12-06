import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "./client";
import type { Book, BookInput, BookQuery, Page } from "./types";

export const booksKey = ["books"] as const;

export function useBooks(query: BookQuery) {
  return useQuery({
    queryKey: [...booksKey, "list", query],
    queryFn: () => api<Page<Book>>("/books", { params: { ...query } }),
    placeholderData: keepPreviousData,
  });
}

export function useBook(id: string | undefined) {
  return useQuery({
    queryKey: [...booksKey, "detail", id],
    queryFn: () => api<Book>(`/books/${id}`),
    enabled: Boolean(id),
  });
}

export function useCreateBook() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: BookInput) => api<Book>("/books", { method: "POST", body: input }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: booksKey }),
  });
}

export function useUpdateBook(id: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: Partial<BookInput>) =>
      api<Book>(`/books/${id}`, { method: "PATCH", body: input }),
    onSuccess: (book) => {
      queryClient.setQueryData([...booksKey, "detail", id], book);
      return queryClient.invalidateQueries({ queryKey: [...booksKey, "list"] });
    },
  });
}

export function useDeleteBook() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, confirmHistory }: { id: string; confirmHistory: boolean }) =>
      api<void>(`/books/${id}`, {
        method: "DELETE",
        params: confirmHistory ? { confirm_delete_history: true } : {},
      }),
    onSuccess: (_data, { id }) => {
      queryClient.removeQueries({ queryKey: [...booksKey, "detail", id] });
      return queryClient.invalidateQueries({ queryKey: [...booksKey, "list"] });
    },
  });
}
