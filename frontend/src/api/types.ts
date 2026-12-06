/** Typed contracts for the backend API (see docs/API_SPEC.md). */

export type AgeSource = "custom" | "publisher";

export interface Author {
  id: string;
  name: string;
}

export interface Book {
  id: string;
  title: string;
  subtitle: string | null;
  isbn13: string | null;
  publisher: string | null;
  publication_year: number | null;
  language: string | null;
  description: string | null;
  cover_url: string | null;
  publisher_age_min_months: number | null;
  publisher_age_max_months: number | null;
  custom_age_min_months: number | null;
  custom_age_max_months: number | null;
  age_source_url: string | null;
  age_source_name: string | null;
  owned: boolean;
  has_read: boolean;
  wishlist_override: boolean | null;
  created_at: string;
  updated_at: string;
  authors: Author[];
  effective_age_min_months: number | null;
  effective_age_max_months: number | null;
  effective_age_source: AgeSource | null;
  currently_borrowed: boolean;
  ever_borrowed: boolean;
  discovery_eligible: boolean;
}

export type AuthorRef = { id: string } | { name: string } | { name: string; create_new: true };

export interface BookInput {
  title: string;
  subtitle: string | null;
  isbn: string | null;
  publisher: string | null;
  publication_year: number | null;
  language: string | null;
  description: string | null;
  cover_url: string | null;
  publisher_age_min_months: number | null;
  publisher_age_max_months: number | null;
  custom_age_min_months: number | null;
  custom_age_max_months: number | null;
  age_source_url: string | null;
  age_source_name: string | null;
  owned: boolean;
  has_read: boolean;
  wishlist_override: boolean | null;
  authors: AuthorRef[];
}

export interface Page<T> {
  items: T[];
  page: number;
  page_size: number;
  total: number;
}

export type SortKey = "title" | "-title" | "created_at" | "-created_at" | "author" | "-author";

export interface BookQuery {
  search?: string;
  author?: string;
  language?: string;
  age_min_months?: number;
  age_max_months?: number;
  missing_age_range?: boolean;
  owned?: boolean;
  has_read?: boolean;
  currently_borrowed?: boolean;
  ever_borrowed?: boolean;
  discovery?: boolean;
  page?: number;
  page_size?: number;
  sort?: SortKey;
}

export interface AuthResponse {
  user: { username: string };
  csrf_token: string;
}

export interface FieldError {
  loc: string[];
  message: string;
}

export interface AuthorCollision {
  index: number;
  name: string;
  candidates: Author[];
}

export interface ErrorBody {
  error: {
    code: string;
    message: string;
    details?: {
      fields?: FieldError[];
      collisions?: AuthorCollision[];
      book_id?: string;
      loan_count?: number;
      retry_after_seconds?: number;
    };
  };
}
