import Link from "next/link";
import { registryUrl, statusLabel } from "../lib/registry";

export function RegistryFilters({ path, statuses, statusTitle = "État", secondary, filters, fixed = {}, labels, formatStatus = statusLabel }: {
  path: string;
  statuses: string[];
  statusTitle?: string;
  secondary: { name: string; label: string; options: Record<string, string> };
  filters: Record<string, string>;
  fixed?: Record<string, string>;
  labels?: { form: string; allStatuses: string; allSecondary: string; submit: string; clear: string };
  formatStatus?: (status: string) => string;
}) {
  const filterKey = registryUrl(path, { ...filters, ...fixed }, 1);
  return <form key={filterKey} className="registry-filters" action={path} method="get" aria-label={labels?.form ?? "Filtrer le registre"}>
    {Object.entries(fixed).map(([name, value]) => <input key={name} type="hidden" name={name} value={value} />)}
    <div className="registry-filter-field">
      <label htmlFor="registry-status">{statusTitle}</label>
      <select id="registry-status" name="etat" defaultValue={filters.etat ?? ""}>
        <option value="">{labels?.allStatuses ?? "Tous les états"}</option>
        {statuses.map((status) => <option key={status} value={status}>{formatStatus(status)}</option>)}
      </select>
    </div>
    <div className="registry-filter-field">
      <label htmlFor="registry-secondary">{secondary.label}</label>
      <select id="registry-secondary" name={secondary.name} defaultValue={filters[secondary.name] ?? ""}>
        <option value="">{labels?.allSecondary ?? "Toutes"}</option>
        {Object.entries(secondary.options).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
      </select>
    </div>
    <button className="primary-button dark" type="submit">{labels?.submit ?? "Filtrer"}</button>
    {Object.values(filters).some(Boolean) && <Link className="secondary-button" href={registryUrl(path, fixed, 1)}>{labels?.clear ?? "Effacer les filtres"}</Link>}
  </form>;
}

export function RegistryPagination({ path, filters, page, hasNext, empty, label = "Pages du registre", labels }: {
  path: string;
  filters: Record<string, string>;
  page: number;
  hasNext: boolean;
  empty: boolean;
  label?: string;
  labels?: { previous: string; page: string; next: string; first: string };
}) {
  if (page === 1 && !hasNext) return null;
  return <nav className="notification-pagination" aria-label={label}>
    {page > 1 && <Link className="secondary-button" href={registryUrl(path, filters, page - 1)} rel="prev" prefetch={false}>{labels?.previous ?? "Page précédente"}</Link>}
    <span aria-current="page">{labels?.page ?? "Page"} {page}</span>
    {hasNext && <Link className="secondary-button" href={registryUrl(path, filters, page + 1)} rel="next" prefetch={false}>{labels?.next ?? "Page suivante"}</Link>}
    {page > 2 && empty && <Link className="secondary-button" href={registryUrl(path, filters, 1)}>{labels?.first ?? "Première page"}</Link>}
  </nav>;
}
