import { AxiosRequestConfig } from 'axios'
import { request } from './request'

export function list(
  params?: Record<string, unknown>,
  options?: AxiosRequestConfig,
) {
  return request.get<API.Repository[]>('/get_files/', {
    ...options,
    params,
  })
}

export function deleteFile(
  params?: Pick<API.Repository, 'file_name' | 'knowledge_scope'>,
  options?: AxiosRequestConfig,
) {
  return request.delete<{ message: string }>('/delete_file/', {
    ...options,
    params: {
      file_name: params?.file_name,
      scope: params?.knowledge_scope ?? 'personal',
    },
  })
}
