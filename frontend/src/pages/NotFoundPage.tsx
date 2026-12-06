import { Link } from "react-router";
import { EmptyState } from "../components/StateViews";
import { ro } from "../i18n/ro";

export function NotFoundPage() {
  return (
    <EmptyState title={ro.common.notFound}>
      <Link to="/" className="button button--primary">{ro.common.goToCatalogue}</Link>
    </EmptyState>
  );
}
