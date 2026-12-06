import { useState } from "react";
import { useNavigate } from "react-router";
import { useDeleteBook } from "../../api/books";
import { ApiError, errorMessage } from "../../api/client";
import type { Book } from "../../api/types";
import { Dialog } from "../../components/Dialog";
import { ro } from "../../i18n/ro";

type Step = "closed" | "confirm" | "history";

/** Two-step deletion. The backend makes the decision; this only asks for confirmation. */
export function DeleteBook({ book }: { book: Book }) {
  const navigate = useNavigate();
  const remove = useDeleteBook();
  const [step, setStep] = useState<Step>("closed");
  const [loanCount, setLoanCount] = useState(0);
  const [error, setError] = useState<string | null>(null);

  const close = () => {
    setStep("closed");
    setError(null);
  };

  const run = (confirmHistory: boolean) => {
    setError(null);
    remove.mutate(
      { id: book.id, confirmHistory },
      {
        onSuccess: () => navigate("/", { replace: true }),
        onError: (err) => {
          if (err instanceof ApiError && err.code === "book_has_loan_history") {
            setLoanCount(err.details.loan_count ?? 0);
            setStep("history");
          } else {
            setError(errorMessage(err));
          }
        },
      },
    );
  };

  return (
    <>
      <button type="button" className="button button--danger" onClick={() => setStep("confirm")}
        disabled={book.currently_borrowed}
        aria-describedby={book.currently_borrowed ? "delete-blocked" : undefined}>
        {ro.common.delete}
      </button>
      {book.currently_borrowed && (
        <p id="delete-blocked" className="muted small">{ro.delete.activeLoan}</p>
      )}
      {step !== "closed" && (
        <Dialog
          title={step === "confirm" ? ro.delete.confirmTitle : ro.delete.historyTitle}
          onClose={close}
          actions={
            <>
              <button type="button" className="button button--secondary" onClick={close}>
                {ro.common.cancel}
              </button>
              <button type="button" className="button button--danger" disabled={remove.isPending}
                onClick={() => run(step === "history")}>
                {remove.isPending
                  ? ro.delete.deleting
                  : step === "history" ? ro.delete.confirmHistory : ro.common.delete}
              </button>
            </>
          }
        >
          <p>{step === "confirm" ? ro.delete.confirmText(book.title) : ro.delete.historyText(loanCount)}</p>
          {error && <p className="alert alert--error" role="alert">{error}</p>}
        </Dialog>
      )}
    </>
  );
}
