import { useEffect, useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router";
import { useBooks } from "../../api/books";
import type { SortKey } from "../../api/types";
import { EmptyState, ErrorState, Loading } from "../../components/StateViews";
import { useDebouncedValue } from "../../hooks/useDebouncedValue";
import { ro } from "../../i18n/ro";
import { BookCard } from "./BookCard";
import { FilterPanel } from "./FilterPanel";
import {
  activeFilterCount,
  filtersToParams,
  parseFilters,
  PAGE_SIZE,
  SORT_KEYS,
  toBookQuery,
  updateFilters,
  type CatalogueFilters,
} from "./filters";
import { Pagination } from "./Pagination";

export function CataloguePage() {
  const [params, setParams] = useSearchParams();
  const filters = useMemo(() => parseFilters(params), [params]);
  const [searchText, setSearchText] = useState(filters.search);
  const debouncedSearch = useDebouncedValue(searchText, 300);
  const filterCount = activeFilterCount(filters);
  const [showFilters, setShowFilters] = useState(filterCount > 0);

  const apply = (patch: Partial<CatalogueFilters>) =>
    setParams(filtersToParams(updateFilters(filters, patch)), { replace: true });

  useEffect(() => {
    if (debouncedSearch.trim() !== filters.search) {
      setParams(filtersToParams(updateFilters(filters, { search: debouncedSearch })), { replace: true });
    }
    // Only react to the debounced text, not to every filter change.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [debouncedSearch]);

  const books = useBooks(toBookQuery(filters));
  const isFiltered = filterCount > 0 || filters.search !== "";

  return (
    <section className="catalogue">
      <div className="catalogue__header">
        <h1>{ro.catalogue.title}</h1>
        <Link to="/carti/noua" className="button button--primary">
          + {ro.nav.addBook}
        </Link>
      </div>

      <div className="toolbar">
        <label className="visually-hidden" htmlFor="search">{ro.catalogue.searchLabel}</label>
        <input
          id="search"
          type="search"
          className="toolbar__search"
          placeholder={ro.catalogue.searchPlaceholder}
          value={searchText}
          onChange={(e) => setSearchText(e.target.value)}
        />
        <div className="toolbar__row">
          <button
            type="button"
            className="button button--secondary"
            aria-expanded={showFilters}
            onClick={() => setShowFilters((v) => !v)}
          >
            {showFilters ? ro.catalogue.hideFilters : ro.catalogue.filters}
            {filterCount > 0 && <span className="count">{filterCount}</span>}
          </button>
          <label className="visually-hidden" htmlFor="sort">{ro.catalogue.sort}</label>
          <select id="sort" value={filters.sort} onChange={(e) => apply({ sort: e.target.value as SortKey })}>
            {SORT_KEYS.map((key) => (
              <option key={key} value={key}>{ro.catalogue.sortOptions[key]}</option>
            ))}
          </select>
        </div>
      </div>

      {filters.author && (
        <div className="chips">
          <span className="chip">
            <span>{ro.catalogue.authorFilter(filters.authorName || "…")}</span>
            <button type="button" aria-label={ro.catalogue.removeAuthorFilter}
              onClick={() => apply({ author: "", authorName: "" })}>×</button>
          </span>
        </div>
      )}

      {showFilters && <FilterPanel filters={filters} onChange={apply} />}

      {books.isPending ? (
        <Loading />
      ) : books.isError ? (
        <ErrorState error={books.error} onRetry={() => books.refetch()} />
      ) : books.data.items.length === 0 ? (
        <EmptyState title={ro.catalogue.emptyTitle}>
          <p>{isFiltered ? ro.catalogue.emptyFiltered : ro.catalogue.emptyCatalogue}</p>
          {!isFiltered && (
            <Link to="/carti/noua" className="button button--primary">{ro.nav.addBook}</Link>
          )}
        </EmptyState>
      ) : (
        <>
          <p className="muted" aria-live="polite">{ro.catalogue.results(books.data.total)}</p>
          <ul className="book-list" aria-busy={books.isFetching}>
            {books.data.items.map((book) => (
              <BookCard key={book.id} book={book} />
            ))}
          </ul>
          <Pagination
            page={filters.page}
            pageSize={PAGE_SIZE}
            total={books.data.total}
            onPage={(page) => {
              setParams(filtersToParams({ ...filters, page }));
              window.scrollTo({ top: 0 });
            }}
          />
        </>
      )}
    </section>
  );
}
