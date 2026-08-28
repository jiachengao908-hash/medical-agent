import { userState } from '@/store/user'
import { AxiosRequestConfig } from 'axios'
import { request } from './request'

export function list(
  params?: Record<string, never>,
  options?: AxiosRequestConfig,
) {
  return request.get<{
    sessions: API.Session[]
  }>(`/get_sessions/`, {
    ...options,
    params,
  })
}

export function detail(
  params: {
    session_id: string
  },
  options?: AxiosRequestConfig,
) {
  return request.get<
    {
      created_at: string
      message_id: string
      session_id: string
      user_question: string
      model_answer: string
      think?: string
      documents?: string
      recommended_questions?: string[]
    }[]
  >(`/get_messages/`, {
    ...options,
    params,
  })
}

export function create(
  params?: Record<string, never>,
  options?: AxiosRequestConfig,
) {
  return request.post<{
    session_id: string
    status: string
    message: string
  }>(`/create_session`, params, options)
}

export function chat(
  params: {
    id: string
    message: string
    web_search?: boolean
    deep_research?: boolean
    attachments?: string[]
    medical_context?: API.MedicalContext
    request_id?: string
  },
  options?: AxiosRequestConfig,
) {
  const { id, deep_research, ..._params } = params
  if (deep_research) {
    return request.post<ReadableStream>(
      '/deep_research/',
      {
        ..._params,
      },
      {
        headers: {
          Accept: 'text/event-stream',
        },
        responseType: 'stream',
        adapter: 'fetch',
        loading: false,
        params: {
          session_id: id,
        },
        ...options,
      },
    )
  }
  return request.post<ReadableStream>(
    '/ai_search/',
    {
      ..._params,
    },
    {
      headers: {
        Accept: 'text/event-stream',
      },
      responseType: 'stream',
      adapter: 'fetch',
      loading: false,
      params: {
        session_id: id,
      },
      ...options,
    },
  )
}

export function upload(
  params: { files: File; is_public?: boolean },
  options?: AxiosRequestConfig,
) {
  const form = new FormData()
  form.append('files', params.files)
  const {
    headers: optionHeaders,
    params: optionParams,
    ...restOptions
  } = options ?? {}
  return request.post<API.Result<{ file_id: string; url: string }>>(
    `/upload_files/`,
    form,
    {
      ...restOptions,
      headers: {
        'Content-Type': 'multipart/form-data',
        ...optionHeaders,
      },
      params: {
        ...optionParams,
        is_public: params.is_public ?? false,
      },
    },
  )
}

export function cancelGeneration(
  params: { session_id: string; request_id: string },
  options?: AxiosRequestConfig,
) {
  return request.post<{
    status: 'success'
    message: string
    cancelled: boolean
  }>('/cancel_generation/', undefined, {
    ...options,
    params,
    loading: false,
    errorToast: false,
    cancelRepeat: false,
  })
}

export function cancelGenerationKeepalive(params: {
  session_id: string
  request_id: string
}) {
  const query = new URLSearchParams(params)
  const base = String(import.meta.env.VITE_API_BASE || '').replace(/\/$/, '')
  const headers: HeadersInit = {}
  if (userState.token) {
    headers.Authorization = `Bearer ${userState.token}`
  }
  return fetch(`${base}/cancel_generation/?${query.toString()}`, {
    method: 'POST',
    headers,
    credentials: 'include',
    keepalive: true,
  })
}

export function deleteMessage(messageId: string, options?: AxiosRequestConfig) {
  return request.delete<{ status: 'success'; message: string }>(
    `/delete_message/${encodeURIComponent(messageId)}`,
    options,
  )
}
