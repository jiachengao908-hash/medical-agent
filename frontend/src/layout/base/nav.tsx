import * as api from '@/api'
import IconNewChat from '@/assets/layout/newchat.svg'
import StoreImage from '@/assets/layout/store.svg'
import IconVip from '@/assets/layout/vip.svg'
import { sessionActions, sessionState } from '@/store/session'
import { userActions, userState } from '@/store/user'
import { Avatar, Tooltip } from 'antd'
import { useEffect, useMemo } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { useSnapshot } from 'valtio'
import './nav.scss'

export function Nav() {
  const list = useMemo(
    () => [
      {
        key: '1',
        label: '新对话',
        icon: IconNewChat,
        href: '/',
      },
      {
        key: '2',
        label: '知识库',
        icon: StoreImage,
        href: '/repository',
      },
      // {
      //   key: '3',
      //   label: '设置',
      //   icon: IconSetting,
      // },
      // {
      //   key: '4',
      //   label: '',
      //   icon: IconQuestion,
      // },
      {
        key: '5',
        label: '服务',
        icon: IconVip,
        href: '/pricing',
      },
    ],
    [],
  )

  const navigate = useNavigate()
  const location = useLocation()
  const { username, token } = useSnapshot(userState)
  const { list: sessions } = useSnapshot(sessionState)
  const usernameLabel = username || '未登录'

  useEffect(() => {
    let ignore = false

    if (!token) {
      sessionActions.setList([])
      return
    }

    api.session
      .list()
      .then(({ data }) => {
        if (!ignore) {
          sessionActions.mergeList(data.sessions || [])
        }
      })
      .catch((error) => {
        console.error('加载历史会话失败', error)
      })

    return () => {
      ignore = true
    }
  }, [token])

  function logout() {
    window.dispatchEvent(new Event('medi-agent:cancel-all'))
    userActions.logout()
    sessionActions.setList([])
    navigate('/login', { replace: true })
  }

  return (
    <div className="base-layout-nav">
      <div className="base-layout-nav__primary">
        {list.map((item) => (
          <Link
            className="base-layout-nav__item"
            key={item.key}
            title={item.label}
            to={item.href ?? '#'}
          >
            <img src={item.icon} alt={item.label} />
            <span>{item.label}</span>
          </Link>
        ))}
      </div>

      <div className="base-layout-nav__history">
        <div className="base-layout-nav__history-title">历史会话</div>
        <div className="base-layout-nav__history-list scrollbar-style">
          {sessions.length ? (
            sessions.map((item) => {
              const href = `/chat/${item.session_id}`
              const active = location.pathname === href
              return (
                <Link
                  className={`base-layout-nav__session${
                    active ? ' is-active' : ''
                  }`}
                  key={item.session_id}
                  title={item.session_name}
                  to={href}
                >
                  <span className="base-layout-nav__session-name">
                    {item.session_name || '未命名会话'}
                  </span>
                  <span className="base-layout-nav__session-time">
                    {item.updated_at || item.created_at}
                  </span>
                </Link>
              )
            })
          ) : (
            <div className="base-layout-nav__history-empty">暂无历史会话</div>
          )}
        </div>
      </div>

      <Tooltip title="点击退出登录">
        <button
          className="base-layout-nav__user"
          onClick={logout}
          type="button"
        >
          <Avatar className="base-layout-nav__avatar">
            {usernameLabel.slice(0, 1).toUpperCase()}
          </Avatar>
          <span className="base-layout-nav__username" title={usernameLabel}>
            {usernameLabel}
          </span>
        </button>
      </Tooltip>
    </div>
  )
}
