import { toast } from 'sonner'
import { Check, Trash2, RefreshCw, Bell } from 'lucide-react'

import { PageHeader } from '../../components/common/PageHeader'
import { RoleEventFeed } from '../../components/roles/RoleEventFeed'
import { useAllAlerts, useAcknowledgeAlert, useDeleteAlert } from '../../hooks/useAlerts'
import type { Alert } from '../../hooks/useAlerts'

const severityClass: Record<string, string> = {
  LOW:      'bg-blue-100 text-blue-700',
  MODERATE: 'bg-amber-100 text-amber-700',
  HIGH:     'bg-orange-100 text-orange-700',
  CRITICAL: 'bg-rose-100 text-rose-700',
}

export const CaretakerDashboardPage = () => {
  const { data: inbox = [], isLoading, isError, refetch } = useAllAlerts(false)
  const ackMutation = useAcknowledgeAlert()
  const delMutation = useDeleteAlert()

  const handleAcknowledge = (alert: Alert) => {
    ackMutation.mutate(
      { alertId: alert.id, patientId: alert.patient_id },
      {
        onSuccess: () => toast.success(`Acknowledged: ${alert.label} (${alert.patient_id})`),
        onError: () => toast.error('Failed to acknowledge alert.'),
      }
    )
  }

  const handleDelete = (alert: Alert) => {
    delMutation.mutate(
      { alertId: alert.id, patientId: alert.patient_id },
      {
        onSuccess: () => toast.info('Alert removed.'),
        onError: () => toast.error('Failed to remove alert.'),
      }
    )
  }

  return (
    <section className="space-y-5">
      <PageHeader
        eyebrow="Caretaker"
        title="Dependent Escalation Inbox"
        subtitle="Track dependent alerts, acknowledge risks, and coordinate with clinicians quickly."
      />

      <div className="grid gap-5 xl:grid-cols-[1.2fr_1fr]">
        <div className="glass-card">
          <div className="flex items-center justify-between mb-3">
            <p className="section-title">Escalation Queue</p>
            <div className="flex items-center gap-2">
              {inbox.filter(a => a.is_active).length > 0 && (
                <span className="rounded-full bg-rose-100 px-2 py-0.5 text-xs font-bold text-rose-600">
                  {inbox.filter(a => a.is_active).length} active
                </span>
              )}
              <button
                onClick={() => refetch()}
                className="rounded-lg p-1.5 text-slate-400 hover:text-teal-600 hover:bg-teal-50 transition-colors"
                title="Refresh alerts"
              >
                <RefreshCw className="w-3.5 h-3.5" />
              </button>
            </div>
          </div>

          {isLoading && (
            <div className="flex items-center justify-center py-10 text-sm text-slate-400">
              Loading alerts…
            </div>
          )}

          {isError && (
            <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-600">
              Failed to load alerts. <button onClick={() => refetch()} className="underline">Retry</button>
            </div>
          )}

          {!isLoading && !isError && inbox.length === 0 && (
            <div className="flex flex-col items-center justify-center gap-2 py-10">
              <Bell className="w-8 h-8 text-slate-200" />
              <p className="text-sm font-semibold text-slate-400">No alerts — all patients are stable.</p>
            </div>
          )}

          {!isLoading && !isError && inbox.length > 0 && (
            <div className="mt-1 space-y-2">
              {inbox.map((item) => (
                <div
                  key={item.id}
                  className={`rounded-lg border bg-surface-muted px-3 py-3 transition-opacity ${
                    !item.is_active ? 'opacity-50' : 'border-surface-border'
                  }`}
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <p className="text-sm font-semibold text-brand-navy">Patient {item.patient_id}</p>
                    <span className={`rounded-full px-2 py-1 text-xs font-semibold ${severityClass[item.severity] ?? 'bg-slate-100 text-slate-600'}`}>
                      {item.severity}
                    </span>
                  </div>
                  <p className="mt-1 text-sm text-gray-600">{item.label}</p>
                  <div className="mt-2 flex items-center justify-between">
                    <p className="text-xs font-semibold uppercase tracking-wide text-gray-500">
                      {item.is_active ? 'Active' : 'Acknowledged'}
                    </p>
                    {item.is_active && (
                      <div className="flex items-center gap-1.5">
                        <button
                          onClick={() => handleAcknowledge(item)}
                          disabled={ackMutation.isPending}
                          className="flex items-center gap-1 rounded-lg bg-emerald-50 hover:bg-emerald-100 border border-emerald-200 px-2 py-1 text-xs font-semibold text-emerald-700 transition-colors disabled:opacity-50"
                        >
                          <Check className="w-3 h-3" /> Acknowledge
                        </button>
                        <button
                          onClick={() => handleDelete(item)}
                          disabled={delMutation.isPending}
                          className="flex items-center gap-1 rounded-lg bg-red-50 hover:bg-red-100 border border-red-200 px-2 py-1 text-xs font-semibold text-red-600 transition-colors disabled:opacity-50"
                        >
                          <Trash2 className="w-3 h-3" />
                        </button>
                      </div>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <RoleEventFeed role="caretaker" />
      </div>
    </section>
  )
}
