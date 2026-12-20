---
name: devbox-coding-agent-deploy
description: Use on Mac (control plane: deploy/tunnel/verify/release 1x8 A800 DeepSeek Coding Agent) or on 3090 (consumer plane: connect to 127.0.0.1:18189, verify endpoints, switch traffic). Automatically selects actions based on current host.
---

# Devbox Coding Agent 固定部署与消费规程（Mac / 3090 双端通用）

本 Skill 固化「Baidu A800 推理部署 ↔ Mac 双段隧道 ↔ 3090 消费接入」全套契约，**先判断当前 Agent 所在主机位置，再只执行对应角色的操作**，无需每次两边反复对齐。

## 0. 位置判定（先确认我在哪台机器）

| 当前主机特征 | 角色 | 允许/负责的操作 |
| --- | --- | --- |
| macOS（`uname -s == Darwin`，存在 `/Users/zhouzihao/dev/devbox-ops`，可 `ssh devbox-zzh` 与 `ssh yons-3090-zhouzihao`） | **控制面（Mac）** | 队列审计、匿名提交 A800、BOS 拉权重、起 vLLM、管 `18189` 双段隧道、安全同步 API key 到 3090、验收与安全释放 |
| Linux 3090（存在 `/data/zhouzihao/zzh_ws`，主机为 `yons-3090` / 本地消费机） | **消费面（3090）** | 消费 `http://127.0.0.1:18189`、读取本地 key 文件、验证 `/health` 与 `/v1/messages`、切换业务流量（**不**直接操作 K8s/BOS） |

## 1. 固定契约（双端统一，不再协商）

| 项 | 固定值 |
| --- | --- |
| 3090 / Mac 本地端点 | `http://127.0.0.1:18189`（绕过代理：`--noproxy '*'` / `NO_PROXY=127.0.0.1,localhost`） |
| 支持接口 | `/health`、`GET /v1/models`、`POST /v1/chat/completions`、`POST /v1/messages`（Anthropic 协议） |
| Served Model Name | `deepseek-v4.1-flash` |
| 3090 API Key 文件 | `/data/zhouzihao/zzh_ws/adapters/3090/deepseek_api_key`（权限 `600`，**严禁打印/入库**） |
| 3090 端口分配边界 | `18189` = 本服务（DeepSeek Coding）；`18187` = Qwen4 双 A800 LB；`18180` = VLM；`18188` = 旧 Coding |
| BOS 官方权重 | `bos://shengshu-tjwj/test/m_796e7f85/`（476 GiB，官方原始权重） |
| A800 节点权重目录与端口 | `/var/tmp/m_796e7f85`（节点本地 NVMe，`chmod 700`，不占 `/home/zhouzihao` 1T 配额）；vLLM 监听 `:18089` |
| A800 运行时 | `devbox-zzh:/home/zhouzihao/.local/share/robouniverse-deepseek-1017/a800-sm80/.venv-cu130`（CUDA 13.0 + SM80） |
| Mac 状态文件 | `~/.cache/devbox-ops/deepseek_a800_state.env`（仅记录 Job/Pod/IP，不含密钥） |

---

## 2. 如果我在 Mac（控制面：部署与连接）

所有操作统一由 `/Users/zhouzihao/dev/devbox-ops/scripts/deploy_deepseek_a800.sh` 执行：

```bash
# 一键全新部署（审计 a800/aq 余量 -> 匿名提交 1x8 A800 -> BOS 拉权重 -> 起 vLLM :18089 -> 同步 key 到 3090 -> 建 18189 双段隧道 -> 3090 端到端验收）
bash /Users/zhouzihao/dev/devbox-ops/scripts/deploy_deepseek_a800.sh deploy

# 查看当前实例、隧道与 3090 /health 状态
bash /Users/zhouzihao/dev/devbox-ops/scripts/deploy_deepseek_a800.sh status

# 隧道断线幂等恢复（自动读状态文件中的 Pod IP，也可 --pod-ip <ip> 覆盖）
bash /Users/zhouzihao/dev/devbox-ops/scripts/deploy_deepseek_a800.sh tunnel up

# 仅同步 API key 到 3090（管道直传 + chmod 600，不回显）
bash /Users/zhouzihao/dev/devbox-ops/scripts/deploy_deepseek_a800.sh sync-key

# 仅跑 3090 端到端验收（/health, /v1/models, /v1/chat/completions, /v1/messages）
bash /Users/zhouzihao/dev/devbox-ops/scripts/deploy_deepseek_a800.sh verify

# 安全释放（先查 Volcano podgroup、停 18189 隧道、再删 PyTorchJob；禁止删除受保护常驻服务）
bash /Users/zhouzihao/dev/devbox-ops/scripts/deploy_deepseek_a800.sh release --yes
```

**Mac 侧安全红线**：
- 严禁在 K8s Job 名、YAML 或 Pod 启动参数中出现模型名或项目代号（脚本强制 `w<6hex>` + `exec sleep infinity`）。
- 队列无空闲节点时 `deploy` 默认中止避免抢占；确需排队时显式加 `--allow-queue`。
- 隧道在 macOS 上自动托管至 LaunchAgents（`com.zhouzihao.deepseek-a800-devbox` 与 `com.zhouzihao.deepseek-a800-3090`，`KeepAlive=true`, `ThrottleInterval=5`，日志在 `~/Library/Logs/deepseek-a800-{devbox,3090}.err.log`），断线 5 秒内自动自愈，并带 `-o IPQoS=none -o TCPKeepAlive=yes -o ExitOnForwardFailure=yes -o ServerAliveInterval=15 -o ServerAliveCountMax=3 -o ControlMaster=no -o ControlPath=none`。
- 每次 `deploy` / `release` 后，在 `/Users/zhouzihao/dev/devbox-ops/runs/YYYY-MM-DD.md` 追加留痕记录。

---

## 3. 如果我在 3090（消费面：验收与使用）

1. **确保 `127.0.0.1:18189` 未被本机其他进程占用**（原 Qwen4 LB 固定在 `18187`）。
2. **使用前先自检连通性与协议**（全程 `--noproxy '*'`，严禁打印 key）：
   ```bash
   # 1) 健康检查（无需 key，预期 HTTP 200）
   curl -sS --noproxy '*' -w "\nHTTP %{http_code}\n" http://127.0.0.1:18189/health

   # 2) 验证 Anthropic /v1/messages 端点
   python3 - << 'PY'
   import json, urllib.request
   key = open("/data/zhouzihao/zzh_ws/adapters/3090/deepseek_api_key").read().strip()
   opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
   body = json.dumps({
       "model": "deepseek-v4.1-flash",
       "max_tokens": 256,
       "messages": [{"role": "user", "content": "Reply OK"}],
   }).encode()
   req = urllib.request.Request(
       "http://127.0.0.1:18189/v1/messages",
       data=body,
       headers={
           "x-api-key": key,
           "Authorization": f"Bearer {key}",
           "anthropic-version": "2023-06-01",
           "Content-Type": "application/json",
       },
   )
   with opener.open(req, timeout=20) as r:
       print("HTTP", r.status, json.loads(r.read().decode()).get("content"))
   PY
   ```
3. **接入业务配置**：
   - `BASE_URL`: `http://127.0.0.1:18189`（OpenAI 客户端用 `http://127.0.0.1:18189/v1`；Anthropic / Claude 客户端用 `http://127.0.0.1:18189`）
   - `MODEL`: `deepseek-v4.1-flash`
   - `API_KEY`: 从 `/data/zhouzihao/zzh_ws/adapters/3090/deepseek_api_key` 读取
   - 代理设置：确保 `127.0.0.1` 不走本机代理
4. **3090 侧故障分界**：
   - `Connection refused` / 超时：说明 Mac 侧隧道断了或 A800 未起，直接通知 Mac 侧执行 `deploy_deepseek_a800.sh status` / `tunnel up` / `deploy`。
   - `HTTP 401`：说明 key 未同步或被覆盖，通知 Mac 侧执行 `deploy_deepseek_a800.sh sync-key`。
