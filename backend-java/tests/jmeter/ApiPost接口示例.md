# ApiPost 接口测试示例

> 服务地址：http://localhost:8081
> 测试时间：2026-04-16

---

## 1. 用户注册

**请求信息**

| 字段 | 值 |
|---|---|
| 请求地址 | `http://localhost:8081/api/auth/register` |
| 请求方法 | `POST` |
| Content-Type | `application/json` |
| Body 格式 | `raw (JSON)` |

**Headers**

| Key | Value |
|---|---|
| Content-Type | application/json |

**Body (raw / JSON)**

```json
{
    "email": "test@example.com",
    "password": "Test123456",
    "nickname": "测试用户"
}
```

**响应示例**

```json
{
    "token": "eyJhbGciOiJIUzI1NiJ9...",
    "user_id": "uuid-xxxx",
    "email": "test@example.com",
    "nickname": "测试用户"
}
```

> **注意**：`SNAKE_CASE` 命名策略，`userId` 在 JSON 中为 `user_id`

---

## 2. 用户登录

**请求信息**

| 字段 | 值 |
|---|---|
| 请求地址 | `http://localhost:8081/api/auth/login` |
| 请求方法 | `POST` |
| Content-Type | `application/json` |

**Body (raw / JSON)**

```json
{
    "email": "test@example.com",
    "password": "Test123456"
}
```

**响应示例**

```json
{
    "token": "eyJhbGciOiJIUzI1NiJ9...",
    "user_id": "uuid-xxxx",
    "email": "test@example.com",
    "nickname": "测试用户"
}
```

> 注册和登录都返回 `token`，后续需要授权的接口在 Headers 中填入：
> `Authorization: Bearer eyJhbGciOiJIUzI1NiJ9...`
> **注意**：`SNAKE_CASE` 命名策略，`userId` 在 JSON 中为 `user_id`

---

## 3. 课程列表（无需登录）

**请求信息**

| 字段 | 值 |
|---|---|
| 请求地址 | `http://localhost:8081/api/courses` |
| 请求方法 | `GET` |
| Content-Type | `application/json` |

**响应示例**

```json
[
    {
        "id": "6720d5d5-c534-11f0-bbfe-d4939027e4ff",
        "title": "生产者消费者问题",
        "description": "AI 数字人操作系统课程",
        "cover_url": "http://jwroom.oss-cn-beijing.aliyuncs.com/...",
        "category": "生产者消费者问题",
        "level": "基础",
        "teacher": "北华小研"
    }
]
```

> **注意**：`SNAKE_CASE` 命名策略，`coverUrl` → `cover_url`，`orderIndex` → `order_index`

---

## 4. 课程详情（无需登录）

**请求信息**

| 字段 | 值 |
|---|---|
| 请求地址 | `http://localhost:8081/api/courses/{courseId}` |
| 请求方法 | `GET` |
| courseId 示例 | `6720d5d5-c534-11f0-bbfe-d4939027e4ff` |

**Path 参数**

| Key | Value |
|---|---|
| courseId | 6720d5d5-c534-11f0-bbfe-d4939027e4ff |

**响应示例**

```json
{
    "id": "6720d5d5-c534-11f0-bbfe-d4939027e4ff",
    "title": "生产者消费者问题",
    "description": "AI 数字人操作系统课程",
    "cover_url": "http://jwroom.oss-cn-beijing.aliyuncs.com/...",
    "category": "生产者消费者问题",
    "level": "基础",
    "teacher": "北华小研",
    "sections": [
        {
            "id": "811f387d-c534-11f0-bbfe-d4939027e4ff",
            "title": "操作系统",
            "video_url": "http://jwroom.oss-cn-beijing.aliyuncs.com/...",
            "duration": 16.1,
            "order_index": 1
        }
    ]
}
```

---

## 5. 数字人脚本查询（无需登录）

**请求信息**

| 字段 | 值 |
|---|---|
| 请求地址 | `http://localhost:8081/api/digital-scripts` |
| 请求方法 | `GET` |
| courseId 示例 | `6720d5d5-c534-11f0-bbfe-d4939027e4ff` |

**Query 参数**

| Key | Value |
|---|---|
| courseId | 6720d5d5-c534-11f0-bbfe-d4939027e4ff |

**响应示例**

```json
[
    {
        "id": "59c156e4-c536-11f0-bbfe-d4939027e4ff",
        "course_id": "6720d5d5-c534-11f0-bbfe-d4939027e4ff",
        "timestamp": 0,
        "message": "同学们好！今天我们深入剖析操作系统中的经典同步问题——生产者消费者问题...",
        "speaker": "北华小研",
        "source": "manual"
    }
]
```

---

## 6. 加入课程（需登录）

**请求信息**

| 字段 | 值 |
|---|---|
| 请求地址 | `http://localhost:8081/api/learning` |
| 请求方法 | `POST` |
| Content-Type | `application/json` |
| 需授权 | 是 |

**Headers**

| Key | Value |
|---|---|
| Content-Type | application/json |
| Authorization | Bearer {登录返回的token} |

**Body (raw / JSON)**

```json
{
    "course_id": "6720d5d5-c534-11f0-bbfe-d4939027e4ff"
}
```

> **注意**：后端配置了 `SNAKE_CASE` 命名策略，`courseId` 在 JSON 中需写成 `course_id`

**响应状态码**：`200 OK`，无返回 body

---

## 7. 更新学习进度（需登录）

**请求信息**

| 字段 | 值 |
|---|---|
| 请求地址 | `http://localhost:8081/api/learning/{courseId}/progress` |
| 请求方法 | `POST` |
| Content-Type | `application/json` |
| 需授权 | 是 |

**Headers**

| Key | Value |
|---|---|
| Content-Type | application/json |
| Authorization | Bearer {登录返回的token} |

**Path 参数**

| Key | Value |
|---|---|
| courseId | 6720d5d5-c534-11f0-bbfe-d4939027e4ff |

**Body (raw / JSON)**

```json
{
    "section_id": "811f387d-c534-11f0-bbfe-d4939027e4ff",
    "progress": 0.75
}
```

> `progress` 范围 0.0 ~ 1.0
> **注意**：`SNAKE_CASE` 命名策略，`sectionId` 写成 `section_id`

**响应状态码**：`200 OK`，无返回 body

---

## 8. 我的学习列表（需登录）

**请求信息**

| 字段 | 值 |
|---|---|
| 请求地址 | `http://localhost:8081/api/learning` |
| 请求方法 | `GET` |
| 需授权 | 是 |

**Headers**

| Key | Value |
|---|---|
| Authorization | Bearer {登录返回的token} |

**响应示例**

```json
[
    {
        "course_id": "6720d5d5-c534-11f0-bbfe-d4939027e4ff",
        "progress": 0.75,
        "last_section_id": "811f387d-c534-11f0-bbfe-d4939027e4ff"
    }
]
```

---

## 9. AI 对话（无需登录，依赖 MiniMax）

**请求信息**

| 字段 | 值 |
|---|---|
| 请求地址 | `http://localhost:8081/api/chat` |
| 请求方法 | `POST` |
| Content-Type | `application/json` |

**Body (raw / JSON)**

```json
{
    "messages": [
        {
            "role": "user",
            "content": "请用一句话总结这门课程的核心内容。"
        }
    ]
}
```

**响应示例**

```json
{
    "content": "生产者消费者问题是操作系统进程同步与互斥的经典案例...",
    "role": "assistant",
    "success": true
}
```

> 此接口依赖 MiniMax 第三方服务，如 MiniMax 不可用会返回 `success: false`

---

## 常用 courseId 和 sectionId（从数据库查询）

| courseId | 课程名 |
|---|---|
| 6720d5d5-c534-11f0-bbfe-d4939027e4ff | 生产者消费者问题 |
| 764d1773-c52f-11f0-bbfe-d4939027e4ff | 进程同步互斥 |
| 8959e440-c534-11f0-bbfe-d4939027e4ff | 死锁 |
| ef0884f8-c52e-11f0-bbfe-d4939027e4ff | 进程管理 |

| sectionId | 所属课程 |
|---|---|
| 811f387d-c534-11f0-bbfe-d4939027e4ff | 生产者消费者问题 |
| 48d7547b-c52f-11f0-bbfe-d4939027e4ff | 进程管理 |
| 276ea3df-bfc7-11f0-a078-d4939027e4ff | AI 数字人操作系统课程 |
