import { userState } from '@/store/user'
import { Navigate, useLocation } from 'react-router-dom'
import { useSnapshot } from 'valtio'

export function AuthGuard({ children }: { children: React.ReactNode }) {
  const { token, _persist } = useSnapshot(userState)
  const location = useLocation()

  if (!_persist.loaded) {
    return null
  }

  if (!token) {
    return <Navigate replace state={{ from: location }} to="/login" />
  }

  return <>{children}</>
}
