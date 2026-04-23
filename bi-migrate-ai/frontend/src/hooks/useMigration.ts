import { useMutation } from '@tanstack/react-query'
import { uploadFile } from '../api/client'
import { useStore } from '../store/useStore'

export function useMigration() {
  const { setJobId, setStep, addToast } = useStore()

  const mutation = useMutation({
    mutationFn: (file: File) => uploadFile(file),
    onSuccess: (data) => {
      setJobId(data.job_id)
      setStep(2)
      addToast({ type: 'info', message: `Migration started for ${data.filename}` })
    },
    onError: (err: Error) => {
      addToast({ type: 'error', message: err.message })
    },
  })

  return {
    mutate: mutation.mutate,
    isLoading: mutation.isPending,
    error: mutation.error,
    jobId: useStore((s) => s.jobId),
  }
}
