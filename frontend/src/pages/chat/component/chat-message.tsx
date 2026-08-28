import { ChatRole, ChatType } from '@/configs'
import { SyncOutlined } from '@ant-design/icons'
import classNames from 'classnames'
import { useMemo } from 'react'
import { createChatIdText } from '../shared'
import styles from './chat-message.module.css'
import { Result } from './result'

// 用户消息组件，渲染用户发送的消息
function UserMessage(props: { item: API.ChatItem }) {
  const { item } = props
  const medicalContext = item.medicalContext
  const fields: Array<[keyof API.MedicalContext, string]> = [
    ['age', '年龄'],
    ['gender', '性别'],
    ['duration', '病程'],
    ['temperature', '体温'],
    ['history', '既往史'],
    ['allergies', '过敏史'],
    ['medications', '当前用药'],
  ]
  const contextItems = fields
    .map(([key, label]) => ({ label, value: medicalContext?.[key] }))
    .filter((item) => item.value !== undefined && item.value !== '')

  return (
    <>
      <div
        className={classNames(
          styles['chat-message-item'],
          styles['chat-message-item--user'],
        )}
      >
        {item.content}
      </div>
      {contextItems.length ? (
        <div className={styles['chat-message-medical-context']}>
          <div className={styles['chat-message-medical-context__title']}>
            已提交问诊信息
          </div>
          <div className={styles['chat-message-medical-context__grid']}>
            {contextItems.map((contextItem) => (
              <div
                className={styles['chat-message-medical-context__item']}
                key={contextItem.label}
              >
                <span>{contextItem.label}</span>
                <strong>{contextItem.value}</strong>
              </div>
            ))}
          </div>
        </div>
      ) : null}
    </>
  )
}

function ResearchLoading(props: {
  status: 'processing' | 'success' | 'failed'
  progress?: string[]
}) {
  const { status, progress = [] } = props
  if (status === 'success') return null

  return (
    <div className={styles['chat-status']}>
      {status === 'processing' ? (
        <div className={styles['chat-status__content']}>
          <div>
            深度问诊中
            <SyncOutlined spin style={{ marginLeft: 8 }} />
          </div>
          {progress.map((message, index) => (
            <div
              className={styles['chat-status__progress']}
              key={`${message}-${index}`}
            >
              【{message}】
            </div>
          ))}
        </div>
      ) : (
        '失败'
      )}
    </div>
  )
}

// AI助手消息组件，渲染AI回复的消息
function AssistantMessage(props: {
  item: API.ChatItem
  isEnd?: boolean
  onSend?: (text: string) => void
  onRetry?: (item: API.ChatItem) => void | Promise<void>
  onDelete?: (item: API.ChatItem) => void | Promise<void>
  onLike?: (item: API.ChatItem) => void
}) {
  const { item, isEnd, onSend, onRetry, onDelete, onLike } = props

  // 为文档类型消息生成唯一ID，用于定位和滚动
  const id = useMemo(() => {
    if (item.type === ChatType.Document) {
      return createChatIdText(item.id)
    }
  }, [item.id, item.type])

  return (
    <div id={id} className={classNames(styles['chat-message-item'])}>
      <Result
        item={item}
        isEnd={isEnd}
        onSend={onSend}
        onRetry={onRetry}
        onDelete={onDelete}
        onLike={onLike}
      />
    </div>
  )
}

// 聊天消息列表组件，根据消息类型渲染不同的消息组件
export default function ChatMessage(props: {
  list: API.ChatItem[]
  onSend?: (text: string) => void
  onRetry?: (item: API.ChatItem) => void | Promise<void>
  onDelete?: (item: API.ChatItem) => void | Promise<void>
  onLike?: (item: API.ChatItem) => void
}) {
  const { list, onSend, onRetry, onDelete, onLike } = props

  return (
    <div className={styles['chat-message']}>
      {list.map((item, index) => {
        if (item.role === ChatRole.User) {
          const nextItem = list[index + 1]
          const status: Parameters<typeof ResearchLoading>[0]['status'] =
            nextItem?.loading ? 'processing' : 'success'
          return (
            <div className={styles['user-message--wrapper']} key={item.id}>
              <UserMessage item={item} />
              {item.deepResearch && nextItem?.loading ? (
                <ResearchLoading status={status} progress={nextItem.progress} />
              ) : null}
            </div>
          )
        }

        return (
          <AssistantMessage
            key={item.id}
            item={item}
            isEnd={list.length - 1 === index}
            onSend={onSend}
            onRetry={onRetry}
            onDelete={onDelete}
            onLike={onLike}
          />
        )
      })}
    </div>
  )
}
