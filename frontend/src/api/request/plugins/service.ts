import { AxiosResponse } from 'axios'
import { ErrorResponseData, ResponseError } from '../error'
import { IRequestPlugin } from './plugin'

export const CODE_KEY = 'status'
export const MESSAGE_KEY = 'message'

/**
 * 处理与后端接口上的约定
 */
export const servicePlugin: IRequestPlugin = {
  install(instance) {
    instance.interceptors.response.use(
      (response) => {
        const data: unknown = response?.data
        if (!response || !isObject(data)) return response
        if (!(CODE_KEY in data)) return response

        const code = data[CODE_KEY]
        if (code !== 'success') {
          const message = getMessage(data)
          const error = new ResponseError(message, response)
          return Promise.reject(error)
        }

        return response
      },
      (error) => {
        const response = error.response as
          | AxiosResponse<ErrorResponseData>
          | undefined

        const data = response?.data
        if (!response || !isObject(data)) return Promise.reject(error)

        const code = data[CODE_KEY]
        if (code === 'error') {
          const message = getMessage(data)
          const error = new ResponseError(message, response)
          return Promise.reject(error)
        }

        return Promise.reject(error)
      },
    )
  },
}

function isObject(value: unknown): value is Record<string, unknown> {
  return value != null && typeof value === 'object'
}

function getMessage(data: Record<string, unknown>) {
  const message = data[MESSAGE_KEY]
  if (typeof message === 'string') return message

  const detail = data.detail
  return typeof detail === 'string' ? detail : '接口数据异常'
}
