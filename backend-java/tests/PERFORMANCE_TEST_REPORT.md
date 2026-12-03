# 性能测试报告

## 1. 测试工具

| 项目 | 说明 |
|------|------|
| 工具 | Apache JMeter |
| 版本 | 5.6.3 |
| Java 版本 | 17.0.1 |
| 操作系统 | Windows 10 |

## 2. 测试配置

| 参数 | 值 |
|------|-----|
| 协议 | HTTP |
| 主机 | localhost |
| 端口 | 8081 |
| 并发线程数 | 50 |
| 预热时间 | 30 秒 |
| 循环次数 | 3 |
| 连接超时 | 5000 ms |
| 响应超时 | 15000 ms |
| 测试时间 | 2026-04-16 21:03 |

## 3. 测试内容

测试文件：`tests/jmeter/backend-api-performance.jmx`

### 3.1 测试接口列表

| 接口 | 方法 | 说明 |
|------|------|------|
| `/api/auth/register` | POST | 用户注册 |
| `/api/courses` | GET | 获取课程列表 |
| `/api/courses/{courseId}` | GET | 获取课程详情 |
| `/api/digital-scripts` | GET | 获取数字人脚本 |
| `/api/learning` | POST | 加入学习 |
| `/api/learning/{courseId}/progress` | POST | 更新学习进度 |
| `/api/learning` | GET | 获取学习列表 |
| `/api/chat` | POST | AI 聊天（默认关闭） |

### 3.2 测试流程

1. 生成唯一测试用户
2. 用户注册并提取 token
3. 获取课程列表并提取课程 ID
4. 获取课程详情并提取章节 ID
5. 获取数字人脚本
6. 鉴权后：加入学习
7. 鉴权后：更新学习进度
8. 鉴权后：获取学习列表

## 4. 测试结果

### 4.1 总体结果

| 指标 | 值 |
|------|-----|
| 总请求数 | 1200 |
| 错误数 | 0 |
| 错误率 | 0% |
| 平均响应时间 | 16.24 ms |
| 中位数响应时间 | 5 ms |
| 最小响应时间 | 0 ms |
| 最大响应时间 | 605 ms |
| 90% 百分位 | 82 ms |
| 95% 百分位 | 86.95 ms |
| 99% 百分位 | 103.99 ms |
| 吞吐量 | 40.29 req/s |
| 接收速率 | 59.13 KB/s |
| 发送速率 | 11.46 KB/s |

### 4.2 各接口性能

| 接口 | 平均响应时间 | 中位数 | 最小 | 最大 | 90% | 吞吐量 |
|------|-------------|--------|------|------|-----|--------|
| POST /api/auth/register | 86.77 ms | 85 ms | 65 ms | 159 ms | 100 ms | 5.16/s |
| GET /api/courses | 3.00 ms | 3 ms | 1 ms | 8 ms | 4 ms | 5.19/s |
| GET /api/courses/{id} | 3.68 ms | 4 ms | 2 ms | 10 ms | 5 ms | 5.19/s |
| GET /api/digital-scripts | 2.47 ms | 2 ms | 1 ms | 10 ms | 3.9 ms | 5.20/s |
| POST /api/learning | 10.42 ms | 10 ms | 6 ms | 33 ms | 14 ms | 5.19/s |
| POST /api/learning/{id}/progress | 11.28 ms | 11 ms | 6 ms | 33 ms | 15 ms | 5.19/s |
| GET /api/learning | 7.67 ms | 8 ms | 4 ms | 26 ms | 10 ms | 5.19/s |

### 4.3 测试结论

- **错误率**：0%，所有接口均正常响应
- **响应时间**：GET 接口普遍在 10ms 以内，POST 接口在 15ms 以内，注册接口约 87ms
- **系统稳定性**：在 50 并发用户下系统运行稳定，无错误发生

## 5. 运行指令

### 5.1 命令行运行测试

```bash
cd tools/apache-jmeter-5.6.3/bin

# 运行测试（使用默认参数）
./jmeter.bat -n -t ../../tests/jmeter/backend-api-performance.jmx -l ../../tests/jmeter/runs/results.jtl -e -o ../../tests/jmeter/runs/report

# 运行测试（自定义参数）
./jmeter.bat -n -t ../../tests/jmeter/backend-api-performance.jmx -Jthreads=100 -Jramp_up=60 -Jloops=5 -l ../../tests/jmeter/runs/results.jtl -e -o ../../tests/jmeter/runs/report
```

### 5.2 参数说明

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `-Jprotocol` | 协议 (http/https) | http |
| `-Jhost` | 目标主机 | localhost |
| `-Jport` | 目标端口 | 8081 |
| `-Jthreads` | 并发线程数 | 20 |
| `-Jramp_up` | 预热时间（秒） | 20 |
| `-Jloops` | 循环次数 | 3 |
| `-Jconnect_timeout` | 连接超时（ms） | 5000 |
| `-Jresponse_timeout` | 响应超时（ms） | 15000 |

### 5.3 打开 HTML 报告

测试完成后，HTML 报告生成在 `tests/jmeter/runs/report` 目录，直接用浏览器打开 `index.html` 即可查看可视化报告。

## 6. 测试报告位置

- JTL 结果文件：`tests/jmeter/runs/results-20260416-210319.jtl`
- HTML 报告：`tests/jmeter/runs/report-20260416-210319/index.html`
- 统计数据：`tests/jmeter/runs/report-20260416-210319/statistics.json`
