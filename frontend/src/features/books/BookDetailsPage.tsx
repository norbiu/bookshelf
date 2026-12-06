import { Link, useParams } from "react-router";
import { useBook } from "../../api/books";
import { Cover } from "../../components/Cover";
import { ErrorState, Loading } from "../../components/StateViews";
import { languageLabel } from "../../i18n/languages";
import { ro } from "../../i18n/ro";
import { BookBadges } from "../catalogue/BookCard";
import { formatAgeRange } from "./age";
import { DeleteBook } from "./DeleteBook";

function Row({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="details__row">
      <dt>{label}</dt>
      <dd>{children}</dd>
    </div>
  );
}

export function BookDetailsPage() {
  const { id } = useParams();
  const book = useBook(id);

  if (book.isPending) return <Loading />;
  if (book.isError) return <ErrorState error={book.error} onRetry={() => book.refetch()} />;

  const b = book.data;
  const age = formatAgeRange(b.effective_age_min_months, b.effective_age_max_months);
  const publisherAge = formatAgeRange(b.publisher_age_min_months, b.publisher_age_max_months);
  const familyAge = formatAgeRange(b.custom_age_min_months, b.custom_age_max_months);

  return (
    <article className="details">
      <Link to="/" className="back-link">← {ro.common.back}</Link>
      <div className="details__hero">
        <Cover url={b.cover_url} title={b.title} size="large" />
        <div>
          <h1>{b.title}</h1>
          {b.subtitle && <p className="details__subtitle">{b.subtitle}</p>}
          <p className="details__authors">
            {b.authors.length === 0
              ? ro.book.noAuthors
              : b.authors.map((a, i) => (
                  <span key={a.id}>
                    {i > 0 && ", "}
                    <Link to={`/?author=${a.id}&author_name=${encodeURIComponent(a.name)}`}>{a.name}</Link>
                  </span>
                ))}
          </p>
          <BookBadges book={b} />
        </div>
      </div>

      <dl className="details__list">
        <Row label={ro.book.effectiveAge}>
          {age ? (
            <>
              {age}{" "}
              <span className="muted">
                ({b.effective_age_source === "custom" ? ro.book.ageFromFamily : ro.book.ageFromPublisher})
              </span>
            </>
          ) : (
            ro.book.noAge
          )}
        </Row>
        {publisherAge && b.effective_age_source === "custom" && (
          <Row label={ro.book.publisherAge}>{publisherAge}</Row>
        )}
        {familyAge && b.effective_age_source !== "custom" && (
          <Row label={ro.book.customAge}>{familyAge}</Row>
        )}
        {b.age_source_name && (
          <Row label={ro.book.ageSourceName}>
            {b.age_source_url ? (
              <a href={b.age_source_url} target="_blank" rel="noopener noreferrer">{b.age_source_name}</a>
            ) : (
              b.age_source_name
            )}
          </Row>
        )}
        {b.isbn13 && <Row label={ro.book.isbn}>{b.isbn13}</Row>}
        {b.publisher && <Row label={ro.book.publisher}>{b.publisher}</Row>}
        {b.publication_year !== null && <Row label={ro.book.publicationYear}>{b.publication_year}</Row>}
        {b.language && <Row label={ro.book.language}>{languageLabel(b.language)}</Row>}
        <Row label={ro.book.owned}>{b.owned ? ro.common.yes : ro.common.no}</Row>
        <Row label={ro.book.hasRead}>{b.has_read ? ro.common.yes : ro.common.no}</Row>
        {b.ever_borrowed && !b.currently_borrowed && <Row label={ro.book.everBorrowed}>{ro.common.yes}</Row>}
        <Row label={ro.book.added}>{new Date(b.created_at).toLocaleDateString("ro-RO")}</Row>
      </dl>

      {b.description && <p className="details__description">{b.description}</p>}

      <div className="details__actions">
        <Link to={`/carti/${b.id}/editare`} className="button button--primary">{ro.common.edit}</Link>
        <DeleteBook book={b} />
      </div>
    </article>
  );
}
