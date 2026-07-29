# 面试Agent应用 - 完整文档

## 项目概述

面试Agent应用是一个基于AI技术的智能面试准备助手，旨在帮助用户准备各类面试。通过自然语言处理和对话系统，提供专业的面试指导、问题分析和实时反馈。

## 核心功能

### 🤖 AI智能面试助手
- **多模态对话**：支持自然语言交流
- **智能响应生成**：基于Ollama框架的AI模型
- **实时流式输出**：分段显示AI回复

### 📊 数据分析工具
- **面试数据分析**：收集和分析面试相关数据
- **事件跟踪**：记录面试准备过程中的关键事件
- **性能监控**：监控系统性能和用户行为

### 🔍 信息搜索工具
- **面试信息搜索**：查找面试问题、话题和最佳实践
- **文件处理工具**：读取面试相关文件和资料
- **文本处理工具**：面试文本评分、摘要和关键词提取

### ⚙️ 配置管理系统
- **灵活配置**：支持OpenAI和Ollama模型提供商
- **环境变量配置**：通过.env文件管理配置
- **动态保存**：实时保存配置到环境文件

## 快速入门

### 系统要求
- Python 3.10+
- pip
- Node.js 18+ 与 npm（仅前端开发需要）
- Ollama（使用 Ollama 模型时需要）

### 安装步骤

1. **克隆项目**
   ```bash
   git clone git@github.com:moqi-y/Interview-Agent.git
   cd interview-agent
   ```

2. **安装依赖**
   ```bash
   pip install -r requirements.txt
   ```

3. **设置环境变量**
   ```bash
   # 复制配置模板后按需修改
   copy .env.example .env
   MODEL_PROVIDER=ollama
   AI_MODEL=qwen3:0.6b
   OLLAMA_BASE_URL=http://192.168.1.59:11434
   OPENAI_API_KEY=your_api_key  # 可选
   ```

4. **运行应用**
   ```bash
   # 命令行（CLI）演示
   python app.py

   # 企业级 Web 服务（FastAPI + RAG）
   python -m api.main
   # 或： uvicorn api.main:app --host 0.0.0.0 --port 8000
   ```
   启动后访问 http://localhost:8000/docs 查看交互式接口文档。

5. **启动前端（可选）**
   ```bash
   cd frontend
   npm install
   npm run dev
   ```
   前端默认访问 http://localhost:5173。

## Web 服务（FastAPI + RAG）

应用以 RAG（检索增强生成）为核心，提供企业级面试准备服务：

当前版本按单租户、单机生产部署设计：用户简历属于本机私有资料，系统公共参考资料由管理员预置在 `data/reference/`，不提供登录与权限系统。会话、消息和分析事件使用 SQLAlchemy 持久化，默认 SQLite；后续可通过 `DATABASE_URL` 切换到 MySQL。

- **启动时**自动读取 `data/reference/` 下的参考资料（PDF / Word / TXT / MD），
  切分并存入 Chroma 向量库。
- **上传简历**后，先清除向量库中遗留的简历内容，再索引这份新简历，
  保证向量库中始终只有最新简历。
- **上传文件**仅允许 PDF、Word、TXT、Markdown，默认限制为 10 MB，并使用安全文件名和原子写入。
- **对话**时，根据用户问题从向量库检索简历与参考资料，
  代理基于这些内容进行有针对性的提问与评估。
- **会话数据**使用 SQLite 持久化，应用重启后可根据 `session_id` 恢复历史消息。

### 目录约定

| 目录 | 用途 |
|------|------|
| `data/resume/` | 用户上传的简历 |
| `data/reference/` | 面试参考资料 |
| `data/vectorstore/` | Chroma 向量库持久化目录 |
| `data/interview_agent.db` | SQLite 结构化数据（会话、消息、分析事件） |
| `frontend/` | Vue 3 前端工作台 |

### 接口一览

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/upload/resume` | 上传简历（form-data 字段 `file`），重建简历向量 |
| POST | `/upload/reference` | 上传参考资料（form-data 字段 `file`），增量索引 |
| POST | `/chat` | 面试对话（一次性返回 JSON），基于 RAG 检索简历与参考资料 |
| POST | `/chat/stream` | 面试对话（SSE 流式返回），逐段推送回复 |
| DELETE | `/chat/{session_id}` | 清除指定会话 |
| GET | `/stats` | 向量库中简历 / 参考资料片段统计 |
| GET | `/health` | 健康检查 |

健康检查会同时验证结构化数据库连接；数据库不可用时返回 `database=unavailable`。

### 调用示例

```bash
# 上传简历
curl -F "file=@my_resume.pdf" http://localhost:8000/upload/resume

# 上传参考资料
curl -F "file=@interview_guide.md" http://localhost:8000/upload/reference

# 发起面试对话（一次性返回）
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "我在准备一场技术面试，请根据我的简历向我提问"}'

# 发起面试对话（流式返回，SSE）
curl -N -X POST http://localhost:8000/chat/stream \
  -H "Content-Type: application/json" \
  -d '{"message": "我在准备一场技术面试，请根据我的简历向我提问"}'
```

`/chat` 响应包含 `session_id`（多轮对话时回传以保持上下文）、`response`、
`used_context` 与命中的 `sources`（资料来源文件）。

`/chat/stream` 以 `text/event-stream`（SSE）逐段推送，事件序列为：

```
event: meta
data: {"session_id": "...", "used_context": true, "sources": ["resume.pdf"]}

data: {"delta": "准备"}
data: {"delta": "技术面试"}
...
event: done
data: {"session_id": "..."}
```

前端可用浏览器 `EventSource`，或在带 `session_id` 的请求中实现多轮流式对话。
`curl` 需加 `-N` 关闭缓冲才能看到实时输出。

### RAG 相关配置（.env）

```bash
RESUME_DIR=data/resume
REFERENCE_DIR=data/reference
VECTORSTORE_DIR=data/vectorstore
VECTOR_COLLECTION=interview_rag
RAG_CHUNK_SIZE=800
RAG_CHUNK_OVERLAP=120
RAG_TOP_K=4
OLLAMA_EMBED_MODEL=nomic-embed-text   # 嵌入模型，需在 Ollama 中已拉取
DATABASE_URL=sqlite:///data/interview_agent.db
MAX_UPLOAD_SIZE=10485760
MAX_SESSIONS=1000
CORS_ORIGINS=http://localhost:5173
API_HOST=0.0.0.0
API_PORT=8000
```

## 前端 Web 界面

前端位于 `frontend/`，技术栈为 Vue 3（`<script setup>`）+ JavaScript + Axios。

```bash
cd frontend
npm install
npm run dev
```

默认访问 `http://localhost:5173`，开发服务器会将 `/api` 请求代理到后端；生产环境可以通过 `VITE_API_BASE_URL` 指定后端地址。前端支持上传简历、上传参考资料、查看服务状态、开启多轮会话和消费 SSE 流式回答。

### 界面预览

当前前端工作台采用“资料准备区 + 实时面试区”的双栏布局，突出简历资料管理和基于上下文的流式对话。

![InterviewOS 前端工作台预览](frontend/preview.png)

## 架构设计

### 1. 模块划分

#### 📁 agent/
- **core.py**：核心Agent类，负责对话管理和AI交互
- **功能**：对话历史管理、消息路由、AI响应生成

#### 📁 config/
- **config.py**：配置管理类，支持OpenAI和Ollama
- **功能**：配置加载、验证、保存、LLM实例化

#### 📁 services/
- **analytics.py**：面试分析工具，提供数据分析和事件跟踪
- **web_search.py**：面试信息搜索工具，提供信息检索功能
- **file_storage.py**：文件存储管理
- **database.py**：SQLAlchemy 数据层，支持 SQLite / MySQL URL
- **rag.py**：文档切分、向量索引与相似度检索

#### 📁 api/
- **main.py**：FastAPI 应用生命周期、CORS 与健康检查
- **routes/**：文件上传、同步对话、SSE 流式对话和统计接口
- **dependencies.py**：数据库会话与 Agent 会话管理

#### 📁 frontend/
- **App.vue**：面试工作台、资料上传和流式聊天交互
- **style.css**：响应式页面样式
- **vite.config.js**：开发服务器与后端 API 代理

#### 📁 utils/
- **logger_handle.py**：日志处理工具，支持UTF-8编码
- **功能**：日志配置、输出、文件写入

#### 📁 root/
- **app.py**：应用程序主入口
- **功能**：协调各模块，提供CLI界面

### 2. 数据流向

```
用户输入 → Agent → LLM → 流式输出 → UI/日志
             ↑                ↑
       对话历史 ← 消息历史 ← 历史记录
```

### 3. 技术架构

#### 🌐 前端/界面层
- **CLI界面**：命令行界面，直接使用Python控制台
- **Web界面**：可扩展接口，支持WebSocket等

#### ⚙️ 业务逻辑层
- **Agent核心**：对话管理和AI交互
- **工具层**：搜索、处理、分析工具
- **配置层**：系统配置和参数管理

#### 🔧 基础设施层
- **日志系统**：UTF-8编码日志，中文支持
- **缓存系统**：性能优化，数据缓存
- **环境配置**：灵活的配置管理

## 详细使用指南

### 1. 基本使用

#### 创建Agent
```python
from agent.core import Agent

# 创建基础Agent
agent = Agent(name="Interview Assistant", model_name="qwen3:0.6b")

# 发送消息并获取回复
response = agent.generate_response("你好，请介绍一下自己")
```

#### 使用流式输出
```python
def stream_callback(chunk):
    print(chunk, end='', flush=True)  # 实时显示

response = agent.generate_response("介绍一下人工智能", stream_callback=stream_callback)
```

### 2. 高级功能

#### 对话历史管理
```python
# 查看历史记录
history = agent.get_history()
print(f"对话轮次：{len(history)}")

# 清空历史记录
agent.clear_history()

# 获取对话摘要
summary = agent.get_conversation_summary()
```

#### 配置管理
```python
from config import config

# 获取配置
name = config.get("agent", "name")
model = config.get("agent", "model")

# 设置配置
config.set("agent", "temperature", 0.8)

# 保存到环境文件
config.save_to_env_file()
```

#### 分析工具
```python
from services.analytics import InterviewAnalyticsTool

analytics = InterviewAnalyticsTool()
result = analytics._run(event_name="interview_start", user_id="user123")
print(result)
```

#### 搜索工具
```python
from services.web_search import InterviewSearchTool

search = InterviewSearchTool()
result = search._run(query="技术面试问题", max_results=5)
print(result)
```

### 3. 环境配置

#### 支持的配置项

| 类别 | 配置项 | 默认值 | 描述 |
|------|---------|---------|-------------|
| 代理 | AGENT_NAME | Interview Assistant | 代理名称 |
| 代理 | AI_MODEL | gpt-4 | 模型名称 |
| 代理 | AI_TEMPERATURE | 0.7 | 温度参数 |
| 模型 | MODEL_PROVIDER | openai | 提供商(openai/ollama) |
| 模型 | OPENAI_API_KEY | - | OpenAI密钥 |
| 模型 | OLLAMA_BASE_URL | http://192.168.1.59:11434 | Ollama地址 |
| 模型 | OLLAMA_CHAT_MODEL | qwen3:0.6b | Ollama聊天模型 |

#### .env示例

```bash
# 代理配置
MODEL_PROVIDER=ollama
AI_MODEL=qwen3:0.6b
AGENT_NAME=Interview Assistant
AI_TEMPERATURE=0.7

# Ollama配置
OLLAMA_BASE_URL=http://192.168.1.59:11434
OLLAMA_CHAT_MODEL=qwen3:0.6b
OLLAMA_EMBED_MODEL=nomic-embed-text

# 面试配置
INTERVIEW_TOPIC=technical
MAX_QUESTIONS=10
MIN_SCORE=0.7

# 性能配置
MAX_CONVERSATION_LENGTH=100
RESPONSE_TIMEOUT=30
MAX_RETRIES=3
```

## 技术实现

### 1. 日志系统

#### 日志格式
```
2026-06-11 15:22:56,346 - interview_agent - INFO - 启动面试Agent应用
2026-06-11 15:22:56,346 - interview_agent - INFO - 已创建代理：Agent(name=StreamingAgent, model=qwen3:0.6b, messages=0)
```

#### 日志配置
- **编码支持**：UTF-8编码，确保中文日志正确保存
- **日志级别**：INFO、DEBUG、WARNING、ERROR
- **格式化**：标准时间戳、日志名称、级别、消息
- **输出**：文件输出（logs/log_file.log）

### 2. 代理系统

#### Agent类设计
```python
class Agent:
    def __init__(self, name=None, model_name=None):
        self.name = name or config.get("agent", "name")
        self.model_name = model_name or config.get("agent", "model")
        self.llm = config.get_llm()
        self.has_api = True
        
    def generate_response(self, user_input, stream_callback=None):
        # 消息处理
        # 流式输出支持
        # 历史记录管理
```

#### 流式输出实现
```python
def generate_response(self, user_input, stream_callback=None):
    if self.has_api:
        if stream_callback and hasattr(self.llm, 'stream'):
            # 流式模式
            for chunk in self.llm.stream(messages):
                if stream_callback:
                    stream_callback(chunk.content)
        else:
            # 同步模式
            response = self.llm.invoke(messages)
            return response.content
```

### 3. 配置系统

#### 配置管理架构
```python
class LangChainConfig:
    def __init__(self):
        self.config_data = {
            "agent": {...},
            "model": {...},
            "interviewer": {...},
            "performance": {...}
        }
        
    def get_llm(self):
        provider = self.config_data["model"]["provider"]
        if provider == "ollama":
            return ChatOllama(...)
        else:
            return ChatOpenAI(...)
```

### 4. 工具系统

#### 工具抽象基类
```python
class BaseTool(BaseTool):
    name: str = "tool_name"
    description: str = "Tool description"
    
    def _run(self, *args, **kwargs):
        raise NotImplementedError
        
    def _arun(self, *args, **kwargs):
        raise NotImplementedError
```

#### 工具实例
- **InterviewAnalyticsTool**：数据分析
- **InterviewSearchTool**：信息搜索
- **InterviewProcessingTool**：文本处理

## 部署指南

### 本地部署

1. **克隆代码**
2. **安装依赖**
3. **设置环境变量**
4. **运行应用**
5. **检查日志**

```bash
# 检查日志
 tail -f logs/log_file.log
```

### Docker部署

```bash
docker build -t interview-agent .
docker run --rm -p 8000:8000 `
  -v "${PWD}/data:/app/data" `
  -v "${PWD}/logs:/app/logs" `
  --env-file .env `
  interview-agent
```

镜像入口使用 `uvicorn api.main:app`。生产环境建议持久化挂载 `data/` 和 `logs/`，并根据实际网络配置修改 `OLLAMA_BASE_URL`、`DATABASE_URL` 与 `CORS_ORIGINS`。

### 测试与检查

```bash
pytest -q
python -m py_compile app.py config.py agent/core.py api/main.py
```

测试覆盖数据库会话持久化、会话恢复以及上传文件类型和大小校验。

## 维护指南

### 日志管理

#### 日志轮转
```bash
# 定期清理大文件
tail -n 1000 logs/log_file.log > logs/log_file.log.tmp
mv logs/log_file.log.tmp logs/log_file.log
```

#### 日志搜索
```bash
# 搜索特定日志
grep "Interview" logs/log_file.log

# 搜索错误日志
 grep "ERROR" logs/log_file.log
```

### 配置管理

#### 添加新配置项
1. 在config.py的config_data中添加
2. 更新.env文件
3. 重启应用

#### 切换模型提供商
```bash
# 切换到OpenAI
MODEL_PROVIDER=openai
OPENAI_API_KEY=your_key

# 切换到Ollama
MODEL_PROVIDER=ollama
OLLAMA_BASE_URL=http://your-ollama-server:11434
```

## 贡献指南

### 开发规范

#### 代码风格
- 保持代码一致性
- 使用中文注释
- 遵循PEP8规范

#### 测试规范
- 单元测试覆盖率 > 80%
- 集成测试覆盖核心功能
- 日志记录清晰

### 添加新功能

#### 步骤
1. 创建新分支
2. 实现功能
3. 编写测试
4. 更新文档
5. 创建Pull Request

## 常见问题

### Q1：为什么日志中有乱码？
A：因为日志文件没有指定编码。已修复，使用UTF-8编码。

### Q2：如何切换到OpenAI？
A：设置MODEL_PROVIDER=openai和OPENAI_API_KEY环境变量。

### Q3：如何获取流式输出？
A：将stream_callback参数传递给generate_response方法。

### Q4：如何清空对话历史？
A：调用agent.clear_history()方法。

### Q5：如何切换到 MySQL？
A：安装 `pymysql` 后，将 `DATABASE_URL` 设置为 SQLAlchemy URL，例如：
`mysql+pymysql://user:password@host:3306/interview_agent`。应用启动时会自动创建所需表。

### Q6：上传文件有什么限制？
A：默认支持 PDF、DOC、DOCX、TXT、MD、MARKDOWN，单文件最大 10 MB；可通过 `MAX_UPLOAD_SIZE` 调整。

### Q7：前端无法连接后端怎么办？
A：确认后端运行在 8000 端口，前端运行在 5173 端口，并将 `.env` 中的 `CORS_ORIGINS` 设置为前端地址。

## 项目状态

### ✅ 已完成
- FastAPI + RAG 后端 API
- SQLite 结构化持久化，可切换 MySQL
- 简历与参考资料上传、索引和来源检索
- 同步对话与 SSE 流式输出
- 会话恢复、并发保护与统一异常处理
- 上传文件类型、大小、路径和原子写入安全校验
- Vue3 + Axios 面试工作台
- Dockerfile、配置模板和基础测试

### 🔄 后续迭代
- 更丰富的面试评估与报告
- 数据库迁移脚本和完整集成测试
- 监控指标、限流和生产级日志轮转
- 多语言支持

当前版本暂不包含用户认证、权限控制、多租户隔离和云端托管能力。

## 许可

本项目采用MIT许可。欢迎贡献和使用！

## 联系方式

如果您有任何问题或建议，请联系：
- GitHub: https://github.com/moqi-y

---

*最后更新于：2026-07-29*
*版本：1.1.0*
