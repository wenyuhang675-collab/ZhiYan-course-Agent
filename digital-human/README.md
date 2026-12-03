# 🎓 数字人讲解学习平台

> AI驱动的智能在线学习平台 | Powered by MiniMax

[![Spring Boot](https://img.shields.io/badge/Spring%20Boot-3.1.5-green)](https://spring.io/projects/spring-boot)
[![React](https://img.shields.io/badge/React-18.2-blue)](https://reactjs.org/)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.x-blue)](https://www.typescriptlang.org/)
[![MiniMax](https://img.shields.io/badge/AI-MiniMax%20M2.7-purple)](https://platform.minimaxi.com)

***

## 🌟 项目简介

这是一个**AI赋能的现代化在线学习平台**，核心特色是提供带有智能AI学习助手的在线课程学习体验。

> **"边看视频边学习，AI智能陪伴，笔记自动整理"**

### 核心功能

- 🤖 **AI智能学习伴侣** - MiniMax-M2.7模型驱动的实时问答
- 📊 **阶段性自动总结** - 25%/50%/75%/100%进度自动生成知识点
- 📝 **智能笔记管理** - 一键保存AI总结，形成学习笔记体系
- 🎯 **课程上下文感知** - AI理解当前课程内容，提供精准回答

***

## 🏗️ 技术栈

### 后端

- **Spring Boot 3.1.5** + Java 17
- **Spring Security** + JWT 认证
- **Spring Data JPA** + MySQL 8.0
- **MiniMax API** (ChatCompletion v2)

### 前端

- **React 18** + TypeScript
- **Vite 5.0** + Tailwind CSS
- **Redux Toolkit** 状态管理
- **React Router v6**

***

## 🚀 快速开始

### 1. 环境要求

- JDK 17+
- Node.js 18+
- MySQL 8.0+
- Maven 3.8+

### 2. 数据库初始化

```bash
mysql -u root -p
CREATE DATABASE digital_human_learning;
USE digital_human_learning;
SOURCE db/schema.sql;
```

### 3. 后端启动

```bash
cd backend

# 配置 application.yml 中的数据库连接和MiniMax API密钥

mvn spring-boot:run
# 或
java -jar target/digital-human-learning-0.0.1-SNAPSHOT.jar
```

后端地址: <http://localhost:8081>

### 4. 前端启动

```bash
cd frontend
npm install
npm run dev
```

前端地址: <http://localhost:5173>

***

## 🎯 核心功能演示

### AI学习伴侣工作流程

```
1️⃣ 进入视频播放页面
       ↓
2️⃣ 点击播放按钮
       ↓
3️⃣ AI 自动输出课程介绍 + 笔记功能提示
       ↓
4️⃣ 观看视频（AI记录进度）
       ↓
5️⃣ 到达 25% → AI自动总结 → [保存笔记] / [跳过]
       ↓
6️⃣ 继续观看 → 50% → 75% → 100%
       ↓
7️⃣ 在笔记面板查看所有保存的笔记
```

### AI回复示例

```
🤖 AI 学习助手:
📚 课程：《Python基础教程》
👨‍🏫 教师：张老师
📝 课程简介：本课程将带你入门Python编程...

📌 关键知识点：
1. 变量和数据类型的基本概念
2. 条件判断和循环语句
3. 函数的定义和调用

⏺️ 提示：点击右上角「📝 笔记」可保存重要内容！

是否保存为笔记？ [✅ 保存笔记] [跳过]
```

***

## 📁 项目结构

```
├── backend/                        # Spring Boot 后端
│   ├── src/main/java/com/digitalhuman/
│   │   ├── controller/            # REST API控制器
│   │   │   ├── ChatController.java  # AI对话接口
│   │   │   └── CourseController.java
│   │   ├── service/               # 业务逻辑层
│   │   │   └── MiniMaxService.java  # MiniMax API服务
│   │   ├── dto/                  # 数据传输对象
│   │   └── config/               # 配置类
│   └── src/main/resources/
│       └── application.yml        # 应用配置
│
├── frontend/                      # React 前端
│   ├── src/
│   │   ├── pages/
│   │   │   └── PlayerPage.tsx    # 视频播放页
│   │   ├── components/
│   │   │   └── AIAssistant.tsx   # AI助手组件
│   │   └── services/             # API服务
│   └── vite.config.ts            # Vite配置
│
└── db/
    └── schema.sql                # 数据库Schema
```

***

## 🔑 关键配置

### MiniMax API配置

在 `backend/src/main/resources/application.yml` 中配置：

```yaml
minimax:
  api:
    base-url: https://api.minimax.chat
    api-key: YOUR_API_KEY        # 从MiniMax平台获取
    group-id: YOUR_GROUP_ID      # 从MiniMax平台获取
    model: MiniMax-M2.7           # 旗舰模型
    temperature: 0.7
    max-tokens: 2048
```

### API接口

| 端点                 | 方法   | 说明   |
| ------------------ | ---- | ---- |
| `/api/chat`        | POST | AI对话 |
| `/api/auth/signup` | POST | 用户注册 |
| `/api/auth/signin` | POST | 用户登录 |
| `/api/courses`     | GET  | 课程列表 |
| `/api/progress`    | PUT  | 更新进度 |

***

## ✨ 项目亮点

### 1. AI上下文感知

AI自动理解当前课程信息（标题、教师、描述），结合视频播放进度提供精准回答。

### 2. 智能阶段性总结

在25%/50%/75%/100%进度自动触发AI总结，提*取2-3个关键知识点。*

### 3. 现代化UI设计

- 💙 蓝色主题，专业清爽
- ⌨️ 打字机效果，流畅体验
- 📱 响应式布局，适配所有设备

### 4. 完整的用户系统

- JWT无状态认证
- 密码BCrypt加密
- 学习进度追踪

***

## 📚 API文档

启动后端后访问:

- Swagger UI: <http://localhost:8081/swagger-ui/index.html>

***

## 🎓 使用场景

### 对于学生

- 📖 个性化学习 - AI根据你的进度提供定制化帮助
- ⏰ 时间节省 - 不用暂停做笔记，AI自动总结
- 📋 系统整理 - 形成完整的学习笔记体系

### 对于教育平台

- 🎯 差异化竞争 - AI驱动的学习体验
- 📊 数据洞察 - 了解学生学习行为
- 🤖 智能助教 - 7×24小时AI答疑

***

## 🚧 未来扩展

- [ ] 语音识别输入
- [ ] AI语音播报
- [ ] 可视化数字人形象
- [ ] 学习数据分析报告
- [ ] 智能课程推荐

***

## 📄 许可证

本项目仅供学习和研究使用。

***

**版本**: 1.0.0\
**最后更新**: 2026-04-07

***

> 💡 关注我获取更多AI + 教育的技术分享！

