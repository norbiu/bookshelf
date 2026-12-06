import { ro } from "../../i18n/ro";

export function Pagination({
  page,
  pageSize,
  total,
  onPage,
}: {
  page: number;
  pageSize: number;
  total: number;
  onPage: (page: number) => void;
}) {
  const pages = Math.max(1, Math.ceil(total / pageSize));
  if (pages <= 1) return null;
  return (
    <nav className="pagination" aria-label="Paginare">
      <button type="button" className="button button--secondary" disabled={page <= 1}
        onClick={() => onPage(page - 1)}>
        ← {ro.catalogue.previous}
      </button>
      <span>{ro.catalogue.pageOf(page, pages)}</span>
      <button type="button" className="button button--secondary" disabled={page >= pages}
        onClick={() => onPage(page + 1)}>
        {ro.catalogue.next} →
      </button>
    </nav>
  );
}
