/**
 * useAlerts — TanStack Query hooks for the Alert/Notification system.
 *
 * Hooks:
 *   useAlerts(patientId)          — paginated list of alerts
 *   useUnreadCount(patientId)     — badge count of active (unread) alerts
 *   useAcknowledgeAlert()         — mutation: mark an alert as read
 *   useDeleteAlert()              — mutation: hard-delete an alert
 *   useLogAdherenceEvent()        — mutation: log TAKEN / MISSED dose event
 */
import {
  useQuery,
  useMutation,
  useQueryClient,
  UseQueryResult,
  UseMutationResult,
} from '@tanstack/react-query'

// In production set VITE_ALERTS_BASE_URL to your alerts-service URL
// e.g. https://alerts.yourdomain.com/api/v1/alerts
// In dev, omit it — Vite proxy routes /api/v1/alerts → localhost:8001
const BASE = (import.meta.env.VITE_ALERTS_BASE_URL as string | undefined) ?? '/api/v1/alerts'

// ---------------------------------------------------------------------------
// Types
// ---------------------------------------------------------------------------
export interface Alert {
  id: number
  patient_id: string
  alert_type: string
  is_active: boolean
  created_at: string
  severity: 'CRITICAL' | 'HIGH' | 'MODERATE' | 'LOW'
  label: string
}

export interface UnreadCount {
  patient_id: string
  unread_count: number
}

export interface AdherenceEventPayload {
  patient_id: string
  medication_name: string
  scheduled_time: string   // ISO-8601
  status: 'TAKEN' | 'MISSED'
  guardian_email?: string
}

export interface AdherenceEventResult {
  patient_id: string
  status_logged: string
  consecutive_misses: number
  guardian_alert_triggered: boolean
  notes: string
  notification_sent: boolean
}

// ---------------------------------------------------------------------------
// Shared fetch helper (passes JWT if stored in localStorage)
// ---------------------------------------------------------------------------
async function apiFetch<T>(
  url: string,
  options: RequestInit = {}
): Promise<T> {
  const token = localStorage.getItem('access_token')
  const res = await fetch(url, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(options.headers ?? {}),
    },
  })
  if (!res.ok) {
    const text = await res.text()
    throw new Error(`${res.status}: ${text}`)
  }
  if (res.status === 204) return undefined as T
  return res.json() as Promise<T>
}

// ---------------------------------------------------------------------------
// Hooks
// ---------------------------------------------------------------------------

/** List all alerts for a patient (newest first). */
export function useAlerts(
  patientId: string,
  activeOnly = false
): UseQueryResult<Alert[], Error> {
  return useQuery<Alert[], Error>({
    queryKey: ['alerts', patientId, activeOnly],
    queryFn: () =>
      apiFetch<Alert[]>(`${BASE}/${patientId}?active_only=${activeOnly}&limit=50`),
    enabled: Boolean(patientId),
    staleTime: 30_000,
    refetchInterval: 60_000,   // poll every 60 s
  })
}

/** Badge count of active / unread alerts. */
export function useUnreadCount(patientId: string): UseQueryResult<UnreadCount, Error> {
  return useQuery<UnreadCount, Error>({
    queryKey: ['alerts-unread', patientId],
    queryFn: () => apiFetch<UnreadCount>(`${BASE}/unread-count/${patientId}`),
    enabled: Boolean(patientId),
    staleTime: 15_000,
    refetchInterval: 30_000,   // poll every 30 s (badge freshness)
  })
}

/** Mark a single alert as acknowledged (read). */
export function useAcknowledgeAlert(): UseMutationResult<
  Alert,
  Error,
  { alertId: number; patientId: string }
> {
  const qc = useQueryClient()
  return useMutation<Alert, Error, { alertId: number; patientId: string }>({
    mutationFn: ({ alertId }) =>
      apiFetch<Alert>(`${BASE}/${alertId}/acknowledge`, { method: 'PATCH' }),
    onSuccess: (_data, { patientId }) => {
      qc.invalidateQueries({ queryKey: ['alerts', patientId] })
      qc.invalidateQueries({ queryKey: ['alerts-unread', patientId] })
    },
  })
}

/** Hard-delete an alert. */
export function useDeleteAlert(): UseMutationResult<
  void,
  Error,
  { alertId: number; patientId: string }
> {
  const qc = useQueryClient()
  return useMutation<void, Error, { alertId: number; patientId: string }>({
    mutationFn: ({ alertId }) =>
      apiFetch<void>(`${BASE}/${alertId}`, { method: 'DELETE' }),
    onSuccess: (_data, { patientId }) => {
      qc.invalidateQueries({ queryKey: ['alerts', patientId] })
      qc.invalidateQueries({ queryKey: ['alerts-unread', patientId] })
      qc.invalidateQueries({ queryKey: ['alerts-all'] })
    },
  })
}

/** Admin: all alerts across all patients (used by CaretakerDashboard). */
export function useAllAlerts(activeOnly = false): UseQueryResult<Alert[], Error> {
  return useQuery<Alert[], Error>({
    queryKey: ['alerts-all', activeOnly],
    queryFn: () =>
      apiFetch<Alert[]>(`${BASE}/admin/all?active_only=${activeOnly}&limit=100`),
    staleTime: 30_000,
    refetchInterval: 60_000,
  })
}

/** Log a medication dose event (TAKEN / MISSED). */
export function useLogAdherenceEvent(): UseMutationResult<
  AdherenceEventResult,
  Error,
  AdherenceEventPayload
> {
  const qc = useQueryClient()
  return useMutation<AdherenceEventResult, Error, AdherenceEventPayload>({
    mutationFn: (payload) =>
      apiFetch<AdherenceEventResult>(`${BASE}/adherence-event`, {
        method: 'POST',
        body: JSON.stringify(payload),
      }),
    onSuccess: (_data, payload) => {
      qc.invalidateQueries({ queryKey: ['alerts', payload.patient_id] })
      qc.invalidateQueries({ queryKey: ['alerts-unread', payload.patient_id] })
    },
  })
}

/** [Admin/Caretaker] Fetch all alerts across all patients. */
export function useAllAlerts(activeOnly = false): UseQueryResult<Alert[], Error> {
  return useQuery<Alert[], Error>({
    queryKey: ['alerts-admin-all', activeOnly],
    queryFn: () =>
      apiFetch<Alert[]>(`${BASE}/admin/all?active_only=${activeOnly}&limit=100`),
    staleTime: 30_000,
    refetchInterval: 60_000,
  })
}
