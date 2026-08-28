import { transportToChatEnter } from '@/pages/chat/shared'
import { sessionActions } from '@/store/session'
import { setPageTransport } from '@/utils'
import dayjs from 'dayjs'
import { useNavigate } from 'react-router-dom'
import * as api from '@/api'

export default function useSendMessage() {
  const navigate = useNavigate()

  return async (
    message: string,
    attachments: string[] = [],
    medicalContext?: API.MedicalContext,
  ) => {
    const res = await api.session.create()
    const data = res.data

    sessionActions.upsert({
      session_id: data.session_id,
      session_name: message,
      created_at: dayjs().format('YYYY-MM-DD HH:mm:ss'),
      updated_at: dayjs().format('YYYY-MM-DD HH:mm:ss'),
    })
    setPageTransport(transportToChatEnter, {
      data: {
        message,
        attachments,
        medicalContext,
      },
    })
    navigate(`/chat/${data.session_id}`)
  }
}
