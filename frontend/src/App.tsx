import { useCallback, useEffect, useMemo, useState } from 'react'
import {
  ApiOutlined,
  CheckCircleFilled,
  CloseCircleFilled,
  CloudServerOutlined,
  DownloadOutlined,
  HistoryOutlined,
  PauseCircleOutlined,
  PlayCircleFilled,
  PlusOutlined,
  RobotOutlined,
  SaveOutlined,
  SettingOutlined,
  StopOutlined,
} from '@ant-design/icons'
import {
  Alert,
  App as AntApp,
  Badge,
  Button,
  Card,
  Col,
  Drawer,
  Empty,
  Flex,
  Form,
  Input,
  InputNumber,
  Layout,
  List,
  Row,
  Segmented,
  Select,
  Slider,
  Space,
  Spin,
  Switch,
  Tag,
  Typography,
} from 'antd'
import dayjs from 'dayjs'
import { api } from './api'
import type { Settings, Task, TaskStatus } from './types'

const { Sider, Content } = Layout
const { Text, Title, Paragraph } = Typography
const terminalStatuses: TaskStatus[] = ['completed', 'failed', 'cancelled']
const statusMeta: Record<TaskStatus, { label: string; color: string }> = {
  queued: { label: '排队中', color: 'default' },
  running: { label: '运行中', color: 'processing' },
  paused: { label: '已暂停', color: 'warning' },
  waiting_for_input: { label: '等待输入', color: 'gold' },
  stopping: { label: '正在停止', color: 'orange' },
  completed: { label: '已完成', color: 'success' },
  failed: { label: '失败', color: 'error' },
  cancelled: { label: '已取消', color: 'default' },
}

function App() {
  const { message } = AntApp.useApp()
  const [tasks, setTasks] = useState<Task[]>([])
  const [activeId, setActiveId] = useState<string>()
  const [prompt, setPrompt] = useState('')
  const [answer, setAnswer] = useState('')
  const [loading, setLoading] = useState(true)
  const [submitting, setSubmitting] = useState(false)
  const [settingsOpen, setSettingsOpen] = useState(false)
  const [settings, setSettings] = useState<Settings>()
  const [providers, setProviders] = useState<Record<string, string[]>>({})
  const [form] = Form.useForm<Settings>()

  const activeTask = useMemo(() => tasks.find((task) => task.id === activeId), [activeId, tasks])
  const refresh = useCallback(async () => {
    const data = await api.tasks()
    setTasks(data)
    setActiveId((current) => current ?? data[0]?.id)
  }, [])

  useEffect(() => {
    Promise.all([refresh(), api.settings(), api.providers()])
      .then(([, saved, providerData]) => {
        setSettings(saved)
        setProviders(providerData)
        form.setFieldsValue(saved)
      })
      .catch((error: Error) => message.error(error.message))
      .finally(() => setLoading(false))
  }, [form, message, refresh])

  useEffect(() => {
    if (!tasks.some((task) => !terminalStatuses.includes(task.status))) return
    const timer = window.setInterval(() => refresh().catch(() => undefined), 1200)
    return () => window.clearInterval(timer)
  }, [refresh, tasks])

  const createTask = async () => {
    if (!prompt.trim()) return
    setSubmitting(true)
    try {
      const task = await api.createTask(prompt)
      setTasks((items) => [task, ...items])
      setActiveId(task.id)
      setPrompt('')
    } catch (error) {
      message.error((error as Error).message)
    } finally {
      setSubmitting(false)
    }
  }

  const runAction = async (action: 'pause' | 'resume' | 'stop') => {
    if (!activeTask) return
    try {
      const updated = await api.action(activeTask.id, action)
      setTasks((items) => items.map((item) => (item.id === updated.id ? updated : item)))
    } catch (error) {
      message.error((error as Error).message)
    }
  }

  const submitAnswer = async () => {
    if (!activeTask || !answer.trim()) return
    const updated = await api.answer(activeTask.id, answer)
    setTasks((items) => items.map((item) => (item.id === updated.id ? updated : item)))
    setAnswer('')
  }

  const saveSettings = async () => {
    try {
      const value = await form.validateFields()
      const saved = await api.saveSettings(value)
      setSettings(saved)
      setSettingsOpen(false)
      message.success('设置已保存')
    } catch (error) {
      if (error instanceof Error) message.error(error.message)
    }
  }

  return (
    <Layout className="app-shell">
      <Sider width={300} className="sidebar" breakpoint="lg" collapsedWidth={0}>
        <div className="brand"><div className="brand-mark"><RobotOutlined /></div><div><Text strong>Browser Use</Text><small>AI 浏览器工作台</small></div></div>
        <Button type="primary" block size="large" icon={<PlusOutlined />} onClick={() => setActiveId(undefined)}>新建任务</Button>
        <div className="section-label"><span>最近任务</span><Badge count={tasks.length} showZero color="#2d3150" /></div>
        <List
          className="task-list"
          dataSource={tasks}
          locale={{ emptyText: <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="暂无任务" /> }}
          renderItem={(task) => (
            <List.Item className={task.id === activeId ? 'task-item active' : 'task-item'} onClick={() => setActiveId(task.id)}>
              <div className="task-item-content"><Flex justify="space-between" gap={8}><Text ellipsis>{task.task}</Text><Badge status={statusMeta[task.status].color as never} /></Flex><small>{dayjs(task.updated_at).format('MM-DD HH:mm')} · {statusMeta[task.status].label}</small></div>
            </List.Item>
          )}
        />
        <Button className="settings-button" type="text" icon={<SettingOutlined />} onClick={() => setSettingsOpen(true)}>运行设置</Button>
      </Sider>
      <Content className="main-content">
        <header className="topbar"><div><Text type="secondary">AUTONOMOUS BROWSER AGENT</Text><Title level={3}>{activeTask ? '任务执行详情' : '创建自动化任务'}</Title></div><Space><Tag icon={<ApiOutlined />} color="purple">FastAPI</Tag><Button icon={<SettingOutlined />} onClick={() => setSettingsOpen(true)}>设置</Button></Space></header>
        {loading ? <div className="center"><Spin size="large" /></div> : activeTask ? (
          <TaskDetail task={activeTask} answer={answer} setAnswer={setAnswer} onAnswer={submitAnswer} onAction={runAction} />
        ) : (
          <NewTask value={prompt} setValue={setPrompt} onSubmit={createTask} loading={submitting} settings={settings} />
        )}
      </Content>
      <SettingsDrawer open={settingsOpen} onClose={() => setSettingsOpen(false)} onSave={saveSettings} form={form} providers={providers} />
    </Layout>
  )
}

function NewTask({ value, setValue, onSubmit, loading, settings }: { value: string; setValue: (value: string) => void; onSubmit: () => void; loading: boolean; settings?: Settings }) {
  return <div className="new-task"><div className="hero-orb"><RobotOutlined /></div><Title>今天想让浏览器完成什么？</Title><Paragraph type="secondary">描述目标，Agent 会自主拆解步骤、操作网页并反馈执行结果。</Paragraph><Card className="prompt-card"><Input.TextArea value={value} onChange={(event) => setValue(event.target.value)} onPressEnter={(event) => { if (!event.shiftKey) { event.preventDefault(); onSubmit() } }} autoSize={{ minRows: 5, maxRows: 10 }} placeholder="例如：访问指定网站，收集近一周的产品更新并整理成摘要……" /><Flex justify="space-between" align="center"><Space><Tag icon={<CloudServerOutlined />}>{settings?.agent.llm.provider ?? 'openai'}</Tag><Tag>{settings?.agent.llm.model_name ?? 'gpt-4o'}</Tag></Space><Button type="primary" size="large" loading={loading} icon={<PlayCircleFilled />} onClick={onSubmit}>开始执行</Button></Flex></Card><Row gutter={16} className="feature-row"><Col xs={24} md={8}><Card size="small"><RobotOutlined /> 自主规划与执行</Card></Col><Col xs={24} md={8}><Card size="small"><HistoryOutlined /> 实时步骤记录</Card></Col><Col xs={24} md={8}><Card size="small"><CloudServerOutlined /> 多模型灵活切换</Card></Col></Row></div>
}

function TaskDetail({ task, answer, setAnswer, onAnswer, onAction }: { task: Task; answer: string; setAnswer: (value: string) => void; onAnswer: () => void; onAction: (action: 'pause' | 'resume' | 'stop') => void }) {
  const meta = statusMeta[task.status]
  const canControl = !terminalStatuses.includes(task.status) && task.status !== 'stopping'
  return <div className="task-detail"><Card className="task-header-card"><Flex justify="space-between" align="flex-start" gap={20} wrap><div><Space><Tag color={meta.color}>{meta.label}</Tag><Text type="secondary">#{task.id.slice(0, 8)}</Text></Space><Title level={4}>{task.task}</Title><Text type="secondary">创建于 {dayjs(task.created_at).format('YYYY-MM-DD HH:mm:ss')}</Text></div><Space>{task.status === 'paused' ? <Button icon={<PlayCircleFilled />} onClick={() => onAction('resume')}>继续</Button> : <Button disabled={!canControl} icon={<PauseCircleOutlined />} onClick={() => onAction('pause')}>暂停</Button>}<Button danger disabled={!canControl} icon={<StopOutlined />} onClick={() => onAction('stop')}>停止</Button></Space></Flex></Card>
    {task.error && <Alert showIcon type="error" message="任务执行失败" description={task.error} />}
    {task.status === 'waiting_for_input' && <Alert showIcon type="warning" message="Agent 需要你的协助" description={<Space.Compact block><Input value={answer} onChange={(event) => setAnswer(event.target.value)} onPressEnter={onAnswer} placeholder="输入补充信息或确认操作" /><Button type="primary" onClick={onAnswer}>提交</Button></Space.Compact>} />}
    <Row gutter={20}><Col xs={24} xl={14}><Card title="执行时间线" className="timeline-card"><div className="message-list">{task.messages.map((item, index) => <div key={`${item.created_at}-${index}`} className={`message ${item.role}`}><div className="message-icon">{item.role === 'user' ? <PlayCircleFilled /> : item.step ? <Badge count={item.step} color="#7c6cff" /> : <RobotOutlined />}</div><div><Flex gap={8} align="center"><Text strong>{item.role === 'user' ? '你' : 'Agent'}</Text><Text type="secondary">{dayjs(item.created_at).format('HH:mm:ss')}</Text></Flex><pre>{item.content}</pre></div></div>)}</div></Card></Col><Col xs={24} xl={10}><Card title="浏览器画面" className="browser-card">{task.screenshot ? <img src={`data:image/jpeg;base64,${task.screenshot}`} alt="当前浏览器画面" /> : <Empty description={task.status === 'queued' ? '等待任务启动' : '等待浏览器画面'} />}</Card><Card title="结果与产物" className="result-card">{task.result ? <Paragraph>{task.result}</Paragraph> : <Text type="secondary">任务完成后将在这里展示结果。</Text>}<div className="artifact-actions">{task.history_url && <Button href={task.history_url} icon={<DownloadOutlined />}>执行历史</Button>}{task.gif_url && <Button href={task.gif_url} icon={<DownloadOutlined />}>运行录屏</Button>}{task.status === 'completed' && <Tag icon={<CheckCircleFilled />} color="success">执行完成</Tag>}{task.status === 'failed' && <Tag icon={<CloseCircleFilled />} color="error">执行失败</Tag>}</div></Card></Col></Row>
  </div>
}

function SettingsDrawer({ open, onClose, onSave, form, providers }: { open: boolean; onClose: () => void; onSave: () => void; form: ReturnType<typeof Form.useForm<Settings>>[0]; providers: Record<string, string[]> }) {
  const provider = Form.useWatch(['agent', 'llm', 'provider'], form)
  return <Drawer title="运行设置" width={560} open={open} onClose={onClose} extra={<Button type="primary" icon={<SaveOutlined />} onClick={onSave}>保存</Button>}><Form form={form} layout="vertical" requiredMark="optional"><Title level={5}>模型配置</Title><Row gutter={12}><Col span={12}><Form.Item label="服务商" name={['agent', 'llm', 'provider']}><Select options={Object.keys(providers).map((value) => ({ value, label: value }))} /></Form.Item></Col><Col span={12}><Form.Item label="模型" name={['agent', 'llm', 'model_name']}><Select showSearch options={(providers[provider] ?? []).map((value) => ({ value, label: value }))} /></Form.Item></Col></Row><Form.Item label="Temperature" name={['agent', 'llm', 'temperature']}><Slider min={0} max={2} step={0.1} /></Form.Item><Row gutter={12}><Col span={12}><Form.Item label="视觉能力" name={['agent', 'llm', 'use_vision']} valuePropName="checked"><Switch /></Form.Item></Col><Col span={12}><Form.Item label="最大步骤" name={['agent', 'max_steps']}><InputNumber min={1} max={1000} style={{ width: '100%' }} /></Form.Item></Col></Row><Form.Item label="API Base URL" name={['agent', 'llm', 'base_url']}><Input placeholder="留空则使用环境变量" /></Form.Item><Form.Item label="API Key（仅本次进程使用，不写入配置文件）" name={['agent', 'llm', 'api_key']}><Input.Password /></Form.Item><Title level={5}>浏览器配置</Title><Row gutter={12}><Col span={12}><Form.Item label="无头模式" name={['browser', 'headless']} valuePropName="checked"><Switch /></Form.Item></Col><Col span={12}><Form.Item label="使用本机浏览器" name={['browser', 'use_own_browser']} valuePropName="checked"><Switch /></Form.Item></Col></Row><Row gutter={12}><Col span={12}><Form.Item label="窗口宽度" name={['browser', 'window_width']}><InputNumber min={320} style={{ width: '100%' }} /></Form.Item></Col><Col span={12}><Form.Item label="窗口高度" name={['browser', 'window_height']}><InputNumber min={240} style={{ width: '100%' }} /></Form.Item></Col></Row><Form.Item label="CDP URL" name={['browser', 'cdp_url']}><Input placeholder="例如 http://localhost:9222" /></Form.Item><Form.Item label="历史文件目录" name={['browser', 'history_path']}><Input /></Form.Item><Form.Item label="下载目录" name={['browser', 'download_path']}><Input /></Form.Item></Form></Drawer>
}

export default function AppWithContext() { return <AntApp><App /></AntApp> }

