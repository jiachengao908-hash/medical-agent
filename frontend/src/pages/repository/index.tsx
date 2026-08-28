import * as api from '@/api'
import IconDelete from '@/assets/repository/action/delete.svg'
import { userActions, userState } from '@/store/user'
import { PlusOutlined } from '@ant-design/icons'
import { useRequest } from 'ahooks'
import { Button, Modal, Radio, Space, Table, Tag } from 'antd'
import { ColumnsType } from 'antd/es/table'
import { TableRowSelection } from 'antd/es/table/interface'
import dayjs from 'dayjs'
import { useMemo, useRef, useState } from 'react'
import { useSnapshot } from 'valtio'
import { FileIcon } from './components/file-icon'
import { Status } from './components/status'
import RepositoryUpload, { RepositoryUploadRef } from './components/upload'
import styles from './index.module.scss'

type IRepository = API.Repository & {
  id: number
  $suffix: FileIcon
  method: string
  enable: boolean
  status: string
}

export default function Index() {
  const { canUploadCommonKnowledge } = useSnapshot(userState)

  useRequest(async () => {
    const { data } = await api.auth.me()
    userActions.setUsername(data.username)
    userActions.setCanUploadCommonKnowledge(
      data.can_upload_common_knowledge,
    )
  })

  const { data, refresh } = useRequest(async () => {
    const { data } = await api.repository.list()
    return data?.map(
      (item, index) =>
        ({
          ...item,
          $suffix: item.file_name.split('.').pop() as FileIcon,
          id: index + 1,
          method: '优化分块',
          enable: true,
          status: 'success',
        }) satisfies IRepository,
    )
  })

  const deleteFile = async (file: IRepository) => {
    const {
      data: { message = '删除成功' },
    } =
      (await api.repository.deleteFile({
        file_name: file.file_name,
        knowledge_scope: file.knowledge_scope,
      })) || {}
    // 提示成功
    window.$app.message.success(message)
    refresh()
  }

  const columns = useMemo<ColumnsType<IRepository>>(
    () => [
      {
        title: '名称',
        dataIndex: 'file_name',
        width: 200,
        render(value, row) {
          return (
            <div className={styles['repository-page__file-name']} title={value}>
              <FileIcon className={styles['icon']} suffix={row.$suffix} />
              {value}
            </div>
          )
        },
      },
      {
        title: '知识库类型',
        dataIndex: 'knowledge_scope',
        width: 110,
        render(value) {
          return value === 'common' ? (
            <Tag color="blue">通用</Tag>
          ) : (
            <Tag color="green">个人</Tag>
          )
        },
      },
      {
        title: '更新时间',
        dataIndex: 'updated_at',
        width: 200,
        render(value) {
          return dayjs(value).format('MM/DD/YYYY HH:mm:ss')
        },
      },
      {
        title: '分块方法',
        dataIndex: 'method',
        width: 100,
        render(value) {
          return value ?? '优化分块'
        },
      },
      {
        title: '状态',
        dataIndex: 'status',
        width: 100,
        render(value) {
          return <Status status={value} />
        },
      },
      {
        title: '操作',
        dataIndex: 'action',
        width: 100,
        render(_, row) {
          return (
            <Space>
              <Button
                color="default"
                variant="text"
                shape="circle"
                size="small"
                onClick={() => deleteFile(row)}
              >
                <img src={IconDelete} />
              </Button>
            </Space>
          )
        },
      },
    ],
    [],
  )
  const scroll = useMemo(() => {
    return {
      x: columns?.reduce((prev, current) => {
        return prev + parseInt(String(current.width ?? 0))
      }, 0),
    }
  }, [columns])

  const [selectedRowKeys, setSelectedRowKeys] = useState<React.Key[]>([])

  const onSelectChange = (newSelectedRowKeys: React.Key[]) => {
    setSelectedRowKeys(newSelectedRowKeys)
  }
  const rowSelection: TableRowSelection<IRepository> = {
    selectedRowKeys,
    onChange: onSelectChange,
  }

  /* 上传 */
  const [openUpload, setOpenUpload] = useState(false)
  const uploadRef = useRef<RepositoryUploadRef>(null)
  const [uploading, setUploading] = useState(false)
  const [uploadScope, setUploadScope] = useState<'personal' | 'common'>(
    'personal',
  )

  return (
    <div className={styles['repository-page']}>
      <div className={styles['repository-page__header']}>
        <div className={styles['title']}>医学知识库</div>
        <div className={styles['desc']}>
          上传指南、检查解读和药品资料后，再开始问诊对话。
        </div>
      </div>

      <div className={styles['repository-page__body']}>
        <div className={styles['header']}>
          {/* <Input
            placeholder="搜索你的文件"
            prefix={<img src={IconSearch} />}
            style={{ width: 210 }}
          /> */}

          <Button
            type="primary"
            onClick={() => {
              setUploadScope('personal')
              setOpenUpload(true)
            }}
          >
            <PlusOutlined />
            添加文件
          </Button>
        </div>

        <Table<IRepository>
          rowKey="id"
          columns={columns}
          dataSource={data}
          rowSelection={rowSelection}
          scroll={scroll}
          pagination={false}
        />
      </div>

      <Modal
        title="上传文件"
        open={openUpload}
        okText="确认上传"
        cancelText="取消"
        width={400}
        destroyOnHidden
        onCancel={() => {
          if (uploading) return
          setOpenUpload(false)
        }}
        onOk={async () => {
          setUploading(true)
          try {
            await uploadRef.current?.submit()
            setOpenUpload(false)
            refresh()
          } finally {
            setUploading(false)
          }
        }}
      >
        <div className={styles['repository-page__upload-scope']}>
          <Radio.Group
            value={uploadScope}
            onChange={(event) => setUploadScope(event.target.value)}
          >
            <Radio.Button value="personal">个人知识库</Radio.Button>
            {canUploadCommonKnowledge && (
              <Radio.Button value="common">通用知识库</Radio.Button>
            )}
          </Radio.Group>
        </div>
        <RepositoryUpload
          beforeUpload={() => false}
          isPublic={uploadScope === 'common'}
          ref={uploadRef}
        />
      </Modal>
    </div>
  )
}
