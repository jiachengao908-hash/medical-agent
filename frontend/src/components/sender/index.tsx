import * as api from '@/api'
import IconFile from '@/assets/component/file.svg'
import IconSend from '@/components/icons/IconSend'
import { sessionActions, sessionState } from '@/store/session'
import {
  GlobalOutlined,
  LoadingOutlined,
  ReadOutlined,
  StopOutlined,
} from '@ant-design/icons'
import {
  Button,
  Collapse,
  Input,
  Select,
  Space,
  Upload,
  UploadFile,
} from 'antd'
import classNames from 'classnames'
import { PropsWithChildren, useMemo, useState } from 'react'
import { useSnapshot } from 'valtio'
import './index.scss'

const IconFile2 = (
  <svg
    className="com-sender__file-icon"
    xmlns="http://www.w3.org/2000/svg"
    width="24"
    height="24"
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    strokeWidth="2"
    strokeLinecap="round"
    strokeLinejoin="round"
    aria-hidden="true"
  >
    <path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z"></path>
    <path d="M14 2v4a2 2 0 0 0 2 2h4"></path>
    <path d="M10 9H8"></path>
    <path d="M16 13H8"></path>
    <path d="M16 17H8"></path>
  </svg>
)

export default function ComSender(
  props: PropsWithChildren<{
    className?: string
    loading?: boolean
    stoppable?: boolean
    onSend?: (
      value: string,
      files: string[],
      medicalContext?: API.MedicalContext,
    ) => void | Promise<void>
    onStop?: () => void | Promise<void>
  }>,
) {
  const { className, onSend, onStop, loading, stoppable, ...rest } = props
  const [value, setValue] = useState('')
  const [fileList, setFileList] = useState<
    (UploadFile & {
      loading?: boolean
    })[]
  >([])
  const [medicalContext, setMedicalContext] = useState<API.MedicalContext>({})

  const uploading = useMemo(() => {
    return fileList.some((file) => file.loading)
  }, [fileList])

  const session = useSnapshot(sessionState)

  const handleClickUpload = () => {
    if (session.useDeep) {
      window.$app.message.warning('深度问诊模式下不能上传附件')
      return
    }
  }

  async function send() {
    if (uploading) {
      window.$app.message.info('正在上传中，请耐心等待')
      return
    }
    if (loading) return
    if (!value) return
    const normalizedMedicalContext = Object.fromEntries(
      Object.entries(medicalContext).filter(
        ([, v]) => v !== undefined && v !== '',
      ),
    ) as API.MedicalContext

    const sentValue = value
    const sentFiles = [...fileList]
    setValue('')
    setFileList([])

    try {
      await onSend?.(
        sentValue,
        sentFiles.filter((item) => item.url).map((item) => item.url!),
        Object.keys(normalizedMedicalContext).length
          ? normalizedMedicalContext
          : undefined,
      )
    } catch (error) {
      setValue((current) => current || sentValue)
      setFileList((current) => (current.length ? current : sentFiles))
      throw error
    }
  }

  async function upload(
    file: UploadFile &
      File & {
        loading?: boolean
      },
  ) {
    if (fileList.length >= 10) {
      window.$app.message.error('最多只能上传 10 个附件')
      return
    }

    file.loading = true

    if (file.type?.startsWith('image/')) {
      file.preview = URL.createObjectURL(file)
    }

    setFileList((prev) => [...prev, file])

    try {
      const { data } = await api.session.upload({ files: file })
      file.url = data.url

      window.$app.message.success(`${file.name} 上传成功`)
    } catch {
      window.$app.message.error(`${file.name} 上传失败`)
    } finally {
      file.loading = false
      setFileList((prev) => [...prev])
    }
  }

  return (
    <div className={classNames('com-sender', className)} {...rest}>
      {fileList.length ? (
        <div className="com-sender__files">
          {fileList.map((file) => (
            <div key={file.uid} className="com-sender__file">
              {file.type?.startsWith('image/') ? (
                <img className="com-sender__file-image" src={file.preview} />
              ) : (
                <>
                  {IconFile2}
                  <div className="com-sender__file-name" title={file.name}>
                    {file.name}
                  </div>
                </>
              )}
            </div>
          ))}
        </div>
      ) : null}

      <div className="com-sender__main">
        <Input.TextArea
          value={value}
          onChange={(e) => setValue(e.target.value)}
          placeholder="请输入症状、持续时间、既往史等信息（Enter 发送，Shift+Enter 换行）"
          autoSize={{ minRows: 2 }}
          autoFocus
          onPressEnter={(e) => {
            if (!e.shiftKey) {
              e.preventDefault()
              send()
            }
          }}
        />
        <Collapse
          ghost
          size="small"
          className="com-sender__medical"
          items={[
            {
              key: 'medical-context',
              label: '补充问诊信息（可选）',
              children: (
                <div className="com-sender__medical-grid">
                  <Input
                    placeholder="年龄，如 32"
                    value={medicalContext.age}
                    onChange={(e) =>
                      setMedicalContext((prev) => ({
                        ...prev,
                        age: e.target.value
                          ? Number(e.target.value)
                          : undefined,
                      }))
                    }
                  />
                  <Select
                    allowClear
                    placeholder="性别"
                    value={medicalContext.gender}
                    options={[
                      { label: '男', value: '男' },
                      { label: '女', value: '女' },
                      { label: '其他', value: '其他' },
                    ]}
                    onChange={(value) =>
                      setMedicalContext((prev) => ({ ...prev, gender: value }))
                    }
                  />
                  <Input
                    placeholder="病程，如 3 天"
                    value={medicalContext.duration}
                    onChange={(e) =>
                      setMedicalContext((prev) => ({
                        ...prev,
                        duration: e.target.value,
                      }))
                    }
                  />
                  <Input
                    placeholder="体温，如 38.4C"
                    value={medicalContext.temperature}
                    onChange={(e) =>
                      setMedicalContext((prev) => ({
                        ...prev,
                        temperature: e.target.value,
                      }))
                    }
                  />
                  <Input
                    placeholder="既往史，如 高血压/糖尿病"
                    value={medicalContext.history}
                    onChange={(e) =>
                      setMedicalContext((prev) => ({
                        ...prev,
                        history: e.target.value,
                      }))
                    }
                  />
                  <Input
                    placeholder="过敏史，如 青霉素过敏"
                    value={medicalContext.allergies}
                    onChange={(e) =>
                      setMedicalContext((prev) => ({
                        ...prev,
                        allergies: e.target.value,
                      }))
                    }
                  />
                  <Input
                    placeholder="当前用药，如 布洛芬"
                    value={medicalContext.medications}
                    onChange={(e) =>
                      setMedicalContext((prev) => ({
                        ...prev,
                        medications: e.target.value,
                      }))
                    }
                  />
                </div>
              ),
            },
          ]}
        />

        <div className="com-sender__actions">
          <Space className="com-sender__actions-left" size={12}>
            {
              <Upload
                accept=".docx, .pdf, application/vnd.openxmlformats-officedocument.wordprocessingml.document, application/pdf"
                disabled={session.useDeep}
                showUploadList={false}
                beforeUpload={(file) => {
                  upload(file)
                  return false
                }}
              >
                <Button
                  variant="text"
                  color="default"
                  onClick={handleClickUpload}
                >
                  {uploading ? <LoadingOutlined /> : <img src={IconFile} />}
                  附件
                </Button>
              </Upload>
            }

            <Button
              color={session.useDeep ? 'primary' : 'default'}
              variant={session.useDeep ? 'filled' : 'outlined'}
              icon={<ReadOutlined />}
              onClick={() => sessionActions.setUseDeep(!session.useDeep)}
            >
              深度问诊
            </Button>

            <Button
              color={session.useWeb ? 'primary' : 'default'}
              variant={session.useWeb ? 'filled' : 'outlined'}
              icon={<GlobalOutlined />}
            >
              联网检索
            </Button>
          </Space>

          <Space className="com-sender__actions-right" size={12}>
            {loading && stoppable ? (
              <Button
                className="btn-stop"
                danger
                variant="filled"
                onClick={onStop}
                icon={<StopOutlined />}
                title="停止生成"
                aria-label="停止生成"
              >
                停止
              </Button>
            ) : (
              <Button
                className="btn-send"
                color="primary"
                variant="filled"
                onClick={send}
                loading={loading}
                disabled={loading || (!value && !fileList.length)}
                icon={<IconSend />}
                title="发送"
                aria-label="发送"
              />
            )}
          </Space>
        </div>
      </div>

      {/* <div className="com-sender__footer">
        <Space></Space>
      </div> */}
    </div>
  )
}
