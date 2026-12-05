import type {
  AmbiguousMatchRecord,
  ClaimRecord,
  DashboardSummary,
  EntityDetail,
  EntitySummary,
  EventRecord,
  GraphPayload,
  HealthInfo,
  ImportResult,
  ObservationRecord,
  ReviewAuditRecord,
  SearchResults,
  SourceRecord,
  TimelineEntry,
  VerificationStatus,
  VerificationSummary,
} from "../types/api";

const API_BASE: string =
  (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/$/, "") || "/api";

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: {
      Accept: "application/json",
      ...(init?.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
      ...(init?.headers || {}),
    },
    ...init,
  });

  if (!response.ok) {
    let detail = `HTTP ${response.status}`;
    try {
      const errBody = (await response.json()) as { detail?: unknown };
      if (typeof errBody.detail === "string") {
        detail = errBody.detail;
      } else if (errBody.detail) {
        detail = JSON.stringify(errBody.detail);
      }
    } catch {
      // Preserve HTTP status fallback
    }
    throw new Error(detail);
  }
  return (await response.json()) as T;
}

export const apiClient = {
  getHealth: () => requestJson<HealthInfo>("/health"),

  getDashboard: () => requestJson<DashboardSummary>("/dashboard"),

  listEntities: (params?: {
    entity_type?: string;
    verification_status?: string;
    source_id?: string;
    search?: string;
  }) => {
    const qs = new URLSearchParams();
    if (params?.entity_type) qs.set("entity_type", params.entity_type);
    if (params?.verification_status) qs.set("verification_status", params.verification_status);
    if (params?.source_id) qs.set("source_id", params.source_id);
    if (params?.search) qs.set("search", params.search);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return requestJson<EntitySummary[]>(`/entities${suffix}`);
  },

  getEntityDetail: (entityId: string) =>
    requestJson<EntityDetail>(`/entities/${encodeURIComponent(entityId)}`),

  listSources: (derivedOnly = false) =>
    requestJson<SourceRecord[]>(`/sources${derivedOnly ? "?derived_only=true" : ""}`),

  listObservations: (entityId?: string) =>
    requestJson<ObservationRecord[]>(
      `/observations${entityId ? `?entity_id=${encodeURIComponent(entityId)}` : ""}`
    ),

  createManualObservation: (payload: {
    entity_id: string;
    source_name: string;
    source_type: string;
    observed_at: string;
    observed_property: string;
    observed_value: string | null;
    measurement_unit: string | null;
    parent_source_id?: string | null;
    quality_notes?: string | null;
    create_claim: boolean;
  }) =>
    requestJson<{ observation_id: string; claim_id: string | null }>("/observations", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  listClaims: (params?: { verification_status?: string; entity_id?: string; stale_only?: boolean }) => {
    const qs = new URLSearchParams();
    if (params?.verification_status) qs.set("verification_status", params.verification_status);
    if (params?.entity_id) qs.set("entity_id", params.entity_id);
    if (params?.stale_only) qs.set("stale_only", "true");
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return requestJson<ClaimRecord[]>(`/claims${suffix}`);
  },

  listEvents: () => requestJson<EventRecord[]>("/events"),

  getGraph: (params?: {
    focus_entity_id?: string | null;
    include_sources?: boolean;
    include_claims?: boolean;
    verification_status?: string;
  }) => {
    const qs = new URLSearchParams();
    if (params?.focus_entity_id) qs.set("focus_entity_id", params.focus_entity_id);
    if (params?.include_sources !== undefined)
      qs.set("include_sources", String(params.include_sources));
    if (params?.include_claims !== undefined)
      qs.set("include_claims", String(params.include_claims));
    if (params?.verification_status) qs.set("verification_status", params.verification_status);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return requestJson<GraphPayload>(`/graph${suffix}`);
  },

  getVerificationSummary: () => requestJson<VerificationSummary>("/verification"),

  submitClaimReview: (payload: {
    claim_id: string;
    new_status: VerificationStatus;
    actor: string;
    reason: string;
  }) =>
    requestJson<ReviewAuditRecord>("/reviews", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  resolveAmbiguousMatch: (
    matchId: string,
    payload: {
      action: "RESOLVE_AMBIGUOUS_MATCH" | "DISMISS_AMBIGUOUS_MATCH";
      resolved_entity_id: string | null;
      actor: string;
      reason: string;
    }
  ) =>
    requestJson<AmbiguousMatchRecord>(
      `/verification/ambiguous-matches/${encodeURIComponent(matchId)}/resolve`,
      {
        method: "POST",
        body: JSON.stringify(payload),
      }
    ),

  getTimeline: (params?: {
    entry_kind?: string;
    entity_id?: string;
    sort_by?: "observed" | "ingested";
    limit?: number;
  }) => {
    const qs = new URLSearchParams();
    if (params?.entry_kind) qs.set("entry_kind", params.entry_kind);
    if (params?.entity_id) qs.set("entity_id", params.entity_id);
    if (params?.sort_by) qs.set("sort_by", params.sort_by);
    if (params?.limit) qs.set("limit", String(params.limit));
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return requestJson<TimelineEntry[]>(`/timeline${suffix}`);
  },

  searchAll: (query: string) =>
    requestJson<SearchResults>(`/search?q=${encodeURIComponent(query)}`),

  importRawDataset: (payload: {
    format_name: "csv" | "json" | "geojson";
    content: string;
    source_name: string;
    source_type: string;
    original_reference: string;
    parent_source_id?: string | null;
  }) =>
    requestJson<ImportResult>("/import/raw", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  importFileDataset: (formData: FormData) =>
    requestJson<ImportResult>("/import/file", {
      method: "POST",
      body: formData,
    }),

  resetSyntheticDemo: () =>
    requestJson<Record<string, string | number>>("/system/reset", {
      method: "POST",
    }),
};
