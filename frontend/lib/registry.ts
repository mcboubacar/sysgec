export const registryPageSize = 20;

export type RegistryQuery = Record<string, string | string[] | undefined>;

const statusLabels: Record<string, string> = {
  REGISTERED: "Enregistré",
  PENDING_ROUTING: "À ventiler",
  ASSIGNED: "Affecté",
  IN_PROGRESS: "En cours de traitement",
  PENDING_CONTRIBUTION: "En attente de contribution",
  PENDING_REPLY: "En attente de réponse",
  CLOSED_WITH_REPLY: "Clôturé avec réponse",
  CLOSED_WITHOUT_REPLY: "Clôturé sans réponse",
  DRAFT: "Brouillon",
  PENDING_APPROVAL: "En attente d’approbation",
  APPROVED: "Approuvé",
  RETURNED: "Retourné pour correction",
  PENDING_SIGNATURE: "En attente de signature",
  SIGNED: "Signé",
  DISPATCHED: "Expédié",
  CLOSED: "Clôturé",
  ARCHIVED: "Archivé",
  CANCELLED: "Annulé",
};

export function statusLabel(status: string, archiveStatus?: string) {
  return statusLabels[archiveStatus === "ARCHIVED" ? archiveStatus : status] ?? "État inconnu";
}

export const incomingStatuses = [
  "REGISTERED", "PENDING_ROUTING", "ASSIGNED", "IN_PROGRESS", "PENDING_CONTRIBUTION",
  "PENDING_REPLY", "CLOSED_WITH_REPLY", "CLOSED_WITHOUT_REPLY", "CLOSED", "CANCELLED",
];
export const outgoingStatuses = [
  "DRAFT", "RETURNED", "PENDING_APPROVAL", "APPROVED", "PENDING_SIGNATURE",
  "SIGNED", "REGISTERED", "DISPATCHED", "CLOSED", "CANCELLED",
];
export const priorityLabels = { NORMAL: "Normale", HIGH: "Haute", URGENT: "Urgente" };
export const originLabels = { SPONTANEOUS: "Spontané", REPLY: "En réponse" };

export function filterValue(value: RegistryQuery[string], values: string[]) {
  return typeof value === "string" && values.includes(value) ? value : "";
}

export function registryPage(value: RegistryQuery[string]) {
  const page = typeof value === "string" && /^\d+$/.test(value) ? Number(value) : 1;
  return page >= 1 && page <= 100_000 ? page : 1;
}

export function registryUrl(path: string, filters: Record<string, string>, page: number) {
  const params = new URLSearchParams(Object.entries(filters).filter(([, value]) => value !== ""));
  if (page > 1) params.set("page", String(page));
  return params.size ? `${path}?${params}` : path;
}
