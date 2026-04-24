import { useEffect, useRef, useCallback } from 'react'
import { useStore } from '../store/useStore'

const MAX_LOG_LINES = 20

export function useWebSocket(jobId: string | null) {
  const wsRef = useRef<WebSocket | null>(null)
  const retriesRef = useRef(0)
  const { setMigrationStatus, addToast } = useStore()

  const connect = useCallback(() => {
    if (!jobId) return
    // Use the page's own host/port so the WS goes through Vite's proxy (/api → backend)
    const wsProto = window.location.protocol === 'https:' ? 'wss' : 'ws'
    const ws = new WebSocket(`${wsProto}://${window.location.host}/api/ws/status/${jobId}`)
    wsRef.current = ws

    ws.onmessage = (ev) => {
      try {
        const data = JSON.parse(ev.data)
        if (data.error) return

        const timestamp = new Date().toLocaleTimeString()
        setMigrationStatus({
          currentStage: data.current_stage ?? 0,
          stageName: data.stage_name ?? '',
          status: data.status ?? 'running',
          totalFormulas: data.total_formulas ?? 0,
          translatedFormulas: data.translated_formulas ?? 0,
          manualItems: data.manual_items ?? 0,
          errorMessage: data.error_message,
        })

        useStore.setState((state) => {
          const newLog = `[${timestamp}] Stage ${data.current_stage}: ${data.stage_name}`
          const logs = [...state.migrationStatus.logMessages, newLog].slice(-MAX_LOG_LINES)
          return { migrationStatus: { ...state.migrationStatus, logMessages: logs } }
        })

        if (data.status === 'completed') {
          retriesRef.current = 5
          addToast({ type: 'success', message: 'Migration complete! Click "Continue to Review" to proceed.' })
        } else if (data.status === 'failed') {
          retriesRef.current = 5
          addToast({ type: 'error', message: `Migration failed: ${data.error_message || 'Unknown error'}` })
        } else {
          retriesRef.current = 0
        }
      } catch {
        /* ignore parse errors */
      }
    }

    ws.onerror = () => {
      ws.close()
    }

    ws.onclose = () => {
      if (retriesRef.current < 5) {
        const delay = Math.min(1000 * 2 ** retriesRef.current, 30000)
        retriesRef.current += 1
        setTimeout(connect, delay)
      }
    }
  }, [jobId, setMigrationStatus, addToast])

  useEffect(() => {
    if (jobId) {
      retriesRef.current = 0
      connect()
    }
    return () => {
      wsRef.current?.close()
    }
  }, [jobId, connect])

  const disconnect = useCallback(() => {
    retriesRef.current = 5 // stop retries
    wsRef.current?.close()
  }, [])

  return { disconnect }
}
