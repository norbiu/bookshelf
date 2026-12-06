import { Navigate, Outlet, useLocation } from "react-router";
import { useMe } from "../../api/auth";
import { ErrorState, Loading } from "../../components/StateViews";

export function RequireAuth() {
  const me = useMe();
  const location = useLocation();
  if (me.isPending) return <Loading />;
  if (me.isError) return <ErrorState error={me.error} onRetry={() => me.refetch()} />;
  if (!me.data) {
    return <Navigate to="/autentificare" replace state={{ from: location.pathname + location.search }} />;
  }
  return <Outlet />;
}
