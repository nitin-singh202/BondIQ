import { ArrowLeft } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import { primaryBtnClass } from '../../components/ui/Primitives'

export function NotFoundPage() {
  const navigate = useNavigate()
  return (
    <div className="flex min-h-[60vh] flex-col items-center justify-center text-center">
      <div className="font-mono text-5xl font-bold text-teal-400">404</div>
      <h1 className="mt-3 text-xl font-semibold text-slate-100">Workspace Route Not Found</h1>
      <p className="mt-1 max-w-md text-sm text-slate-400">
        The requested BondIQ route does not exist. Return to the Executive Overview or select a
        workflow from the sidebar.
      </p>
      <button type="button" onClick={() => navigate('/')} className={`${primaryBtnClass} mt-6`}>
        <ArrowLeft className="h-4 w-4" />
        Return to Overview
      </button>
    </div>
  )
}
