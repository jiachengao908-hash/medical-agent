import { BaseLayout } from '@/layout/base'
import Login from '@/pages/login'
import NotFound from '@/pages/404'
import Chat from '@/pages/chat'
import Index from '@/pages/index'
import Pricing from '@/pages/pricing'
import Repository from '@/pages/repository'
import { AuthGuard } from './auth-guard'
import {
  Outlet,
  RouteObject,
  createBrowserRouter,
  useLocation,
} from 'react-router-dom'

export type IRouteObject = {
  children?: IRouteObject[]
  name?: string
  auth?: boolean
  pure?: boolean
  meta?: unknown
} & Omit<RouteObject, 'children'>

export const routes: IRouteObject[] = [
  {
    path: '/',
    Component: Index,
  },
  {
    path: '/chat/:id',
    Component: Chat,
  },
  {
    path: '/repository',
    Component: Repository,
  },
  {
    path: '/pricing',
    Component: Pricing,
  },
]

function Layout() {
  const location = useLocation()
  return (
    <AuthGuard>
      <BaseLayout>
        <Outlet key={location.pathname} />
      </BaseLayout>
    </AuthGuard>
  )
}

export const router = createBrowserRouter(
  [
    helper({
      path: '/login',
      Component: Login,
      auth: false,
      pure: true,
    }),
    helper({
      path: '/',
      Component: Layout,
      children: routes,
    }),
    helper({
      path: '404',
      Component: NotFound,
      pure: true,
    }),
    helper({
      path: '*',
      Component: NotFound,
    }),
  ],
  {
    basename: import.meta.env.BASE_URL,
  },
)

function helper(route: IRouteObject) {
  const _route = {
    ...route,
  }

  if (_route.children) {
    _route.children = _route.children.map((child) => helper(child))
  }

  if (_route.auth === undefined) {
    _route.auth = true
  }

  return _route as RouteObject
}
