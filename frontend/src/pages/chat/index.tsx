import * as api from '@/api'
import ComPageLayout from '@/components/page-layout'
import ComSender from '@/components/sender'
import { ChatRole, ChatType } from '@/configs'
import { deviceActions } from '@/store/device'
import { sessionState } from '@/store/session'
import { userState } from '@/store/user'
import { usePageTransport } from '@/utils'
import { useMount, useRequest, useUnmount } from 'ahooks'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useParams } from 'react-router-dom'
import { proxy, useSnapshot } from 'valtio'
import ChatMessage from './component/chat-message'
import styles from './index.module.scss'
import { createChatId, transportToChatEnter } from './shared'

type ChatState = {
  list: API.ChatItem[]
}

type ActiveGeneration = {
  controller: AbortController
  requestId: string
  target: API.ChatItem
}

const sessionChatCache = new Map<string, ChatState>()
const activeGenerations = new Map<string, ActiveGeneration>()

function getSessionChat(sessionId: string) {
  const cacheKey = `${userState.token || 'anonymous'}:${sessionId}`
  const cached = sessionChatCache.get(cacheKey)
  if (cached) return cached

  const created = proxy<ChatState>({ list: [] })
  sessionChatCache.set(cacheKey, created)
  return created
}

if (typeof window !== 'undefined') {
  const cancelAllActiveGenerations = () => {
    activeGenerations.forEach((active, sessionId) => {
      active.controller.abort()
      void api.session.cancelGenerationKeepalive({
        session_id: sessionId,
        request_id: active.requestId,
      })
    })
    activeGenerations.clear()
  }
  window.addEventListener('pagehide', cancelAllActiveGenerations)
  window.addEventListener('medi-agent:cancel-all', cancelAllActiveGenerations)
}

async function scrollToBottom() {
  await new Promise((resolve) => setTimeout(resolve))

  const threshold = 200
  const distanceToBottom =
    document.documentElement.scrollHeight -
    document.documentElement.scrollTop -
    document.documentElement.clientHeight

  if (distanceToBottom <= threshold) {
    window.scrollTo({
      top: document.documentElement.scrollHeight,
      behavior: 'smooth',
    })
  }
}

function isCancelledError(error: unknown) {
  if (!(error instanceof Error)) return false
  return (
    error.name === 'AbortError' ||
    error.name === 'CanceledError' ||
    ('code' in error && error.code === 'ERR_CANCELED')
  )
}

export default function Index() {
  const { id } = useParams()
  const { data: ctx } = usePageTransport(transportToChatEnter)
  const sessionStore = useSnapshot(sessionState)

  const [chat] = useState(() => getSessionChat(id!))
  const { list } = useSnapshot(chat) as { list: API.ChatItem[] }

  const history = useRequest(
    async () => {
      const { data } = await api.session.detail({ session_id: id! })
      return data
    },
    {
      manual: true,
      onSuccess(data) {
        data.forEach((item) => {
          if (item.user_question) {
            chat.list.push({
              id: createChatId(),
              role: ChatRole.User,
              type: ChatType.Text,
              content: item.user_question,
            })
          }

          if (item.model_answer) {
            let reference: API.Reference[] = []
            let recommendedQuestions: string[] = []

            if (item.documents) {
              try {
                reference = JSON.parse(item.documents) as API.Reference[]
              } catch (error) {
                console.error(error)
              }
            }

            if (item.recommended_questions) {
              recommendedQuestions = item.recommended_questions.map(
                (question) => question.replace(/^"/, ''),
              )
            }

            chat.list.push({
              id: createChatId(),
              role: ChatRole.Assistant,
              type: ChatType.Document,
              content: item.model_answer,
              think: item.think,
              reference,
              serverMessageId: item.message_id,
              recommended_questions: recommendedQuestions.length
                ? recommendedQuestions
                : undefined,
            })
          }
        })

        setTimeout(() => {
          window.scrollTo({ top: document.documentElement.scrollHeight })
        })
      },
    },
  )

  const generationLoading = useMemo(
    () => list.some((item) => item.loading),
    [list],
  )
  const loading = generationLoading || history.loading
  const loadingRef = useRef(loading)
  loadingRef.current = loading

  useEffect(() => {
    deviceActions.setChatting(loading)
  }, [loading])

  const requestCancellation = useCallback(
    async (active: ActiveGeneration) => {
      active.target.cancelled = true
      active.target.loading = false
      active.target.error = '已停止生成'
      active.controller.abort()
      try {
        await api.session.cancelGeneration({
          session_id: id!,
          request_id: active.requestId,
        })
      } catch (error) {
        if (!isCancelledError(error)) {
          console.warn('后端取消请求未确认', error)
        }
      }
    },
    [id],
  )

  const stopGeneration = useCallback(async () => {
    const active = activeGenerations.get(id!)
    if (!active) return
    activeGenerations.delete(id!)
    await requestCancellation(active)
  }, [id, requestCancellation])

  useUnmount(() => {
    deviceActions.setChatting(false)
  })

  const sendChat = useCallback(
    async (
      target: API.ChatItem,
      message: string,
      attachments: string[] = [],
      medicalContext?: API.MedicalContext,
      deepResearch = false,
    ) => {
      const controller = new AbortController()
      const requestId = target.requestId || crypto.randomUUID()
      target.requestId = requestId
      target.loading = true
      target.cancelled = false
      target.error = undefined
      target.progress = []
      activeGenerations.set(id!, { controller, requestId, target })

      try {
        const res = await api.session.chat(
          {
            id: id!,
            message,
            web_search: sessionStore.useWeb,
            deep_research: deepResearch,
            attachments,
            medical_context: medicalContext,
            request_id: requestId,
          },
          {
            signal: controller.signal,
            cancelRepeat: false,
          },
        )

        const reader = res.data.getReader()
        await readEventStream(reader)
      } catch (error: unknown) {
        if (isCancelledError(error) || controller.signal.aborted) {
          target.cancelled = true
          target.error = target.error || '已停止生成'
          return
        }
        target.error = error instanceof Error ? error.message : '请求失败'
        throw error
      } finally {
        target.loading = false
        if (activeGenerations.get(id!)?.requestId === requestId) {
          activeGenerations.delete(id!)
        }
      }

      async function readEventStream(
        reader: ReadableStreamDefaultReader<AllowSharedBufferSource>,
      ) {
        let buffer = ''
        const decoder = new TextDecoder('utf-8')

        while (true) {
          const { value, done } = await reader.read()
          buffer += decoder.decode(value, { stream: !done })
          buffer = buffer.replace(/\r\n/g, '\n')

          let boundary = buffer.indexOf('\n\n')
          while (boundary !== -1) {
            const block = buffer.slice(0, boundary)
            buffer = buffer.slice(boundary + 2)
            if (parseEventBlock(block)) {
              return
            }
            void scrollToBottom()
            boundary = buffer.indexOf('\n\n')
          }

          if (done) {
            if (buffer.trim()) parseEventBlock(buffer)
            return
          }
        }
      }

      function parseEventBlock(block: string) {
        let eventName = 'message'
        const dataLines: string[] = []
        block.split('\n').forEach((line) => {
          if (line.startsWith('event:')) {
            eventName = line.slice('event:'.length).trim()
          } else if (line.startsWith('data:')) {
            dataLines.push(line.slice('data:'.length).trimStart())
          }
        })

        const rawData = dataLines.join('\n').trim()
        if (!rawData) return false
        if (rawData === '[DONE]') {
          target.loading = false
          return true
        }

        try {
          const payload = JSON.parse(rawData)
          if (eventName === 'error' || payload.role === 'error') {
            target.error = payload.content || '模型服务调用失败'
            return false
          }

          if (payload.role === 'agent') {
            const progress = payload.content?.trim()
            if (progress && !target.progress?.includes(progress)) {
              target.progress = [...(target.progress || []), progress]
            }
            return false
          }

          if (payload.content && payload.role === 'assistant') {
            if (payload.thinking) {
              target.think = `${target.think || ''}${payload.content}`
            } else {
              target.content = `${target.content || ''}${payload.content}`
            }
          }
          if (payload.message_id) target.serverMessageId = payload.message_id
          if (payload.request_id) target.requestId = payload.request_id
          if (payload.documents?.length) target.reference = payload.documents
          if (payload.recommended_questions?.length) {
            target.recommended_questions = payload.recommended_questions
          }
          if (payload.image_results)
            target.image_results = payload.image_results
          if (payload.video_results)
            target.video_results = payload.video_results
        } catch (error) {
          console.warn('SSE 数据解析失败', error, rawData)
        }
        return false
      }
    },
    [id, sessionStore.useWeb],
  )

  const send = useCallback(
    async (
      message: string,
      attachments: string[] = [],
      medicalContext?: API.MedicalContext,
    ) => {
      if (loadingRef.current || !message) return

      const deepResearch = sessionStore.useDeep
      const requestId = crypto.randomUUID()
      chat.list.push({
        id: createChatId(),
        role: ChatRole.User,
        type: ChatType.Text,
        content: message,
        medicalContext,
        attachments,
        deepResearch,
      })
      chat.list.push({
        id: createChatId(),
        role: ChatRole.Assistant,
        type: ChatType.Document,
        content: '',
        requestId,
        progress: [],
      })
      void scrollToBottom()

      const target = chat.list[chat.list.length - 1]
      await sendChat(target, message, attachments, medicalContext, deepResearch)
    },
    [chat, sendChat, sessionStore.useDeep],
  )

  const retryAnswer = useCallback(
    async (item: API.ChatItem) => {
      if (loadingRef.current) return
      const assistantIndex = chat.list.findIndex(
        (candidate) => candidate.id === item.id,
      )
      const userItem = chat.list[assistantIndex - 1]
      if (assistantIndex < 1 || !userItem || userItem.role !== ChatRole.User) {
        window.$app.message.error('找不到对应的问题，无法重新生成')
        return
      }

      if (
        item.serverMessageId &&
        !item.serverMessageId.startsWith('snapshot-')
      ) {
        await api.session.deleteMessage(item.serverMessageId)
      }

      const replacement: API.ChatItem = {
        id: createChatId(),
        role: ChatRole.Assistant,
        type: ChatType.Document,
        content: '',
        requestId: crypto.randomUUID(),
        progress: [],
      }
      chat.list.splice(assistantIndex, 1, replacement)
      const replacementTarget = chat.list[assistantIndex]
      await sendChat(
        replacementTarget,
        userItem.content || '',
        userItem.attachments,
        userItem.medicalContext,
        userItem.deepResearch,
      )
    },
    [chat, sendChat],
  )

  const deleteAnswer = useCallback(
    (item: API.ChatItem) => {
      window.$app.modal.confirm({
        title: '删除本轮问答？',
        content: '该操作会同时删除这一条问题和回答。',
        okText: '删除',
        okButtonProps: { danger: true },
        cancelText: '取消',
        onOk: async () => {
          if (
            item.serverMessageId &&
            !item.serverMessageId.startsWith('snapshot-')
          ) {
            await api.session.deleteMessage(item.serverMessageId)
          }
          const assistantIndex = chat.list.findIndex(
            (candidate) => candidate.id === item.id,
          )
          if (assistantIndex === -1) return
          const deleteStart =
            chat.list[assistantIndex - 1]?.role === ChatRole.User
              ? assistantIndex - 1
              : assistantIndex
          const deleteCount = deleteStart === assistantIndex ? 1 : 2
          chat.list.splice(deleteStart, deleteCount)
          window.$app.message.success('本轮问答已删除')
        },
      })
    },
    [chat],
  )

  const toggleLike = useCallback(
    (item: API.ChatItem) => {
      const target = chat.list.find((candidate) => candidate.id === item.id)
      if (!target) return
      target.liked = !target.liked
      window.$app.message.success(target.liked ? '已点赞' : '已取消点赞')
    },
    [chat],
  )

  useMount(async () => {
    if (chat.list.length) {
      return
    }
    if (ctx?.data.message) {
      await send(
        ctx.data.message,
        ctx.data.attachments,
        ctx.data.medicalContext,
      )
    } else {
      history.run()
    }
  })

  return (
    <ComPageLayout
      sender={
        <ComSender
          loading={loading}
          stoppable={generationLoading}
          onSend={send}
          onStop={stopGeneration}
        />
      }
    >
      <div className={styles['chat-page']}>
        <ChatMessage
          list={list}
          onSend={send}
          onRetry={retryAnswer}
          onDelete={deleteAnswer}
          onLike={toggleLike}
        />
      </div>
    </ComPageLayout>
  )
}
