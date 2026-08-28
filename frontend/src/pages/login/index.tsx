import * as api from '@/api'
import { userActions } from '@/store/user'
import { Button, Card, Form, Input, Tabs, Typography } from 'antd'
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import './index.scss'

const { Title, Text } = Typography

type AuthForm = {
  username: string
  password: string
}

export default function Login() {
  const navigate = useNavigate()
  const [activeKey, setActiveKey] = useState('login')

  async function handleLogin(values: AuthForm) {
    const res = await api.auth.login(values)
    userActions.setToken(res.data.access_token)
    userActions.setUsername(res.data.username || values.username)
    userActions.setCanUploadCommonKnowledge(
      res.data.can_upload_common_knowledge,
    )
    window.$app.message.success('登录成功')
    navigate('/', { replace: true })
  }

  async function handleRegister(values: AuthForm) {
    await api.auth.register(values)
    window.$app.message.success('注册成功，请登录')
    setActiveKey('login')
  }

  function renderForm(type: 'login' | 'register') {
    return (
      <Form<AuthForm>
        layout="vertical"
        requiredMark={false}
        onFinish={type === 'login' ? handleLogin : handleRegister}
      >
        <Form.Item
          label="用户名"
          name="username"
          rules={[{ required: true, message: '请输入用户名' }]}
        >
          <Input autoComplete="username" placeholder="请输入用户名" />
        </Form.Item>

        <Form.Item
          label="密码"
          name="password"
          rules={[{ required: true, message: '请输入密码' }]}
        >
          <Input.Password
            autoComplete={type === 'login' ? 'current-password' : 'new-password'}
            placeholder="请输入密码"
          />
        </Form.Item>

        <Button block htmlType="submit" type="primary">
          {type === 'login' ? '登录' : '注册'}
        </Button>
      </Form>
    )
  }

  return (
    <div className="login-page">
      <Card className="login-page__card">
        <div className="login-page__header">
          <Title level={3}>{import.meta.env.VITE_TITLE}</Title>
          <Text type="secondary">请登录后使用医疗问诊助手</Text>
        </div>
        <Tabs
          activeKey={activeKey}
          centered
          items={[
            {
              key: 'login',
              label: '登录',
              children: renderForm('login'),
            },
            {
              key: 'register',
              label: '注册',
              children: renderForm('register'),
            },
          ]}
          onChange={setActiveKey}
        />
      </Card>
    </div>
  )
}
