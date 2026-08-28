import { AxiosResponse } from 'axios'

export type ErrorResponseData = {
  message?: string
  detail?: string
  error?: string
  [key: string]: unknown
}

export class ResponseError extends Error {
  response: AxiosResponse<ErrorResponseData> | undefined

  constructor(message: string, response?: AxiosResponse<ErrorResponseData>) {
    super(message)
    this.response = response
  }
}
