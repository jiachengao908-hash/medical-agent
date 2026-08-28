import { request } from './request'

export function login(data: { username: string; password: string }) {
  return request.post<{
    access_token: string
    token_type: string
    username: string
    can_upload_common_knowledge: boolean
  }>(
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

export function me() {
  return request.get<{
    user_id: string
    username: string
    can_upload_common_knowledge: boolean
  }>('/me')
}
