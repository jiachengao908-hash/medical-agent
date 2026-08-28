import { AxiosRequestConfig, AxiosResponse, CanceledError } from 'axios'
import { ErrorResponseData, ResponseError } from '../error'
import { IRequestPlugin } from './plugin'
import { userActions } from '@/store/user'

const NETWORK_ERROR_MAP = {
  401: '未登录或登录已过期，请重新登录',
  429: '请求过于频繁，请稍后再试',
}

export const errorToastPlugin: IRequestPlugin = {
  postinstall(instance) {
    instance.interceptors.response.use(
      (response) => response,
      (error) => {
        const response = error.response as
          | AxiosResponse<ErrorResponseData>
          | undefined
        const config = (response?.config ?? error?.config) as AxiosRequestConfig

        if (config && !config.errorToast) return Promise.reject(error)

        // CanceledError 主要来源于 repeat.ts 取消重复请求
        // 该错误不应展示给用户
        if (error instanceof CanceledError) return Promise.reject(error)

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

        window.$app.message.error(message)

        return Promise.reject(error)
      },
    )
  },
}
