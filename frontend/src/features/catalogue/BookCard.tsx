import { Link } from "react-router";
import type { Book } from "../../api/types";
import { Cover } from "../../components/Cover";
import { ro } from "../../i18n/ro";
import { formatAgeRange } from "../books/age";

export function BookBadges({ book }: { book: Book }) {
  return (
    <ul className="badges" aria-label="Stare">
      {book.owned && <li className="badge badge--owned">{ro.book.badgeOwned}</li>}
      {book.has_read && <li className="badge badge--read">{ro.book.badgeRead}</li>}
      {book.currently_borrowed && <li className="badge badge--borrowed">{ro.book.badgeBorrowed}</li>}
      {book.discovery_eligible && <li className="badge badge--discovery">{ro.book.badgeDiscovery}</li>}
    </ul>
  );
}

export function BookCard({ book }: { book: Book }) {
  const age = formatAgeRange(book.effective_age_min_months, book.effective_age_max_months);
  return (
    <li>
      <Link to={`/carti/${book.id}`} className="book-card">
        <Cover url={book.cover_url} title={book.title} />
        <div className="book-card__body">
          <h3 className="book-card__title">{book.title}</h3>
          {book.subtitle && <p className="book-card__subtitle">{book.subtitle}</p>}
          <p className="book-card__authors">
            {book.authors.length ? book.authors.map((a) => a.name).join(", ") : ro.book.noAuthors}
          </p>
          <p className="book-card__age">{age ?? ro.book.noAge}</p>
          <BookBadges book={book} />
        </div>
      </Link>
    </li>
  );
}
