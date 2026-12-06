import type { ReactNode } from "react";
import { errorMessage } from "../api/client";
import { ro } from "../i18n/ro";

export function Loading({ label = ro.common.loading }: { label?: string }) {
  return (
    <div className="state state--loading" role="status" aria-live="polite">
      <span className="spinner" aria-hidden="true" />
      <span>{label}</span>
    </div>
  );
}

export function ErrorState({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  return (
    <div className="state state--error" role="alert">
      <p>{errorMessage(error)}</p>
      {onRetry && (
        <button type="button" className="button button--secondary" onClick={onRetry}>
          {ro.common.retry}
        </button>
      )}
    </div>
  );
}

export function EmptyState({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="state state--empty">
      <div className="state__illustration" aria-hidden="true">📚</div>
      <h2>{title}</h2>
      {children}
    </div>
  );
}
