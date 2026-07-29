<template>
  <div class="shell">
    <header class="topbar">
      <div class="brand">
        <span class="brand-mark">I</span>
        <span>InterviewOS</span>
        <small>PREP WORKSPACE</small>
      </div>
      <div class="top-status">
        <span :class="['status-dot', healthClass]"></span>
        服务{{ health }}
      </div>
    </header>

    <main class="layout">
      <!-- 侧边栏 -->
      <aside class="sidebar">
        <div class="eyebrow">准备空间</div>
        <h1>把每一次回答，<em>练成优势。</em></h1>
        <p class="intro">
          基于你的简历和面试资料，进行结构化、可复盘的 AI 面试训练。
        </p>

        <section class="assets">
          <div class="section-heading">
            <span>资料</span>
            <span class="muted">PRIVATE</span>
          </div>

          <!-- 简历上传 -->
          <label class="asset-card upload-card">
            <input
              type="file"
              accept=".pdf,.doc,.docx,.txt,.md,.markdown"
              @change="uploadFile('resume', $event)"
            />
            <span class="asset-icon resume-icon">↗</span>
            <span class="asset-copy">
              <strong>个人简历</strong>
              <small>{{ resumeName }}</small>
            </span>
            <span class="asset-action">上传</span>
          </label>

          <!-- 参考资料上传 -->
          <label class="asset-card upload-card">
            <input
              type="file"
              accept=".pdf,.doc,.docx,.txt,.md,.markdown"
              @change="uploadFile('reference', $event)"
            />
            <span class="asset-icon ref-icon">⌁</span>
            <span class="asset-copy">
              <strong>参考资料</strong>
              <small>{{ referenceName }}</small>
            </span>
            <span class="asset-action">添加</span>
          </label>

          <p v-if="uploadState" class="upload-state">{{ uploadState }}</p>
        </section>

        <div class="sidebar-footer">
          <span class="secure-icon">✦</span>
          <span>
            <strong>本地私有空间</strong>
            <small>资料仅保存在当前部署环境</small>
          </span>
        </div>
      </aside>

      <!-- 主工作区 -->
      <section class="workspace">
        <div class="workspace-head">
          <div>
            <div class="eyebrow">LIVE SESSION</div>
            <h2>模拟面试</h2>
          </div>
          <button class="ghost-button" @click="clearSession">＋ 新建会话</button>
        </div>

        <!-- 消息列表 -->
        <div ref="chatBox" class="chat-stream">
          <div
            v-for="(item, index) in messages"
            :key="index"
            :class="['message-row', item.role]"
          >
            <div v-if="item.role === 'assistant'" class="avatar">I</div>
            <div
              :class="['bubble', { streaming: item.streaming }]"
            >
              {{ item.content }}
              <span v-if="item.streaming" class="cursor">▋</span>
            </div>
            <div v-if="item.role === 'user'" class="user-avatar">你</div>
          </div>
        </div>

        <!-- 输入框 -->
        <form class="composer" @submit.prevent="sendMessage">
          <textarea
            v-model="message"
            :disabled="busy"
            rows="2"
            placeholder="输入你的回答，或告诉我你想练习的方向…"
            @keydown.enter.exact.prevent="sendMessage"
          ></textarea>
          <button
            class="send-button"
            type="submit"
            :disabled="!canSend"
          >
            发送 <span>↗</span>
          </button>
        </form>

        <div class="composer-hint">
          <span>AI 会结合已上传资料进行分析</span>
          <span>Enter 发送 · Shift + Enter 换行</span>
        </div>
      </section>
    </main>
  </div>
</template>

<script setup>
import { computed, nextTick, onMounted, ref } from 'vue'
import axios from 'axios'

// ==================== 配置 ====================
const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || '/api'
const api = axios.create({ baseURL: API_BASE_URL })

// ==================== 状态管理 ====================
const message = ref('')
const messages = ref([])
const sessionId = ref(localStorage.getItem('interview_session_id') || '')
const resumeName = ref('尚未上传')
const referenceName = ref('系统资料库')
const health = ref('检查中')
const busy = ref(false)
const uploadState = ref('')
const chatBox = ref(null)

// ==================== 计算属性 ====================
const canSend = computed(() => message.value.trim() && !busy.value)

const healthClass = computed(() => {
  return health.value === '在线' ? 'online' : 'offline'
})

// ==================== 工具函数 ====================
function scrollToBottom() {
  nextTick(() => {
    if (chatBox.value) {
      chatBox.value.scrollTop = chatBox.value.scrollHeight
    }
  })
}

// ==================== API 调用 ====================
async function checkHealth() {
  try {
    const { data } = await api.get('/health')
    health.value = data.database === 'ok' ? '在线' : '降级'
  } catch {
    health.value = '离线'
  }
}

async function uploadFile(type, event) {
  const file = event.target.files?.[0]
  if (!file) return

  const form = new FormData()
  form.append('file', file)
  uploadState.value = `正在上传 ${file.name}…`

  try {
    const { data } = await api.post(`/upload/${type}`, form)

    if (type === 'resume') {
      resumeName.value = data.filename
    } else {
      referenceName.value = data.filename
    }

    uploadState.value = `${data.filename} 已完成索引（${data.indexed_chunks} 个片段）`
  } catch (error) {
    uploadState.value = error.response?.data?.detail || '上传失败，请检查后端服务'
  } finally {
    event.target.value = ''
  }
}

async function sendMessage() {
  if (!canSend.value) return

  const text = message.value.trim()
  message.value = ''

  // 添加用户消息和 AI 占位消息
  messages.value.push({ role: 'user', content: text })
  messages.value.push({ role: 'assistant', content: '', streaming: true })

  busy.value = true
  scrollToBottom()

  try {
    const response = await fetch(`${API_BASE_URL}/chat/stream`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        message: text,
        session_id: sessionId.value || null,
        use_rag: true,
      }),
    })

    if (!response.ok) {
      throw new Error('请求失败')
    }

    // 处理流式响应
    const reader = response.body.getReader()
    const decoder = new TextDecoder()
    let buffer = ''

    while (true) {
      const { value, done } = await reader.read()
      if (done) break

      buffer += decoder.decode(value, { stream: true })
      const events = buffer.split('\n\n')
      buffer = events.pop()

      for (const event of events) {
        const dataLine = event.split('\n').find(line => line.startsWith('data: '))
        if (!dataLine) continue

        const data = JSON.parse(dataLine.slice(6))

        // 保存 session ID
        if (data.session_id) {
          sessionId.value = data.session_id
          localStorage.setItem('interview_session_id', data.session_id)
        }

        // 追加流式内容
        if (data.delta) {
          const lastMessage = messages.value[messages.value.length - 1]
          lastMessage.content += data.delta
        }

        scrollToBottom()
      }
    }
  } catch (error) {
    const lastMessage = messages.value[messages.value.length - 1]
    lastMessage.content = '暂时无法连接面试服务，请确认后端已启动。'
  } finally {
    const lastMessage = messages.value[messages.value.length - 1]
    if (lastMessage) {
      lastMessage.streaming = false
    }
    busy.value = false
  }
}

async function clearSession() {
  if (sessionId.value) {
    await api.delete(`/chat/${sessionId.value}`).catch(() => {})
  }

  sessionId.value = ''
  localStorage.removeItem('interview_session_id')
  messages.value = []
}

// ==================== 生命周期 ====================
onMounted(() => {
  checkHealth()
  messages.value.push({
    role: 'assistant',
    content: '你好，我是 InterviewOS。上传简历后，我会围绕你的经历进行更有针对性的面试训练。'
  })
})
</script>