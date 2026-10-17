const BACKEND_URL = process.env.BACKEND_URL ?? "http://localhost:8080";
const API_PREFIX = "/api/v1";

export class ApiError extends Error {
  constructor(
    message: string,
    public status: number,
    public payload: unknown,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

export async function apiFetch<T>(
  path: string,
  init: RequestInit & { token?: string; tenantSlug?: string } = {},
): Promise<T> {
  const { token, tenantSlug, ...rest } = init;
  const headers = new Headers(rest.headers);
  if (!headers.has("Content-Type") && rest.body) {
    headers.set("Content-Type", "application/json");
  }
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (tenantSlug) headers.set("X-Tenant-Slug", tenantSlug);

  const res = await fetch(`${BACKEND_URL}${API_PREFIX}${path}`, {
    ...rest,
    headers,
    cache: "no-store",
  });
  const payload = res.status === 204 ? null : await res.json().catch(() => null);

  if (!res.ok) {
    const detail =
      payload && typeof payload === "object" && "detail" in payload
        ? String((payload as { detail: unknown }).detail)
        : `API ${res.status}`;
    throw new ApiError(detail, res.status, payload);
  }
  return payload as T;
}

export type UserJson = {
  id: string;
  email: string;
  full_name: string | null;
  created_at: string;
};

export type TokenJson = {
  access_token: string;
  token_type: string;
  expires_at: string;
};

export type AuthedResponse = { user: UserJson; token: TokenJson };

export type TenantJson = {
  id: string;
  slug: string;
  name: string;
  plan: string;
  subscription_status: string;
  subscription_current_period_end: string | null;
  created_at: string;
};

export type WidgetInstallationJson = {
  origin: string;
  first_seen: string;
  last_seen: string;
  version: string;
};

export type BillingStatusJson = {
  configured: boolean;
  plan: string;
  subscription_status: string;
  current_period_end: string | null;
  can_manage: boolean;
};

export type BillingUrlJson = { url: string };

export type MemberJson = {
  user_id: string;
  email: string;
  full_name: string | null;
  role: string;
  joined_at: string;
};

export type InviteJson = {
  id: string;
  email: string;
  role: string;
  token: string;
  expires_at: string;
  accepted_at: string | null;
};

export type PropertyJson = {
  id: string;
  tenant_id: string;
  name: string;
  type: "student" | "hotel" | "serviced_apt" | "residential";
  address_line1: string | null;
  address_line2: string | null;
  city: string | null;
  postcode: string | null;
  country: string;
  latitude: string | null;
  longitude: string | null;
  description: string | null;
  hero_image_url: string | null;
  metadata: Record<string, unknown>;
  room_count: number;
  created_at: string;
  updated_at: string;
};

export type RoomJson = {
  id: string;
  tenant_id: string;
  property_id: string;
  name: string;
  room_type: string;
  price_amount: string;
  price_currency: string;
  price_period: "week" | "month" | "night";
  available_from: string | null;
  available_until: string | null;
  is_available: boolean;
  size_sqm: string | null;
  floor: number | null;
  description: string | null;
  metadata: Record<string, unknown>;
  images: string[];
  facility_ids: string[];
  created_at: string;
  updated_at: string;
};

export type FacilityJson = {
  id: string;
  tenant_id: string | null;
  key: string;
  label: string;
  category: string | null;
  icon: string | null;
};

export type DocumentJson = {
  id: string;
  tenant_id: string;
  property_id: string | null;
  title: string;
  source_url: string;
  mime_type: string;
  byte_size: number;
  status: "pending" | "processing" | "ready" | "failed";
  metadata: Record<string, unknown>;
  created_at: string;
  updated_at: string;
};

export type ReconstructionJobJson = {
  id: string;
  tenant_id: string;
  property_id: string;
  requested_by: string | null;
  status:
    | "queued"
    | "validating"
    | "awaiting_provider"
    | "submitted"
    | "processing"
    | "ready"
    | "failed";
  provider: string;
  provider_job_id: string | null;
  source_image_count: number;
  source_manifest: Record<string, unknown>;
  asset_url: string | null;
  preview_poster_url: string | null;
  error: string | null;
  metadata: Record<string, unknown>;
  created_at: string;
  updated_at: string;
};

export type ChunkJson = {
  chunk_id: string;
  document_id: string;
  document_title: string;
  property_id: string | null;
  chunk_index: number;
  content: string;
  score: number;
};

export type ChatSessionJson = {
  session_id: string;
  session_token: string;
  tenant_name: string;
};

export type PublicRoomJson = {
  id: string;
  property_id: string;
  property_name: string;
  property_city: string | null;
  property_postcode: string | null;
  property_description: string | null;
  property_hero_image_url: string | null;
  name: string;
  room_type: string;
  price_amount: string;
  price_currency: string;
  price_period: "week" | "month" | "night";
  available_from: string | null;
  available_until: string | null;
  size_sqm: string | null;
  floor: number | null;
  description: string | null;
  images: string[];
  facility_labels: string[];
};

export type PublicRoomCatalogJson = {
  tenant_slug: string;
  tenant_name: string;
  rooms: PublicRoomJson[];
};

export type ConversationJson = {
  id: string;
  tenant_id: string;
  channel: string;
  status: string;
  started_at: string;
  ended_at: string | null;
  preferences: Record<string, unknown>;
  summary: string | null;
  message_count: number;
};

export type ChatMessageJson = {
  id: string;
  role: "user" | "assistant" | "system" | "tool";
  content: string;
  model: string | null;
  created_at: string;
  retrieved_chunks: string[];
};

export type ConversationDetailJson = ConversationJson & {
  messages: ChatMessageJson[];
  guest_email: string | null;
  guest_name: string | null;
  guest_phone: string | null;
};

export type ScoreBreakdownJson = {
  budget: number;
  room_type: number;
  facilities: number;
  location: number;
  availability: number;
  lifestyle: number;
  total: number;
};

export type RecommendationJson = {
  room_id: string;
  room_name: string;
  property_id: string;
  property_name: string;
  price_amount: string;
  price_currency: string;
  price_period: "week" | "month" | "night";
  hero_image_url: string | null;
  top_facility_labels: string[];
  breakdown: ScoreBreakdownJson;
  assessed_factors?: Array<keyof Omit<ScoreBreakdownJson, "total">>;
  reasoning: string;
};

export type AnswerSourceJson = {
  document_id: string;
  title: string;
  sections: number[];
};

export type ScoringWeights = {
  budget: number;
  room_type: number;
  facilities: number;
  location: number;
  availability: number;
  lifestyle: number;
};

export type ScoringConfigJson = { weights: ScoringWeights };

export type ViewingJson = {
  id: string;
  room_id: string;
  room_name: string;
  property_id: string;
  property_name: string;
  guest_email: string;
  guest_name: string | null;
  guest_phone: string | null;
  preferred_datetime: string;
  alternate_datetime: string | null;
  status: "pending" | "confirmed" | "declined" | "cancelled" | "completed" | "no_show";
  notes: string | null;
  confirmed_by: string | null;
  confirmed_at: string | null;
  created_at: string;
};

export type AnalyticsOverviewJson = {
  conversations: number;
  conversations_last_7d: number;
  recommendations: number;
  viewings_total: number;
  viewings_pending: number;
  viewings_confirmed: number;
  human_handoffs_total: number;
  human_handoffs_pending: number;
  viewing_request_rate: number;
  viewing_confirmation_rate: number;
  avg_first_response_seconds: number | null;
  avg_recommendation_score: number | null;
  funnel: { label: string; count: number }[];
  daily: { date: string; count: number }[];
  top_facilities: { key: string; label: string; count: number }[];
  top_rooms: { key: string; label: string; count: number }[];
  llm_usage: {
    tokens_used: number;
    token_cap: number;
    enabled: boolean;
  } | null;
};
