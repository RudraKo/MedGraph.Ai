/**
 * NotificationBell — a self-contained notification center widget.
 *
 * Renders:
 *  • A bell icon button with an animated badge (unread count)
 *  • A dropdown panel listing recent active alerts
 *  • Per-alert "Acknowledge" button that calls the API immediately
 *
 * Usage:
 *   <NotificationBell patientId="P-201" />
 */
import { useState, useRef, useEffect } from 'react'
import { Bell, BellRing, Check, Trash2, X, AlertTriangle, Info } from 'lucide-react'
import { motion, AnimatePresence } from 'framer-motion'
import { toast } from 'sonner'

import { useAlerts, useUnreadCount, useAcknowledgeAlert, useDeleteAlert } from '../../hooks/useAlerts'
import type { Alert } from '../../hooks/useAlerts'

// ---------------------------------------------------------------------------
// Severity styling
// ---------------------------------------------------------------------------
const SEVERITY_STYLES: Record<string, { badge: string; dot: string; icon: JSX.Element }> = {
  CRITICAL: {
    badge: 'bg-rose-100 text-rose-700 border-rose-200',
    dot: 'bg-rose-500',
    icon: <AlertTriangle className="w-3.5 h-3.5 text-rose-500" />,
  },
  HIGH: {
    badge: 'bg-orange-100 text-orange-700 border-orange-200',
    dot: 'bg-orange-500',
    icon: <AlertTriangle className="w-3.5 h-3.5 text-orange-500" />,
  },
  MODERATE: {
    badge: 'bg-amber-100 text-amber-700 border-amber-200',
    dot: 'bg-amber-500',
    icon: <Info className="w-3.5 h-3.5 text-amber-500" />,
  },
  LOW: {
    badge: 'bg-blue-100 text-blue-700 border-blue-200',
    dot: 'bg-blue-500',
    icon: <Info className="w-3.5 h-3.5 text-blue-500" />,
  },
}

function getSeverityStyle(severity: string) {
  return SEVERITY_STYLES[severity] ?? SEVERITY_STYLES.LOW
}

// ---------------------------------------------------------------------------
// Single alert row
// ---------------------------------------------------------------------------
function AlertRow({
  alert,
  onAcknowledge,
  onDelete,
  isAcking,
  isDeleting,
}: {
  alert: Alert
  onAcknowledge: () => void
  onDelete: () => void
  isAcking: boolean
  isDeleting: boolean
}) {
  const style = getSeverityStyle(alert.severity)
  const ts = new Date(alert.created_at).toLocaleString(undefined, {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })

  return (
    <motion.div
      layout
      initial={{ opacity: 0, x: 10 }}
      animate={{ opacity: 1, x: 0 }}
      exit={{ opacity: 0, x: -10 }}
      className={`rounded-xl border px-3 py-2.5 ${
        alert.is_active
          ? 'bg-white border-slate-200 shadow-sm'
          : 'bg-slate-50/60 border-slate-100 opacity-60'
      }`}
    >
      <div className="flex items-start justify-between gap-2">
        <div className="flex items-center gap-2 min-w-0">
          {style.icon}
          <div className="min-w-0">
            <p className="text-xs font-bold text-slate-800 truncate">{alert.label}</p>
            <p className="text-[11px] text-slate-500 mt-0.5">
              Patient <span className="font-semibold">{alert.patient_id}</span> · {ts}
            </p>
          </div>
        </div>
        <span className={`flex-shrink-0 rounded-full border px-2 py-0.5 text-[10px] font-bold tracking-wide ${style.badge}`}>
          {alert.severity}
        </span>
      </div>

      {alert.is_active && (
        <div className="mt-2 flex items-center gap-1.5">
          <button
            onClick={onAcknowledge}
            disabled={isAcking}
            className="flex items-center gap-1 rounded-lg bg-emerald-50 hover:bg-emerald-100 border border-emerald-200 px-2 py-1 text-[11px] font-semibold text-emerald-700 transition-colors disabled:opacity-50"
          >
            <Check className="w-3 h-3" />
            {isAcking ? 'Saving…' : 'Acknowledge'}
          </button>
          <button
            onClick={onDelete}
            disabled={isDeleting}
            className="flex items-center gap-1 rounded-lg bg-red-50 hover:bg-red-100 border border-red-200 px-2 py-1 text-[11px] font-semibold text-red-600 transition-colors disabled:opacity-50"
          >
            <Trash2 className="w-3 h-3" />
          </button>
        </div>
      )}
    </motion.div>
  )
}

// ---------------------------------------------------------------------------
// Main widget
// ---------------------------------------------------------------------------
interface NotificationBellProps {
  patientId: string
}

export function NotificationBell({ patientId }: NotificationBellProps) {
  const [open, setOpen] = useState(false)
  const panelRef = useRef<HTMLDivElement>(null)

  const { data: unreadData } = useUnreadCount(patientId)
  const { data: alerts = [], isLoading } = useAlerts(patientId, false)
  const ackMutation = useAcknowledgeAlert()
  const delMutation = useDeleteAlert()

  const unread = unreadData?.unread_count ?? 0
  const hasAlerts = alerts.length > 0

  // Close on outside click
  useEffect(() => {
    if (!open) return
    const handler = (e: MouseEvent) => {
      if (panelRef.current && !panelRef.current.contains(e.target as Node)) {
        setOpen(false)
      }
    }
    document.addEventListener('mousedown', handler)
    return () => document.removeEventListener('mousedown', handler)
  }, [open])

  const handleAcknowledge = (alert: Alert) => {
    ackMutation.mutate(
      { alertId: alert.id, patientId: alert.patient_id },
      {
        onSuccess: () => toast.success(`Alert acknowledged: ${alert.label}`),
        onError: () => toast.error('Failed to acknowledge alert.'),
      }
    )
  }

  const handleDelete = (alert: Alert) => {
    delMutation.mutate(
      { alertId: alert.id, patientId: alert.patient_id },
      {
        onSuccess: () => toast.info('Alert removed.'),
        onError: () => toast.error('Failed to delete alert.'),
      }
    )
  }

  return (
    <div className="relative" ref={panelRef}>
      {/* Bell Button */}
      <button
        onClick={() => setOpen((p) => !p)}
        className="relative flex h-10 w-10 items-center justify-center rounded-xl border border-slate-200/80 bg-white/70 hover:bg-white hover:border-teal-300 transition-all shadow-sm"
        aria-label={`${unread} unread notifications`}
      >
        {unread > 0 ? (
          <BellRing className="w-5 h-5 text-teal-600" />
        ) : (
          <Bell className="w-5 h-5 text-slate-500" />
        )}

        {unread > 0 && (
          <motion.span
            key={unread}
            initial={{ scale: 0.5, opacity: 0 }}
            animate={{ scale: 1, opacity: 1 }}
            className="absolute -top-1 -right-1 flex h-4 min-w-4 items-center justify-center rounded-full bg-rose-500 px-1 text-[10px] font-bold text-white shadow"
          >
            {unread > 99 ? '99+' : unread}
          </motion.span>
        )}
      </button>

      {/* Dropdown Panel */}
      <AnimatePresence>
        {open && (
          <motion.div
            initial={{ opacity: 0, y: -6, scale: 0.96 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: -6, scale: 0.96 }}
            transition={{ duration: 0.18, ease: 'easeOut' }}
            className="absolute right-0 top-12 z-50 w-80 rounded-2xl border border-slate-200 bg-white/95 shadow-2xl backdrop-blur-xl overflow-hidden"
          >
            {/* Header */}
            <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
              <div className="flex items-center gap-2">
                <Bell className="w-4 h-4 text-teal-600" />
                <p className="text-sm font-bold text-slate-800">Notifications</p>
                {unread > 0 && (
                  <span className="rounded-full bg-rose-100 px-2 py-0.5 text-[10px] font-bold text-rose-600">
                    {unread} active
                  </span>
                )}
              </div>
              <button
                onClick={() => setOpen(false)}
                className="rounded-lg p-1 text-slate-400 hover:text-slate-600 hover:bg-slate-100 transition-colors"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            {/* Alert List */}
            <div className="max-h-80 overflow-y-auto p-3 space-y-2">
              {isLoading ? (
                <div className="flex items-center justify-center py-6 text-sm text-slate-400">
                  Loading alerts…
                </div>
              ) : !hasAlerts ? (
                <div className="flex flex-col items-center justify-center gap-2 py-8 text-center">
                  <Bell className="w-8 h-8 text-slate-200" />
                  <p className="text-sm font-semibold text-slate-400">All clear!</p>
                  <p className="text-xs text-slate-300">No alerts for this patient.</p>
                </div>
              ) : (
                <AnimatePresence initial={false}>
                  {alerts.map((alert) => (
                    <AlertRow
                      key={alert.id}
                      alert={alert}
                      onAcknowledge={() => handleAcknowledge(alert)}
                      onDelete={() => handleDelete(alert)}
                      isAcking={ackMutation.isPending && ackMutation.variables?.alertId === alert.id}
                      isDeleting={delMutation.isPending && delMutation.variables?.alertId === alert.id}
                    />
                  ))}
                </AnimatePresence>
              )}
            </div>

            {/* Footer */}
            {hasAlerts && (
              <div className="border-t border-slate-100 px-4 py-2.5">
                <p className="text-[11px] text-slate-400 text-center">
                  Showing {alerts.length} alert{alerts.length !== 1 ? 's' : ''} · Auto-refreshes every 30s
                </p>
              </div>
            )}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}
