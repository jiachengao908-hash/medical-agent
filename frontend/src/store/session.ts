import { proxy } from 'valtio'

const state = proxy({
  list: [] as API.Session[],
  useWeb: true,
  useDeep: true,
})

const actions = {
  setList(list: API.Session[]) {
    state.list = list
  },
  mergeList(list: API.Session[]) {
    const remoteIds = new Set(list.map((item) => item.session_id))
    const pendingLocal = state.list.filter(
      (item) => !remoteIds.has(item.session_id),
    )
    state.list = [...pendingLocal, ...list]
  },
  add(item: API.Session) {
    actions.upsert(item)
  },
  upsert(item: API.Session) {
    const index = state.list.findIndex(
      (session) => session.session_id === item.session_id,
    )
    if (index >= 0) {
      state.list[index] = {
        ...state.list[index],
        ...item,
      }
      return
    }
    state.list.unshift(item)
  },
  setUseWeb(useWeb: boolean) {
    state.useWeb = useWeb
  },

  setUseDeep(useDeep: boolean) {
    state.useDeep = useDeep
  },
}

export const sessionState = state
export const sessionActions = actions
