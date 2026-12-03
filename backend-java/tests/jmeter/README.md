# 后端 JMeter 压测说明

本目录提供数字人学习平台后端的 `JMeter` 压测文件，覆盖以下核心接口：

- `POST /api/auth/register`
- `GET /api/courses`
- `GET /api/courses/{courseId}`
- `GET /api/digital-scripts?courseId=...`
- `POST /api/learning`
- `POST /api/learning/{courseId}/progress`
- `GET /api/learning`

`POST /api/chat` 依赖第三方 `MiniMax`，默认在测试计划中关闭，避免外部服务延迟干扰后端本身的性能判断。

## 文件说明

- `backend-api-performance.jmx`：主压测脚本
- `run-backend-api-test.ps1`：项目内一键运行脚本
- `export-jmeter-report-zh.ps1`：把 JMeter 英文结果导出为中文文件

## 启动前准备

1. 启动 MySQL，并确保后端配置中的数据库可访问。
2. 启动后端服务，默认地址为 `http://localhost:8081`。
3. 安装 Apache JMeter，建议 `5.6.x`。
4. 首次运行前，先做一轮小流量冒烟测试，确认接口状态码与返回结构稳定。

当前项目已经本地集成 `JMeter 5.6.3`，路径为：

- `tools/apache-jmeter-5.6.3`

因此你现在可以直接使用项目脚本运行，不需要再单独配置系统环境变量。

## 脚本特点

- 每个线程每轮都会自动生成唯一测试账号，避免注册接口因邮箱重复失败。
- 自动从课程列表提取第一个 `courseId`，再从课程详情中提取第一个 `sectionId`。
- 学习链路测试会自动携带 `Bearer Token`。
- 所有核心请求都带有 `200` 状态码断言。

## 可调参数

打开 `JMeter` 后，在测试计划 `测试参数` 中可修改：

- `protocol`：默认 `http`
- `host`：默认 `localhost`
- `port`：默认 `8081`
- `threads`：并发用户数，默认 `20`
- `ramp_up`：启动爬升时间，默认 `20`
- `loops`：每个线程循环次数，默认 `3`
- `connect_timeout`：连接超时，默认 `5000`
- `response_timeout`：响应超时，默认 `15000`

## 推荐测试步骤

### 1. 冒烟测试

用于先确认接口通不通、变量提取对不对。

- `threads=2`
- `ramp_up=2`
- `loops=1`

### 2. 基线性能测试

用于得到当前版本的基础性能指标。

- `threads=20`
- `ramp_up=20`
- `loops=5`

观察重点：

- 平均响应时间
- P90 / P95 响应时间
- 吞吐量
- 错误率

### 3. 压力测试

用于观察系统开始明显退化的拐点。

- `threads=50`
- `ramp_up=25`
- `loops=5`

### 4. 稳定性测试

用于观察较长时间运行时的资源与错误情况。

- `threads=20`
- `ramp_up=20`
- 将线程组改为按持续时间运行，例如 `30` 分钟

## GUI 运行方式

优先推荐直接使用项目脚本：

```powershell
powershell -ExecutionPolicy Bypass -File tests\jmeter\run-backend-api-test.ps1 -Gui
```

或者手动打开 JMeter 后：

1. `File -> Open`
2. 选择 `tests/jmeter/backend-api-performance.jmx`
3. 修改参数
4. 运行并查看 `Summary Report`、`Aggregate Report`

## 非 GUI 运行方式

优先推荐项目脚本：

```powershell
powershell -ExecutionPolicy Bypass -File tests\jmeter\run-backend-api-test.ps1
```

自定义参数示例：

```powershell
powershell -ExecutionPolicy Bypass -File tests\jmeter\run-backend-api-test.ps1 `
  -TargetHost localhost `
  -Port 8081 `
  -Threads 20 `
  -RampUp 20 `
  -Loops 5
```

脚本会自动在 `tests/jmeter/runs` 下生成：

- `results-时间戳.jtl`
- `results-时间戳-zh.csv`
- `report-时间戳/`

并在报告目录下额外生成：

- `statistics-zh.json`
- `statistics-zh.csv`
- `summary-zh.md`

如果你想直接调用底层 `jmeter.bat`，也可以使用下面的命令。

Windows 示例命令：

```powershell
jmeter.bat -n `
  -t tests\jmeter\backend-api-performance.jmx `
  -l tests\jmeter\results.jtl `
  -e -o tests\jmeter\report
```

如果 `jmeter.bat` 不在环境变量中，请使用项目内已安装路径：

```powershell
tools\apache-jmeter-5.6.3\bin\jmeter.bat -n `
  -t tests\jmeter\backend-api-performance.jmx `
  -l tests\jmeter\results.jtl `
  -e -o tests\jmeter\report
```

## 建议重点观察

- `GET /api/courses`：数据库读取性能
- `GET /api/courses/{courseId}`：课程详情与章节数据组装性能
- `GET /api/digital-scripts`：脚本查询性能
- `POST /api/learning`：写入和唯一约束冲突情况
- `POST /api/learning/{courseId}/progress`：高频学习进度更新性能

## 当前环境检查结果

在当前机器上，我已经确认：

- `Java 17` 可用
- `Maven 3.9.9` 可用
- `JMeter` 已安装到项目内 `tools/apache-jmeter-5.6.3`
- 本地 `8081` 端口未启动后端服务
- 本地 `3306` 端口当前未监听，数据库未启动

因此目前已经完成 `JMeter` 安装和项目接入，但还不能直接在本机执行完整压测，因为后端和数据库尚未启动。

## 后续建议

- 先启动 MySQL 和后端服务
- 启动后可直接运行 `tests/jmeter/run-backend-api-test.ps1`
- 先跑冒烟测试，再逐步提升并发
- 如果要测纯后端能力，保持 `POST /api/chat` 关闭
- 如果要测全链路 AI 场景，再单独开启 `POST /api/chat`
