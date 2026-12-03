# 🎓 数字人讲解学习平台

> AI驱动的智能在线学习平台

***

## 📋 项目概述

这是一个**AI赋能的现代化在线学习平台**，核心特色是提供带有智能AI学习助手的在线课程学习体验。学生可以在观看视频课程的同时，获得AI的实时辅助，包括课程介绍、阶段性总结、笔记管理和智能问答。

### 核心价值

> **"边看视频边学习，AI智能陪伴，笔记自动整理"**

***

## 🏗️ 技术架构

### 技术栈总览

```
┌─────────────────────────────────────────────────┐
│                   前端 (Frontend)                │
├─────────────────────────────────────────────────┤
│  React 18 + TypeScript + Vite 5.0              │
│  Tailwind CSS + Redux Toolkit                   │
│  React Router DOM v6                           │
└─────────────────────────────────────────────────┘
                         ↕
                   HTTP REST API
                         ↕
┌─────────────────────────────────────────────────┐
│                   后端 (Backend)                │
├─────────────────────────────────────────────────┤
│  Spring Boot 3.1.5 + Java 17                   │
│  Spring Security + JWT                         │
│  Spring Data JPA + MySQL 8.0                    │
└─────────────────────────────────────────────────┘
                         ↕
┌─────────────────────────────────────────────────┐
│              AI 服务 (AI Service)               │
├─────────────────────────────────────────────────┤
│  MiniMax API (MiniMax-M2.7 模型)                │
│  ChatCompletion v2 接口                        │
└─────────────────────────────────────────────────┘
```

### 后端技术栈

| 技术              | 版本    | 用途        |
| --------------- | ----- | --------- |
| Spring Boot     | 3.1.5 | Web应用框架   |
| Spring Security | -     | 安全认证框架    |
| JWT             | -     | Token认证机制 |
| Spring Data JPA | -     | ORM数据访问   |
| MySQL           | 8.0   | 关系型数据库    |
| Maven           | -     | 项目构建工具    |
| Swagger/OpenAPI | 3.0   | API接口文档   |
| Jackson         | -     | JSON序列化   |

### 前端技术栈

| 技术            | 版本   | 用途      |
| ------------- | ---- | ------- |
| React         | 18.2 | UI框架    |
| TypeScript    | -    | 类型系统    |
| Vite          | 5.0  | 构建工具    |
| Redux Toolkit | -    | 状态管理    |
| React Router  | v6   | 路由管理    |
| Tailwind CSS  | -    | 样式框架    |
| Axios         | -    | HTTP客户端 |

### AI集成技术

| 技术                | 用途         |
| ----------------- | ---------- |
| MiniMax API       | AI对话服务     |
| MiniMax-M2.7      | 旗舰模型（支持思考） |
| ChatCompletion v2 | 最新对话接口     |

***

## 📁 项目结构

```
digital-human-learning/
├── backend/                          # Spring Boot 后端
│   ├── src/main/java/com/digitalhuman/
│   │   ├── controller/              # REST API 控制器
│   │   │   ├── AuthController.java
│   │   │   ├── ChatController.java   # AI对话接口
│   │   │   ├── CourseController.java
│   │   │   └── DigitalScriptController.java
│   │   │
│   │   ├── service/                 # 业务逻辑层
│   │   │   ├── AuthService.java
│   │   │   ├── CourseService.java
│   │   │   └── MiniMaxService.java  # AI服务
│   │   │
│   │   ├── repository/              # 数据访问层
│   │   ├── model/                  # 实体类
│   │   ├── dto/                    # 数据传输对象
│   │   │   ├── ChatRequest.java
│   │   │   └── ChatResponse.java
│   │   │
│   │   ├── config/                 # 配置类
│   │   │   ├── SecurityConfig.java
│   │   │   └── MiniMaxProperties.java
│   │   │
│   │   └── security/               # 安全认证
│   │
│   ├── src/main/resources/
│   │   └── application.yml         # 应用配置
│   │
│   └── pom.xml                     # Maven配置
│
├── frontend/                        # React 前端
│   ├── src/
│   │   ├── pages/                  # 页面组件
│   │   │   ├── PlayerPage.tsx      # 视频播放页
│   │   │   ├── CoursesPage.tsx
│   │   │   └── AuthPage.tsx
│   │   │
│   │   ├── components/              # UI组件
│   │   │   └── AIAssistant.tsx     # AI助手组件
│   │   │
│   │   ├── services/               # API服务
│   │   │   ├── courseApi.ts
│   │   │   └── digitalScriptApi.ts
│   │   │
│   │   ├── features/               # Redux功能模块
│   │   │   └── player/            # 播放器状态
│   │   │
│   │   ├── store/                 # Redux Store
│   │   │   └── hooks.ts
│   │   │
│   │   └── styles/                # 样式文件
│   │
│   ├── package.json
│   └── vite.config.ts
│
├── db/                              # 数据库脚本
│   └── schema.sql                  # 数据库Schema
│
└── README.md                        # 项目说明
```

***

## ✨ 核心功能

### 1. AI智能学习伴侣 🤖

#### 功能特点

- **上下文感知**：AI自动了解当前课程信息
- **进度跟踪**：跟随视频播放进度自动总结
- **智能问答**：结合课程内容提供精准回答
- **笔记管理**：一键保存重要内容

#### 触发机制

```
视频开始播放
    ↓
AI 输出课程介绍
    ↓
观看视频（AI记录进度）
    ↓
25% 进度
    ↓ AI 自动总结 → 保存/跳过
    ↓
50% 进度
    ↓ AI 自动总结 → 保存/跳过
    ↓
75% 进度
    ↓ AI 自动总结 → 保存/跳过
    ↓
100% 进度
    ↓ AI 课程总结
```

### 2. 课程管理系统 📚

#### 功能模块

- ✅ 课程列表浏览
- ✅ 课程详情查看
- ✅ 视频播放功能
- ✅ 学习进度跟踪
- ✅ 章节管理

#### 页面路由

| 路径                  | 页面   | 描述   |
| ------------------- | ---- | ---- |
| `/`                 | 首页   | 课程列表 |
| `/courses/:id`      | 课程详情 | 课程介绍 |
| `/player/:courseId` | 视频播放 | 学习中心 |
| `/signin`           | 登录   | 用户登录 |
| `/signup`           | 注册   | 用户注册 |

### 3. 用户认证系统 🔐

- ✅ 用户注册
- ✅ 用户登录
- ✅ JWT Token认证
- ✅ 密码加密存储
- ✅ 会话管理

### 4. 学习追踪系统 📊

- ✅ 记录学习进度
- ✅ 视频播放时间
- ✅ 完成百分比
- ✅ 学习历史

***

## 🎨 AI助手功能详解

### 界面布局

```
┌─────────────────────────────────────────────────┐
│ 🤖 AI 学习助手           📝 笔记 (3)              │ ← 标题栏（蓝色）
├─────────────────────────────────────────────────┤
│                                                  │
│  [AI]: 你好！我是你的AI学习助手...               │ ← AI消息（灰色）
│                                                  │
│                           [用户]: 课程重点是什么？ │ ← 用户消息（蓝色）
│                                                  │
│  [AI]: 📌 关键知识点：                          │
│        1. 核心概念已讲解完毕                     │
│        2. 关键步骤包括...                       │
│        3. 常见问题及解决方案                     │ ← 总结气泡（浅蓝色）
│                                                  │
│        是否保存为笔记？                          │
│                                                  │
│  [✅ 保存笔记]  [跳过]                          │ ← 操作按钮
│                                                  │
├─────────────────────────────────────────────────┤
│ [输入问题...                              ] [发送] │ ← 输入框
└─────────────────────────────────────────────────┘
```

### 消息类型

| 类型   | 背景色            | 边框                | 说明     |
| ---- | -------------- | ----------------- | ------ |
| 用户消息 | `bg-blue-500`  | 无                 | 用户输入   |
| AI消息 | `bg-slate-100` | 无                 | AI回复   |
| 自动摘要 | `bg-blue-50`   | `border-blue-200` | 阶段性总结  |
| 加载中  | -              | -                 | 三个跳动圆点 |

### 笔记面板

```
┌─────────────────────────────────────────────────┐
│ 📝 课堂笔记                          [返回对话]  │
├─────────────────────────────────────────────────┤
│ [记录课堂笔记...                               ] │
│ [保存笔记                                      ] │
├─────────────────────────────────────────────────┤
│                                                │
│  📌 25%阶段性总结                             │
│  2024-01-01 10:30                  25%       │ ← 笔记卡片
│                                                │
├─────────────────────────────────────────────────┤
│                                                │
│  📌 50%阶段性总结                             │
│  2024-01-01 10:45                  50%       │
│                                                │
└─────────────────────────────────────────────────┘
```

***

## 🌐 API接口文档

### AI对话接口

**端点**: `POST /api/chat`

**请求头**:

```
Content-Type: application/json
```

**请求体**:

```json
{
  "messages": [
    {
      "role": "user",
      "content": "你好，请介绍一下你自己"
    }
  ]
}
```

**响应体**:

```json
{
  "content": "你好！我是AI学习助手...",
  "role": "assistant",
  "success": true,
  "error": null
}
```

**错误响应**:

```json
{
  "content": null,
  "role": "assistant",
  "success": false,
  "error": "具体错误信息"
}
```

### 用户认证接口

#### 注册

**端点**: `POST /api/auth/signup`

**请求体**:

```json
{
  "username": "zhangsan",
  "email": "zhangsan@example.com",
  "password": "password123"
}
```

#### 登录

**端点**: `POST /api/auth/signin`

**请求体**:

```json
{
  "username": "zhangsan",
  "password": "password123"
}
```

**响应体**:

```json
{
  "token": "eyJhbGciOiJIUzI1NiIs...",
  "type": "Bearer",
  "username": "zhangsan"
}
```

### 课程接口

#### 获取课程列表

**端点**: `GET /api/courses`

#### 获取课程详情

**端点**: `GET /api/courses/{id}`

### 更新学习进度

**端点**: `PUT /api/progress`

**请求体**:

```json
{
  "courseId": 1,
  "progress": 0.5,
  "sectionId": 1
}
```

***

## 💻 环境配置

### 后端配置

**文件**: `backend/src/main/resources/application.yml`

```yaml
server:
  port: 8081

spring:
  datasource:
    url: jdbc:mysql://localhost:3306/digital_human_learning
    username: root
    password: password

minimax:
  api:
    base-url: https://api.minimax.chat
    api-key: YOUR_API_KEY
    group-id: YOUR_GROUP_ID
    model: MiniMax-M2.7
    temperature: 0.7
    max-tokens: 2048

security:
  jwt:
    secret: YOUR_JWT_SECRET
    expiration: 604800
```

### 前端配置

**文件**: `frontend/vite.config.ts`

```typescript
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://localhost:8081',
        changeOrigin: true
      }
    }
  }
})
```

***

## 🚀 快速启动

### 前置条件

- JDK 17+
- Node.js 18+
- MySQL 8.0+
- Maven 3.8+

### 1. 数据库初始化

```bash
# 登录MySQL
mysql -u root -p

# 创建数据库
CREATE DATABASE digital_human_learning;

# 使用数据库
USE digital_human_learning;

# 执行Schema脚本
SOURCE db/schema.sql;
```

### 2. 后端启动

```bash
# 进入后端目录
cd backend

# 编译打包
mvn clean package -DskipTests

# 运行应用
mvn spring-boot:run

# 或运行jar包
java -jar target/digital-human-learning-0.0.1-SNAPSHOT.jar
```

后端启动在: <http://localhost:8081>

### 3. 前端启动

```bash
# 进入前端目录
cd frontend

# 安装依赖
npm install

# 开发模式启动
npm run dev

# 生产构建
npm run build
```

前端启动在: <http://localhost:5173>

### 4. 访问应用

- **首页**: <http://localhost:5173/>
- **视频播放**: <http://localhost:5173/player/1>
- **Swagger文档**: <http://localhost:8081/swagger-ui/index.html>

***

## 🎯 项目亮点

### 技术亮点

#### 前端技术亮点

1. **TypeScript类型安全**
   - 完整的类型定义
   - 接口和类型别名
   - 编译时错误检查
2. **Redux Toolkit状态管理**
   - 现代化的状态管理
   - RTK Query数据获取
   - 中心化状态管理
3. **Tailwind CSS原子化样式**
   - 快速UI开发
   - 一致的设计系统
   - 响应式设计支持
4. **Vit极速开发体验**
   - 秒级热更新
   - 闪电般启动
   - 优化构建

#### 后端技术亮点

1. **Spring Boot 3.x现代化架构**
   - 简洁的配置
   - 自动配置
   - 生产级特性
2. **JWT无状态认证**
   - 安全的Token机制
   - 可扩展的权限控制
   - 无服务端会话
3. **JPA Repository模式**
   - 简洁的数据访问
   - 方法命名自动查询
   - 类型安全
4. **RESTful API设计**
   - 标准HTTP语义
   - 统一接口风格
   - 可发现性

### AI集成亮点

1. **MiniMax-M2.7旗舰模型**
   - 支持思考过程
   - 高质量回复
   - 中文理解能力强
2. **上下文感知系统**
   - 自动理解课程内容
   - 结合视频进度回答
   - 精准相关内容
3. **智能阶段性总结**
   - 25%/50%/75%/100%自动触发
   - 关键知识点提取
   - 一键保存笔记
4. **用户体验优化**
   - 打字机效果
   - 加载动画
   - 流畅交互

***

## 📊 数据库设计

### ER图

```
┌─────────────┐     ┌──────────────┐     ┌─────────────────┐
│   Users    │────<│ User_Courses │>────│    Courses      │
└─────────────┘     └──────────────┘     └─────────────────┘
                                                  │
                                                  │
                     ┌─────────────────────┐      │
                     │ Course_Sections      │──────┘
                     └─────────────────────┘
                            │
          ┌─────────────────┼─────────────────┐
          │                                   │
┌─────────────────────┐           ┌──────────────────────┐
│ Learning_Records     │           │   Digital_Scripts    │
└─────────────────────┘           └──────────────────────┘
```

### 表结构

#### users（用户表）

| 字段          | 类型           | 约束               | 描述     |
| ----------- | ------------ | ---------------- | ------ |
| id          | BIGINT       | PK, AUTO         | 用户ID   |
| username    | VARCHAR(50)  | UNIQUE, NOT NULL | 用户名    |
| email       | VARCHAR(100) | UNIQUE, NOT NULL | 邮箱     |
| password    | VARCHAR(255) | NOT NULL         | 密码（加密） |
| created\_at | TIMESTAMP    | NOT NULL         | 创建时间   |

#### courses（课程表）

| 字段             | 类型           | 约束       | 描述    |
| -------------- | ------------ | -------- | ----- |
| id             | BIGINT       | PK, AUTO | 课程ID  |
| title          | VARCHAR(200) | NOT NULL | 课程标题  |
| description    | TEXT         | -        | 课程描述  |
| teacher        | VARCHAR(100) | -        | 授课教师  |
| thumbnail\_url | VARCHAR(500) | -        | 缩略图   |
| video\_url     | VARCHAR(500) | -        | 视频URL |
| duration       | INT          | -        | 时长（秒） |
| category       | VARCHAR(50)  | -        | 分类    |

#### course\_sections（章节表）

| 字段         | 类型           | 约束       | 描述    |
| ---------- | ------------ | -------- | ----- |
| id         | BIGINT       | PK, AUTO | 章节ID  |
| course\_id | BIGINT       | FK       | 课程ID  |
| title      | VARCHAR(200) | NOT NULL | 章节标题  |
| video\_url | VARCHAR(500) | -        | 视频URL |
| duration   | INT          | -        | 时长（秒） |
| order\_num | INT          | -        | 排序序号  |

#### user\_courses（用户课程关联表）

| 字段         | 类型        | 约束       | 描述   |
| ---------- | --------- | -------- | ---- |
| id         | BIGINT    | PK, AUTO | ID   |
| user\_id   | BIGINT    | FK       | 用户ID |
| course\_id | BIGINT    | FK       | 课程ID |
| joined\_at | TIMESTAMP | NOT NULL | 加入时间 |

#### learning\_records（学习记录表）

| 字段             | 类型        | 约束       | 描述      |
| -------------- | --------- | -------- | ------- |
| id             | BIGINT    | PK, AUTO | 记录ID    |
| user\_id       | BIGINT    | FK       | 用户ID    |
| course\_id     | BIGINT    | FK       | 课程ID    |
| section\_id    | BIGINT    | FK       | 章节ID    |
| progress       | DOUBLE    | NOT NULL | 进度（0-1） |
| last\_position | INT       | -        | 最后位置（秒） |
| updated\_at    | TIMESTAMP | NOT NULL | 更新时间    |

#### digital\_scripts（数字人脚本表）

| 字段         | 类型     | 约束       | 描述     |
| ---------- | ------ | -------- | ------ |
| id         | BIGINT | PK, AUTO | 脚本ID   |
| course\_id | BIGINT | FK       | 课程ID   |
| timestamp  | INT    | NOT NULL | 时间戳（秒） |
| message    | TEXT   | NOT NULL | 脚本内容   |

***

## 🔐 安全说明

### 认证流程

```
1. 用户注册/登录
       ↓
2. 后端验证凭证
       ↓
3. 生成JWT Token
       ↓
4. 返回Token给前端
       ↓
5. 前端存储Token
       ↓
6. 后续请求携带Token
       ↓
7. 后端验证Token
       ↓
8. 返回请求资源
```

### 密码安全

- BCrypt加密存储
- 不可逆加密
- 加盐处理

### API安全

| 接口类型  | 认证要求  | 说明        |
| ----- | ----- | --------- |
| 公开接口  | 不需要   | 课程浏览、AI对话 |
| 受保护接口 | 需要JWT | 用户操作、学习进度 |

***

## 🎓 使用指南

### 教师端（管理员）

1. **添加课程**
   - 登录管理后台
   - 填写课程信息
   - 上传视频
   - 编写数字人脚本
2. **管理脚本**
   - 按时间轴编写讲解内容
   - 设置关键节点

### 学生端

1. **注册登录**
   - 创建账户
   - 完善信息
2. **浏览课程**
   - 查看课程列表
   - 了解课程介绍
3. **开始学习**
   - 点击进入视频播放
   - AI自动输出课程介绍
   - 观看视频，AI记录进度
4. **获得AI帮助**
   - 随时向AI提问
   - 接收阶段性总结
   - 保存重要笔记
5. **复习巩固**
   - 查看保存的笔记
   - 回顾关键知识点
   - 继续未完成课程

***

## 🚀 未来扩展

### 短期扩展

- [ ] 用户头像上传
- [ ] 课程收藏功能
- [ ] 学习数据统计
- [ ] 笔记导出功能

### 中期扩展

- [ ] 语音识别输入
- [ ] AI语音播报
- [ ] 数字人形象
- [ ] 学习路径推荐

### 长期扩展

- [ ] 学习社区讨论
- [ ] AI智能评测
- [ ] 自适应学习
- [ ] 多语言支持

***

## 📝 注意事项

### 开发环境

1. **Node.js版本**: 建议使用18+版本
2. **Java版本**: 需要JDK 17+
3. **MySQL版本**: 需要MySQL 8.0+

### 生产环境

1. **API密钥保护**: 不要将API密钥提交到Git
2. **数据库安全**: 使用强密码，定期备份
3. **HTTPS**: 生产环境必须使用HTTPS
4. **CORS配置**: 根据域名配置允许访问

### 常见问题

#### Q: AI对话返回"insufficient balance"？

A: MiniMax账户余额不足，需要充值或检查Token Plan。

#### Q: 视频无法播放？

A: 检查视频URL是否可访问，确保CORS配置正确。

#### Q: 进度不准确？

A: 确认视频元数据已加载，检查actualDuration值。

***

## 📞 联系方式

- **项目作者**: 文宇航
- **GitHub**: <https://github.com/>
- **问题反馈**: 请提交Issue

***

## 📄 许可证

本项目仅供学习和研究使用。

***

**最后更新**: 2026-04-07

**版本**: 1.0.0

***

> 🎉 感谢使用数字人讲解学习平台！

