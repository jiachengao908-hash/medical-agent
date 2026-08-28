# Frontend Auth Flow Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add frontend login/register, authenticated API requests, route guards, and real session creation so unauthenticated users are redirected instead of seeing chat errors.

**Architecture:** Reuse the existing Valtio `userState` persisted token store. Add a small auth API module, an axios auth plugin that attaches `Authorization: Bearer <token>`, a route guard around protected pages, and a login page with tabs for login/register. Keep the existing backend endpoints unchanged.

**Tech Stack:** React 18, TypeScript, React Router v6, Ant Design, Axios, Valtio, Vite.

---

## File Structure

- Create `frontend/src/api/auth.ts` — login/register API calls.
- Modify `frontend/src/api/index.ts` — export `auth` API namespace.
- Create `frontend/src/api/request/plugins/auth.ts` — axios request interceptor for `Authorization` header.
- Modify `frontend/src/api/request/request.ts` — install the new auth plugin.
- Modify `frontend/src/api/request/plugins/error-toast.ts` — handle 401 by clearing token and redirecting to `/login`.
- Modify `frontend/src/store/user.ts` — allow clearing token/username and add a `logout()` action.
- Create `frontend/src/pages/login/index.tsx` — login/register page.
- Create `frontend/src/pages/login/index.scss` — login page styles.
- Create `frontend/src/router/auth-guard.tsx` — protected-route wrapper.
- Modify `frontend/src/router/routes.tsx` — add `/login` route and wrap protected layout.
- Modify `frontend/src/layout/base/nav.tsx` — show logged-in user and logout action.
- Modify `frontend/src/utils/useSendMessage.ts` — call `/create_session` instead of hardcoded session id.

---

## Task 1: Add auth API module

**Files:**
- Create: `frontend/src/api/auth.ts`
- Modify: `frontend/src/api/index.ts`

- [ ] **Step 1: Create `auth.ts`**

Write this file exactly:

```ts
import { request } from './request'

export function login(data: { username: string; password: string }) {
  return request.post<{ access_token: string; token_type: string }>(
    '/login',
    data,
    {
      loading: true,
      errorToast: true,
    },
  )
}

export function register(data: { username: string; password: string }) {
  return request.post<{ message: string }>('/register', data, {
    loading: true,
    errorToast: true,
  })
}
```

- [ ] **Step 2: Export auth API namespace**

Modify `frontend/src/api/index.ts` from:

```ts
export * as session from './session'
export * as repository from './repository'
```

to:

```ts
export * as auth from './auth'
export * as session from './session'
export * as repository from './repository'
```

- [ ] **Step 3: Run TypeScript check**

Run:

```bash
cd frontend && npm run build
```

Expected: build may fail later because later tasks are not implemented yet only if imports are added elsewhere; after Task 1 alone, it should compile.

---

## Task 2: Update user store for logout support

**Files:**
- Modify: `frontend/src/store/user.ts`

- [ ] **Step 1: Change action signatures and add logout**

Replace the `actions` object with:

```ts
const actions = {
  setToken(token: string | null) {
    state.token = token
  },
  setUsername(username: string | null) {
    state.username = username
  },
  logout() {
    state.token = null
    state.username = null
  },
}
```

- [ ] **Step 2: Run TypeScript check**

Run:

```bash
cd frontend && npm run build
```

Expected: PASS.

---

## Task 3: Add axios auth plugin and 401 handling

**Files:**
- Create: `frontend/src/api/request/plugins/auth.ts`
- Modify: `frontend/src/api/request/request.ts`
- Modify: `frontend/src/api/request/plugins/error-toast.ts`

- [ ] **Step 1: Create auth request plugin**

Write `frontend/src/api/request/plugins/auth.ts` exactly:

```ts
import { userState } from '@/store/user'
import { IRequestPlugin } from './plugin'

export const authPlugin: IRequestPlugin = {
  preinstall(instance) {
    instance.interceptors.request.use((config) => {
      if (userState.token) {
        config.headers.Authorization = `Bearer ${userState.token}`
      }
      return config
    })
  },
}
```

- [ ] **Step 2: Install authPlugin**

Modify `frontend/src/api/request/request.ts` imports from:

```ts
import axios, { AxiosRequestConfig } from 'axios'
import { errorToastPlugin } from './plugins/error-toast'
```

to:

```ts
import axios, { AxiosRequestConfig } from 'axios'
import { authPlugin } from './plugins/auth'
import { errorToastPlugin } from './plugins/error-toast'
```

Then modify the plugin list from:

```ts
  installPlugins(instance, [
    servicePlugin,
    loadingPlugin,
    repeatPlugin,
    errorToastPlugin,
  ])
```

to:

```ts
  installPlugins(instance, [
    authPlugin,
    servicePlugin,
    loadingPlugin,
    repeatPlugin,
    errorToastPlugin,
  ])
```

- [ ] **Step 3: Add 401 handling to error toast plugin**

Modify `frontend/src/api/request/plugins/error-toast.ts` imports from:

```ts
import { AxiosRequestConfig, AxiosResponse, CanceledError } from 'axios'
import { ResponseError } from '../error'
import { IRequestPlugin } from './plugin'
```

to:

```ts
import { userActions } from '@/store/user'
import { AxiosRequestConfig, AxiosResponse, CanceledError } from 'axios'
import { ResponseError } from '../error'
import { IRequestPlugin } from './plugin'
```

Modify `NETWORK_ERROR_MAP` so it includes 401:

```ts
const NETWORK_ERROR_MAP = {
  401: '未登录或登录已过期，请重新登录',
  429: '请求过于频繁，请稍后再试',
}
```

Insert this block after `const status = response?.status ?? ''`:

```ts
        if (status === 401) {
          userActions.logout()
          if (window.location.pathname !== '/login') {
            window.location.href = '/login'
          }
        }
```

The final middle of the error handler should look like:

```ts
        const status = response?.status ?? ''
        if (status === 401) {
          userActions.logout()
          if (window.location.pathname !== '/login') {
            window.location.href = '/login'
          }
        }

        const message =
          error instanceof ResponseError
            ? error.message
            : NETWORK_ERROR_MAP[status as keyof typeof NETWORK_ERROR_MAP] ||
              response?.data?.message ||
              response?.data?.detail ||
              response?.data?.error ||
              error.message ||
              '请求错误'
```

- [ ] **Step 4: Run TypeScript check**

Run:

```bash
cd frontend && npm run build
```

Expected: PASS.

---

## Task 4: Add login/register page

**Files:**
- Create: `frontend/src/pages/login/index.tsx`
- Create: `frontend/src/pages/login/index.scss`

- [ ] **Step 1: Create login page component**

Write `frontend/src/pages/login/index.tsx` exactly:

```tsx
import * as api from '@/api'
import { userActions } from '@/store/user'
import { Button, Card, Form, Input, Tabs, Typography } from 'antd'
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import './index.scss'

const { Title, Text } = Typography

type AuthForm = {
  username: string
  password: string
}

export default function Login() {
  const navigate = useNavigate()
  const [activeKey, setActiveKey] = useState('login')

  async function handleLogin(values: AuthForm) {
    const res = await api.auth.login(values)
    userActions.setToken(res.data.access_token)
    userActions.setUsername(values.username)
    window.$app.message.success('登录成功')
    navigate('/', { replace: true })
  }

  async function handleRegister(values: AuthForm) {
    await api.auth.register(values)
    window.$app.message.success('注册成功，请登录')
    setActiveKey('login')
  }

  function renderForm(type: 'login' | 'register') {
    return (
      <Form<AuthForm>
        layout="vertical"
        requiredMark={false}
        onFinish={type === 'login' ? handleLogin : handleRegister}
      >
        <Form.Item
          label="用户名"
          name="username"
          rules={[{ required: true, message: '请输入用户名' }]}
        >
          <Input autoComplete="username" placeholder="请输入用户名" />
        </Form.Item>

        <Form.Item
          label="密码"
          name="password"
          rules={[{ required: true, message: '请输入密码' }]}
        >
          <Input.Password
            autoComplete={type === 'login' ? 'current-password' : 'new-password'}
            placeholder="请输入密码"
          />
        </Form.Item>

        <Button block htmlType="submit" type="primary">
          {type === 'login' ? '登录' : '注册'}
        </Button>
      </Form>
    )
  }

  return (
    <div className="login-page">
      <Card className="login-page__card">
        <div className="login-page__header">
          <Title level={3}>{import.meta.env.VITE_TITLE}</Title>
          <Text type="secondary">请登录后使用医疗问诊助手</Text>
        </div>
        <Tabs
          activeKey={activeKey}
          centered
          items={[
            {
              key: 'login',
              label: '登录',
              children: renderForm('login'),
            },
            {
              key: 'register',
              label: '注册',
              children: renderForm('register'),
            },
          ]}
          onChange={setActiveKey}
        />
      </Card>
    </div>
  )
}
```

- [ ] **Step 2: Create login styles**

Write `frontend/src/pages/login/index.scss` exactly:

```scss
.login-page {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px;
  background: linear-gradient(135deg, #f3f7ff 0%, #eef9f5 100%);

  &__card {
    width: min(420px, 100%);
    border-radius: 18px;
    box-shadow: 0 18px 48px rgb(24 52 92 / 12%);
  }

  &__header {
    text-align: center;
    margin-bottom: 18px;

    h3 {
      margin-bottom: 8px;
    }
  }
}
```

- [ ] **Step 3: Run TypeScript check**

Run:

```bash
cd frontend && npm run build
```

Expected: build may fail because `/login` route has not been added yet only if the page is imported nowhere. If imported nowhere, it should PASS.

---

## Task 5: Add route guard and login route

**Files:**
- Create: `frontend/src/router/auth-guard.tsx`
- Modify: `frontend/src/router/routes.tsx`

- [ ] **Step 1: Create AuthGuard**

Write `frontend/src/router/auth-guard.tsx` exactly:

```tsx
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
```

- [ ] **Step 2: Update routes imports**

Modify `frontend/src/router/routes.tsx` imports to include Login and AuthGuard.

Change:

```tsx
import { BaseLayout } from '@/layout/base'
import NotFound from '@/pages/404'
import Chat from '@/pages/chat'
import Index from '@/pages/index'
import Pricing from '@/pages/pricing'
import Repository from '@/pages/repository'
```

to:

```tsx
import { BaseLayout } from '@/layout/base'
import NotFound from '@/pages/404'
import Chat from '@/pages/chat'
import Index from '@/pages/index'
import Login from '@/pages/login'
import Pricing from '@/pages/pricing'
import Repository from '@/pages/repository'
import { AuthGuard } from './auth-guard'
```

- [ ] **Step 3: Wrap Layout with AuthGuard**

Modify `Layout()` from:

```tsx
function Layout() {
  const location = useLocation()
  return (
    <BaseLayout>
      <Outlet key={location.pathname} />
    </BaseLayout>
  )
}
```

to:

```tsx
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
```

- [ ] **Step 4: Add login route outside protected layout**

Modify the `createBrowserRouter` route array from:

```tsx
  [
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
```

to:

```tsx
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
```

- [ ] **Step 5: Run TypeScript check**

Run:

```bash
cd frontend && npm run build
```

Expected: PASS.

---

## Task 6: Add logout UI in sidebar

**Files:**
- Modify: `frontend/src/layout/base/nav.tsx`

- [ ] **Step 1: Update imports**

Change imports from:

```tsx
import { Avatar } from 'antd'
import { useMemo } from 'react'
import { Link } from 'react-router-dom'
```

to:

```tsx
import { userActions, userState } from '@/store/user'
import { Avatar, Tooltip } from 'antd'
import { useMemo } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useSnapshot } from 'valtio'
```

- [ ] **Step 2: Add snapshot, navigate, logout handler**

Inside `Nav()` after `const list = useMemo(...)`, add:

```tsx
  const navigate = useNavigate()
  const { username } = useSnapshot(userState)

  function logout() {
    userActions.logout()
    navigate('/login', { replace: true })
  }
```

- [ ] **Step 3: Replace static Avatar**

Replace:

```tsx
      <Avatar>W</Avatar>
```

with:

```tsx
      <Tooltip title="退出登录">
        <Avatar className="base-layout-nav__avatar" onClick={logout}>
          {(username || 'U').slice(0, 1).toUpperCase()}
        </Avatar>
      </Tooltip>
```

- [ ] **Step 4: Add nav avatar style**

Modify `frontend/src/layout/base/nav.scss` and add this block inside `.base-layout-nav` if not present:

```scss
  &__avatar {
    cursor: pointer;
    margin-top: auto;
  }
```

If `.base-layout-nav` already contains nested blocks, add this nested block inside it.

- [ ] **Step 5: Run TypeScript check**

Run:

```bash
cd frontend && npm run build
```

Expected: PASS.

---

## Task 7: Replace hardcoded session id with backend session creation

**Files:**
- Modify: `frontend/src/utils/useSendMessage.ts`

- [ ] **Step 1: Add API import**

Change imports from:

```ts
import { transportToChatEnter } from '@/pages/chat/shared'
import { sessionActions } from '@/store/session'
```

to:

```ts
import * as api from '@/api'
import { transportToChatEnter } from '@/pages/chat/shared'
import { sessionActions } from '@/store/session'
```

- [ ] **Step 2: Replace hardcoded session creation**

Replace:

```ts
    const data = { session_id: 'e2564b0f020a4f89' }
```

with:

```ts
    const res = await api.session.create()
    const data = res.data
```

- [ ] **Step 3: Run TypeScript check**

Run:

```bash
cd frontend && npm run build
```

Expected: PASS. If TypeScript says `session_id` does not exist, inspect the actual axios response shape. The intended successful runtime shape from backend is `{ session_id: string, status: 'success', message: string }`; update the existing `api.session.create` return type to match if needed:

```ts
export function create(params?: {}, options?: AxiosRequestConfig) {
  return request.post<{
    session_id: string
    status: string
    message: string
  }>(`/create_session`, params, options)
}
```

- [ ] **Step 4: Verify session id no longer hardcoded**

Run:

```bash
cd frontend && grep -R "e2564b0f020a4f89" -n src || true
```

Expected: no output.

---

## Task 8: End-to-end verification

**Files:**
- No code files. Verification only.

- [ ] **Step 1: Run frontend build**

Run:

```bash
cd frontend && npm run build
```

Expected: PASS with Vite production build output.

- [ ] **Step 2: Run backend syntax check for auth changes already made**

Run:

```bash
cd backend && python3 -m py_compile app/router/ai_serarch_rt.py app/router/history_rt.py app/service/agent/agent.py app/service/agent/tools.py app/service/agent/nodes/execute.py app/service/agent/state.py app/service/core/file_parse.py
```

Expected: no output, exit code 0.

- [ ] **Step 3: Manual browser verification**

Run:

```bash
cd frontend && npm run dev
```

Expected behavior:
1. Open `/` while logged out → automatically redirects to `/login`.
2. Register a user → success toast, stays on login tab.
3. Login → success toast, redirects to `/`.
4. Send a message → frontend calls `/create_session`, navigates to `/chat/<new-session-id>`, then calls `/ai_search/` or `/deep_research/` with `Authorization` header.
5. Clear localStorage token and refresh `/chat/<id>` → redirects to `/login`.
6. Force an expired/invalid token → API returns 401, frontend clears token and redirects to `/login`.

---

## Self-Review

- Spec coverage: login/register page, route guard, token persistence, auth header injection, 401 redirect, and real session creation are all covered.
- Placeholder scan: no TBD/TODO/"similar to" placeholders remain.
- Type consistency: `userActions.logout()`, `userState.token`, `api.auth.login`, `api.session.create`, and `AuthGuard` signatures are defined before use.
