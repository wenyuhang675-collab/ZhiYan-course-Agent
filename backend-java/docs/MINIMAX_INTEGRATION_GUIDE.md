# MiniMax API 集成指南

## 🚀 已完成的工作

### 后端新增文件
1. **MiniMaxProperties.java** - 配置属性类
2. **MiniMaxService.java** - MiniMax API 服务层
3. **ChatController.java** - AI 对话控制器
4. **ChatRequest.java** - 请求 DTO
5. **ChatResponse.java** - 响应 DTO

### 修改的文件
1. **application.yml** - 添加 MiniMax API 配置
2. **SecurityConfig.java** - 开放 /api/chat/** 接口

---

## 📝 配置步骤

### 1. 获取 MiniMax API 密钥

访问 [MiniMax 开放平台](https://platform.minimaxi.com) 并登录：
- 进入「接口密钥」页面
- 创建新的 API Key
- 获取 Group ID（在用户中心查看）

### 2. 配置 application.yml

编辑 `backend/src/main/resources/application.yml`：

```yaml
minimax:
  api:
    base-url: https://api.minimax.chat
    api-key: YOUR_ACTUAL_MINIMAX_API_KEY  # 替换为你的API密钥
    group-id: YOUR_GROUP_ID                # 替换为你的Group ID
    model: MiniMax-M2.7                    # 可选：MiniMax-M2.5, MiniMax-M2.1
    temperature: 0.7                       # 可选：0.0-1.0，越高越有创意
    max-tokens: 2048                       # 可选：最大生成token数
```

### 3. 重启后端服务

```bash
cd backend
mvn spring-boot:run
```

---

## 💬 API 使用方法

### 端点
```
POST http://localhost:8081/api/chat
Content-Type: application/json
```

### 请求示例

```bash
curl -X POST http://localhost:8081/api/chat \
  -H "Content-Type: application/json" \
  -d '{
    "messages": [
      {"role": "user", "content": "你好，请介绍一下你自己"}
    ]
  }'
```

### 请求体结构

```json
{
  "messages": [
    {
      "role": "user",
      "content": "用户消息内容"
    },
    {
      "role": "assistant", 
      "content": "AI回复内容"
    }
  ]
}
```

### 响应示例

```json
{
  "content": "你好！我是MiniMax AI助手，很高兴为你服务...",
  "role": "assistant",
  "success": true,
  "error": null
}
```

### 错误响应

```json
{
  "content": null,
  "role": "assistant",
  "success": false,
  "error": "具体的错误信息"
}
```

---

## 🎯 可用模型

在 `application.yml` 中可以配置以下模型：

| 模型名称 | 特点 | 适用场景 |
|---------|------|---------|
| **MiniMax-M2.7** | 最新旗舰，速度约60tps | 复杂任务，对话生成 |
| **MiniMax-M2.7-highspeed** | 极速版，约100tps | 需要快速响应的场景 |
| **MiniMax-M2.5** | 顶尖性能与性价比 | 复杂编程任务 |
| **MiniMax-M2.5-highspeed** | 极速版 | 快速响应 |
| **MiniMax-M2.1** | 强大编程能力 | 代码生成、调试 |

---

## ⚙️ 参数调整建议

### Temperature（创造性）
- **0.1-0.2**：知识问答、总结、分类（答案较明确）
- **0.5-0.7**：创意写作、营销文案（平衡创造性和准确性）
- **0.8-1.0**：头脑风暴、故事创作（高度创造性）

### Max Tokens（回复长度）
- **256-512**：简短回答
- **1024-2048**：中等长度回复
- **4096+**：长文本生成

---

## 🔒 安全建议

1. **不要提交 API Key 到 Git**
   - 将 `application.yml` 加入 `.gitignore`
   - 或使用环境变量：
     ```yaml
     minimax:
       api:
         api-key: ${MINIMAX_API_KEY}
     ```

2. **生产环境建议**
   - 使用环境变量存储敏感信息
   - 实现 API 调用频率限制
   - 添加用户认证机制（当前已开放，可按需修改）

---

## 📚 相关资源

- [MiniMax 开放平台文档](https://platform.minimaxi.com/docs/api-reference)
- [API 概览](https://platform.minimaxi.com/document/ChatCompletion%20Pro)
- [文本生成接口](https://platform.minimaxi.com/docs/api-reference/text-post)

---

## 🐛 常见问题

### Q: API Key 无效？
- 检查是否正确复制了完整的 API Key
- 确认 Group ID 是否正确
- 检查 API Key 是否已激活

### Q: 调用失败？
- 确认后端服务已启动
- 检查网络连接
- 查看后端日志获取详细错误信息

### Q: 响应慢？
- 尝试使用 highspeed 版本模型
- 减少 max_tokens 参数值
- 检查网络延迟

---

## 🚀 下一步

1. ✅ 配置 API 密钥
2. ✅ 重启后端服务
3. 🔄 测试 API 调用
4. 🔄 前端集成（可选）

准备好开始使用了吗？运行后端服务后，你就可以通过 API 与 MiniMax AI 对话了！🎉
