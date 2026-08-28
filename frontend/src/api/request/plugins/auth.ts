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
