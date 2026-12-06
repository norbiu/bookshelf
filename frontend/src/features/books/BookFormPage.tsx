import { Link, useNavigate, useParams } from "react-router";
import { useBook, useCreateBook, useUpdateBook } from "../../api/books";
import { ErrorState, Loading } from "../../components/StateViews";
import { ro } from "../../i18n/ro";
import { BookForm } from "./BookForm";

export function NewBookPage() {
  const navigate = useNavigate();
  const create = useCreateBook();
  return (
    <section className="form-page">
      <Link to="/" className="back-link">← {ro.common.back}</Link>
      <h1>{ro.form.newTitle}</h1>
      <BookForm
        submitLabel={ro.common.save}
        onSubmit={(input) => create.mutateAsync(input)}
        onSaved={(book) => navigate(`/carti/${book.id}`, { replace: true })}
      />
    </section>
  );
}

export function EditBookPage() {
  const { id = "" } = useParams();
  const navigate = useNavigate();
  const book = useBook(id);
  const update = useUpdateBook(id);
  if (book.isPending) return <Loading />;
  if (book.isError) return <ErrorState error={book.error} onRetry={() => book.refetch()} />;
  return (
    <section className="form-page">
      <Link to={`/carti/${id}`} className="back-link">← {ro.common.back}</Link>
      <h1>{ro.form.editTitle}</h1>
      <BookForm
        key={book.data.updated_at}
        book={book.data}
        submitLabel={ro.common.save}
        onSubmit={(input) => update.mutateAsync(input)}
        onSaved={(saved) => navigate(`/carti/${saved.id}`, { replace: true })}
      />
    </section>
  );
}
