import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ApiError, api, setCsrfToken } from "./client";
import type { AuthResponse } from "./types";

export const meKey = ["auth", "me"] as const;

/** The current user, or null when not logged in. Restores the CSRF token after a reload. */
export function useMe() {
  return useQuery({
    queryKey: meKey,
    queryFn: async (): Promise<AuthResponse | null> => {
      try {
        const me = await api<AuthResponse>("/auth/me");
        setCsrfToken(me.csrf_token);
        return me;
      } catch (error) {
        if (error instanceof ApiError && error.status === 401) {
          setCsrfToken(null);
          return null;
        }
        throw error;
      }
    },
    staleTime: Infinity,
    retry: false,
  });
}

export function useLogin() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (credentials: { username: string; password: string }) =>
      api<AuthResponse>("/auth/login", { method: "POST", body: credentials }),
    onSuccess: (data) => {
      setCsrfToken(data.csrf_token);
      queryClient.setQueryData(meKey, data);
    },
  });
}

export function useLogout() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => api<void>("/auth/logout", { method: "POST" }),
    onSettled: () => {
      setCsrfToken(null);
      queryClient.clear();
      queryClient.setQueryData(meKey, null);
    },
  });
}
