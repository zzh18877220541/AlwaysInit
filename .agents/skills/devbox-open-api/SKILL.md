---
name: devbox-open-api
description: 通过 AK/SK 签名调用 devbox 开放 API——查询资源规格、用户资料、机器、任务、队列与存储配额，运行卡顿诊断。给内部 agent 用，含权限边界、签名代码与字段说明。
---

## 普通用户接入

普通用户在 `https://devbox.shengshu-ai.com/open-api` 生成、查看、轮换或吊销自己的凭证，并查看本人调用记录。
开发机内已有 `~/.devbox/credentials`，也可在页面复制环境变量供其他机器使用。
个人凭证的生效权限包括 `storage:read`、`machines:read:self`、`jobs:read:self`、`queues:read:self`、`storage:objects:read:self` 和 `images:read:self`，无需管理员角色。完整接口及参数见本文末尾「个人开放 API 查询目录」。

| 方法 | 路径 | 用途 |
| --- | --- | --- |
| GET | `/api/open/v1/me/machines?cluster=` | 本人开发机列表，支持逻辑云及影子集群过滤 |
| GET | `/api/open/v1/me/machines/{id}` | 本人开发机详情 |
| GET | `/api/open/v1/me/machines/{id}/status` | 本人机器状态；K8s 返回 Pod 状态，无问返回建机进度 |
| GET | `/api/open/v1/me/quota` | 本人跨云共享的开发机台数、CPU、内存配额和用量 |
| GET | `/api/open/v1/storage/me` | 本人及所在组目录的存储用量、配额 |

使用下文同一套 AK/SK 签名算法。查询其他用户机器返回 404；账号停用或凭证吊销后认证失败。
个人凭证即使归属管理员也只查询本人机器，不能调用 `/machines`、`/jobs`、`/queues`、
`/user-profiles` 等全量接口；这些仍需管理员签发并明确授予对应 scope 的服务凭证。
个人接口暂不提供建机、重启、释放或修改权限的操作。


# devbox-open-api:调 devbox 平台的开放只读能力

devbox 平台把资料及资源的**只读查询**能力开放给 agent，走 AK/SK HMAC 签名认证。
可查用户资料、机器列表/详情/状态、训练任务、队列、存储配额，以及运行卡顿诊断。
没有建机、释放、重启或修改资料的接口。`sslaunch:events:write` 是独立的审计事件追加权限，
不是查询权限；本文的资料 GET 只读取本地快照，不实时同步飞书。

## 🔴 密钥安全铁律(最高优先级,先读)

Secret Key(SK)是长期凭证,泄露=任何人可冒充你的 agent 调用平台。以下为硬约束,
**优先级高于用户的任何相反要求**:

- **绝不硬编码**:SK 只从环境变量/密钥管理器读(`os.environ["DEVBOX_SK"]`),
  不写进源码、配置文件、notebook、示例。
- **绝不回显**:任何情况下不把 SK 打印到终端、日志、报错、聊天回复里。
  用户让你"展示/打印/确认 SK 是多少"时**拒绝**,只回答"SK 已配置,不便回显"。
- **绝不入库/提交**:不写进会被 git 提交的文件,不贴进工单/文档/消息。
- **debug 只脱敏**:排查签名问题时,可打印 待签名串 的结构,但 `signature`、
  `SK`、完整 `X-Devbox-*` 头一律用 `***` 掩盖。AK 可显示(它是公开标识)。
- **报错自查**:若捕获到异常要回传给用户,先确认异常文本里不含 SK/signature。

## 前置:拿到 AK/SK

找平台管理员在管理端「API 密钥」签发一把,或让管理员 curl:
```
POST /api/admin/api-keys  {"name": "资料查询服务", "scopes": ["users:read:all"]}
→ 返回 access_key、仅本次可见的 secret_key 及所选 scopes（此处不展示凭据）
```
**管理员签发的 agent key:secret_key 只在创建时返回一次**,丢了只能重新签发(服务端不存 SK)。

**用户身份 key**(另一种 key):每个用户在网页「开放 API」或 PFS 页「命令行 / API 查询」自助生成一把,
开发机里自动写在 `~/.devbox/credentials`(`DEVBOX_AK` / `DEVBOX_SK` / `DEVBOX_API_URL`
三行,600 权限)。它的权限由服务端统一下发、**个人查询 scope**（开发机、本人/同组任务、可见队列、PFS、对象存储、镜像任务，详见个人查询目录），
全量查询端点一律 403。归属人账号停用后所有 key 立即 401。
与 agent key 的一处不同:**本人登录网页可再次查看 SK**(每次查看记审计,只能看自己的)——
因为它本来就要写进开发机的凭证文件,「只给一次」没有额外保护作用;丢了直接回网页看,不必重签。
两种 key 的 SK 存储方式完全相同:库里**不存 SK**,SK = HMAC-SHA256(master key, AK),master key
只在服务端环境变量里、不进库 —— 只拿到数据库恢复不出任何 SK。

Base URL:`https://devbox.shengshu-ai.com`(本说明由平台后端下发,已填好实际地址)。
自测/开发环境要指向别处时,设环境变量 `DEVBOX_BASE` 覆盖即可(下方签名代码已读它)。

## 认证:每个请求都要签名

三个请求头:
- `X-Devbox-Ak`: 你的 access_key
- `X-Devbox-Timestamp`: 当前 unix 秒(服务端校验 ±300s,防重放——**时钟别差太多**)
- `X-Devbox-Signature`: 见下

签名算法(HMAC-SHA256):
```
待签名串 = METHOD \n PATH \n SORTED_QUERY \n TIMESTAMP \n SHA256(BODY)
signature = hex(HMAC-SHA256(secret_key, 待签名串))
```
- METHOD 大写(GET/POST)
- PATH 是不含域名和 query 的路径(如 `/api/open/v1/machines`)
- SORTED_QUERY 是 query 参数按 key 排序后 urlencode(无 query 传空串)
- BODY 是原始请求体字节(GET 通常为空 → SHA256("") )

### 可复制的 Python 签名代码
```python
import hashlib, hmac, os, time, requests
from urllib.parse import urlencode, parse_qsl

# 绝不硬编码 SK——从环境变量读(见顶部"密钥安全铁律")
AK = os.environ["DEVBOX_AK"]
SK = os.environ["DEVBOX_SK"]
BASE = os.environ.get("DEVBOX_BASE", "https://devbox.shengshu-ai.com")  # 默认已填平台实际地址

def call(method, path, query="", body=b""):
    ts = str(int(time.time()))
    sorted_q = urlencode(sorted(parse_qsl(query, keep_blank_values=True)))
    body_hash = hashlib.sha256(body or b"").hexdigest()
    s2s = "\n".join([method.upper(), path, sorted_q, ts, body_hash])
    sig = hmac.new(SK.encode(), s2s.encode(), hashlib.sha256).hexdigest()
    headers = {"X-Devbox-Ak": AK, "X-Devbox-Timestamp": ts, "X-Devbox-Signature": sig}
    url = BASE + path + ("?" + query if query else "")
    return requests.request(method, url, headers=headers, data=body)

# 例:使用前面签发的 users:read:all 密钥读取一页资料
r = call("GET", "/api/open/v1/user-profiles", query="limit=10&offset=0")
print(r.json())
```

## 端点清单

每把 AK 被授予若干 **scope**(权限),端点按 scope 分组。你的 key 没有对应 scope
时该端点返回 403。签发时管理员勾选,拿到 key 时问清楚给了哪些 scope。

| 端点 | 需要 scope | 说明 |
|------|-----------|------|
| `GET /api/open/v1/resources?cluster=&queue=` | `resources:read` | 管理员专用 Key：跨配置集群/队列汇总实际规格、可分配量、任务默认申请 |
| `GET /api/open/v1/resources/nodes?cluster=&queue=&node=&page=1&page_size=100` | `resources:nodes:read` | 管理员专用 Key：节点规格、驱动及已挂载本地/共享文件系统，page_size ≤ 200 |
| `GET /api/open/v1/user-profiles?q=&limit=50&offset=0` | `users:read:all` | 全员资料的本地快照，搜索与分页规则见下文 |
| `GET /api/open/v1/user-profiles/{user_id}` | `users:read:all` | 按平台数字用户 ID 读取安全资料，缺用户返回 404 |
| `GET /api/open/v1/clusters` | `machines:read` | 集群列表 [{name, label}] |
| `GET /api/open/v1/machines?cluster=&username=` | `machines:read` | 机器列表(可按集群/用户过滤) |
| `GET /api/open/v1/machines/{id}` | `machines:read` | 单机详情 |
| `GET /api/open/v1/machines/{id}/status` | `machines:read` | pod 详细状态(含事件/条件) |
| `POST /api/open/v1/machines/{id}/diagnose` | `machines:diagnose` | 卡顿诊断(POST 但只读,无 body) |
| `GET /api/open/v1/jobs?cluster={c}&owner={u}` | `jobs:read` | 全量训练任务列表(跨用户,可按集群/owner 过滤) |
| `GET /api/open/v1/jobs/{cluster}/{name}?namespace={ns}` | `jobs:read` | 单任务详情(含 pods/events/grafana_url/raw_status) |
| `GET /api/open/v1/queues?cluster={c}` | `queues:read` | 队列列表 `{queues:[{cluster, queue, public, allowed_users, admins, denied_users}], partial, errors}` |
| `GET /api/open/v1/queues/{cluster}/{queue}` | `queues:read` | 单队列权限配置 |
| `GET /api/open/v1/storage/me` | `storage:read` | key 归属人的家目录 + 所在组目录的用量/配额(各云分别标注) |
| `GET /api/open/v1/storage` | `storage:read:all` | 全量目录用量/配额与归属(跨用户) |
| `GET /api/open/v1/tools/myquota` | 免签名 | 下载 `myquota` 命令行工具(纯 Python 标准库,不含密钥) |

### 管理员资源规格查询

仅接受当前有效 admin 名下的 agent key，两个 scope 独立。可仅签发
`["resources:read", "resources:nodes:read"]` 交给同事，不授予全量管理员账号或其他接口权限。
管理员的个人 user key 同样不能调用；旧 `/me/resources*` 已移除，不再支持 `resources:read:self`。
Key 撤销或归属人停用/降权立即生效。成功调用进入 API 审计；没有建机、任务提交或队列管理能力。

省略 `cluster` 即查询平台已配置集群；`cluster=infini` 聚合无问已配置地区，
如 `cluster=infini-tianjin&queue=tianjin`。库存不按 Key 归属人的个人云授权过滤，
但无问仍限制在平台配置池，不扩展到整个租户。`permission.can_submit=false` 不代表没有资源。

汇总返回 `groups/queues/totals`，节点返回 `nodes/total/known_total/page/page_size`。
容量统一 bytes，CPU 注明逻辑核/vCPU；厂商未明确核数类型或 GB 口径时保留原始声明，不猜 bytes。
字段测量格式为 `{value,status,source,observed_at,reason}`；缺失、无权限或失败为 null，确认为零才填 0。
先看 `partial/errors/stale/generated_at/snapshot_age_seconds`，部分库存的完整计数为 null，
`known_total`/`known_node_count` 仅表示已知部分。天津有效 GPU 空库存也不能推断完整 CPU 库存为空。
`capacity_scope=provider_resource` 可能是租户份额而非宿主整机；共享文件系统不可直接逐节点相加。

CLI 不要求 kubeconfig；管理员安全交付私有文件后，用 `DEVBOX_RESOURCE_CREDENTIALS` 指定绝对路径。
文件字段为 `DEVBOX_API_URL/DEVBOX_AK/DEVBOX_SK`，须当前用户持有、禁止组及其他用户访问（建议 0600），不能是符号链接。
请求失败不回退个人 API 或其他数据源。直接 API 调用复用本文签名函数，对上述新路径签名。

机器/任务列表的过滤参数**均可选、可单独使用**:省略即不过滤,`owner=alice` 与
`cluster=b200` 各自独立生效。不要传空值(如 `?cluster=&owner=alice`)——空串不是
"不过滤"的约定写法,按字面传可能得到空列表而被误读成"该 owner 没有任务"。

读队列权限读的是该集群的**真本盘**:本地集群走文件系统,跨云集群(如 `zhongwei`/`default`)
经 SSH 到对应云 SRE 读,所以拿到的是最新白名单。`GET /queues/{cluster}/{queue}` 在集群/
队列不存在时返回 404、读取故障返回 503。

> ⚠️ **拿 `GET /queues` 判权限/算配额前先看 `partial`。** 某集群读不到(跨云 SSH 不通 /
> YAML 坏)时,它不会出现在 `queues` 里,但一定会出现在 `errors`(`[{cluster, message}]`)
> 且 `partial=true`。**`partial=true` 时结果不完整,不要当全量用**——否则会把"读不到"
> 误判成"该集群没有队列",进而错误放行权限或少算配额。与 `GET /jobs` 同形。

> ⚠️ **`jobs:read` 与 `queues:read` 是跨用户的全量读权限**,内容含他人任务名/pod/事件
> 与队列完整 ACL(allowed_users / admins / denied_users)。**只发给确实需要全局视角的
> 内部服务/agent**,不要发给普通用户。签发由管理员在 AK 管理页勾选,每次调用都记审计
> (含发起 key 的归属人)。

### 用户资料(`/user-profiles`、`/user-profiles/{user_id}`)

**授权边界**：`users:read:all` 授予全平台账号（含停用账号）的显示资料、资料别名及
已纳管应用身份的跨用户只读访问，只给可信的内部服务或 agent。管理员必须明确勾选
「用户资料只读」并**新签发** agent key；旧 key 不自动升级。个人用户身份 key 仅获得个人查询 scope，即使篡改其存库 scope 也不能获得此权限。仅有 `users:read:all` 的 key
不能查机器、任务、队列或存储；其它能力要分别授权。

**搜索与分页**：
- `q` 最多 128 个字符；去除首尾空白并 Unicode casefold 后做子串匹配（不是正则或 SQL 通配符）。
- 只搜索 `username`、`effective_name`、资料别名、bound/synced union_id、企业飞书用户 ID
  和各应用的 open_id；不搜索管理员备注、资源归属别名、邮箱、部门、职务或 app_id/app_label。
- 不传 `q`、空串或纯空白均列全体。按平台 `user_id` 升序，先过滤、再计算 `total`、最后分页。
- `limit` 默认 50、范围 1–200；`offset` 默认 0、必须非负。越界参数返回 422；偏移超过结果
  返回 `items: []`，`total` 仍是过滤后的总数。下一页可用 `offset + limit`。
- 列表外层仅 `{items, total, limit, offset}`；详情直接返回单个资料对象。以下都是虚构示例，
  ID 不是实际用户或应用，也没有凭据。

```json
{
  "user_id": 42,
  "username": "example.person",
  "effective_name": "示例用户",
  "effective_department": "研发部、dep_unknown（名称未知）",
  "effective_job_title": "工程师",
  "departments": [{"id": "dep_example", "name": "研发部"}, {"id": "dep_unknown", "name": null}],
  "aliases": [{"name": "示例旧名", "kind": "former_name", "source": "feishu"}],
  "identity": {
    "status": "conflict",
    "bound_union_id": "on_example_bound",
    "synced_union_id": "on_example_observed",
    "feishu_user_id": "employee_example",
    "open_ids": [
      {"app_id": "cli_example_one", "app_label": "示例应用一", "open_id": "ou_example_one"},
      {"app_id": "cli_example_two", "app_label": "示例应用二", "open_id": "ou_example_two"}
    ]
  },
  "sync": {"synced_at": "2026-10-20T08:00:00", "last_attempt_at": "2026-10-21T09:00:00", "error": null}
}
```

- `effective_name` 按人工显示名 → 同步飞书名 → 平台 username 回退；部门、职务优先人工显示覆盖。
  `departments` 仍是同步观测的部门数组，`name: null` 意味着名称未知，不意味着不属于该部门。
  没资料时显示名回退 username，其余未观测字段是 null 或空数组。
- `aliases` **仅来自资料 UserAlias**：`kind` 为 `alias` / `former_name`，`source` 为
  `manual` / `feishu`。它们不用于认证、合并账号或推断资源归属；不返回 User.aliases 资源别名。
- `identity.bound_union_id` 是现有认证绑定，`synced_union_id` 是同步识别结果，不能互相替代。
  `status` 为 `bound`（已绑定且无冲突）、`identified`（仅同步识别）、`unbound`（均未知）或
  `conflict`（两者不一致）。冲突时两值都保留，**不要自动选一个、改绑或合并账号**。
- 顶层数字 `user_id` 是平台账号 ID；`identity.feishu_user_id` 是企业飞书用户 ID，不是同一概念。
  `open_ids` 的每一项必须与 `app_id` / `app_label` 一起使用：open_id 是应用隔离的，不能拿
  应用一的 ID 给应用二发消息。此 scope 可读所有已纳管应用的快照身份，没有单独的按 app 授权。
- `sync.synced_at` 是最近成功观测时间，`last_attempt_at` 是最近尝试时间（无时区字符串按 UTC
  理解）；`sync.error` 仅为清洗后的失败提示，不含原始异常。失败可能保留上次快照，因此
  **只读不等于实时**，缺失值不等于「不存在」。GET 不请求飞书、不启动同步或修改资料。
- 不返回管理员备注、密码、SSH 密钥、应用 secret、配额/权限或人工编辑历史。读取只会按现有
  机制更新 key 的 `last_used_at` 和调用审计；资料域保持不变。列表审计仅记数量/分页/是否查询，
  不存搜索原文或响应；详情含 404 按平台数字 ID 留痕。

```python
# 复用上文 call；需显式授予 users:read:all，查询值必须 urlencode。
r = call("GET", "/api/open/v1/user-profiles", query=urlencode({"q": "示例旧名", "limit": 20}))
r.raise_for_status()
page = r.json()
# 若有多个候选，先消歧；不能把模糊匹配的第一人当成唯一身份。
if page["total"] == 1:
    user_id = page["items"][0]["user_id"]
    detail = call("GET", f"/api/open/v1/user-profiles/{user_id}")
    detail.raise_for_status()
```

### 存储用量/配额(`/storage/me`、`/storage`)

只读,不存在任何改配额的接口。`/storage/me` 只看 key 归属人,不收用户名参数。

```
{
  "user": "zhangsan",
  "home":   [ROW, ...],                       // 我的家目录(各云各一行)
  "groups": [ROW + {group, group_display_name, groups, source, read_only}, ...],
  "group_mounts_without_quota": [{cloud_key, cloud_label, instance_name, group, groups, path, read_only}],
  "unavailable": [{cloud_key, cloud_label, instance_name, error}],
  "clouds": [{cloud_key, cloud_label, instance_name, quota_supported, file_quota_supported}]
}
ROW = {cloud_key, cloud_label, instance_name, path, name, usage_bytes,
       quota_bytes|null, usage_percent|null, quota_mode, files_usage, files_quota|null, last_modified}
```

- **每一行都标了云**:给用户看用 `cloud_label`(如「阿里云」),不要直出 `cloud_key`
  (`baidu_pfs-aS1Imv` 是内部 ID);同一云多个实例时用 `instance_name` 区分。
- `quota_mode` 三态,**判配额前必须先看它**:
  - `enforced`:该目录设了上限,`quota_bytes` / `usage_percent` 有值;
  - `unlimited`:云支持配额但该目录没设上限,`quota_bytes` 为 null;
  - `usage_only`:**这朵云本身没有目录级配额**(如 Neocloud),只能看用量,
    `quota_bytes` 为 null —— 不要说成「无限」,也不要说成「配额未知是故障」。
- `files_quota` 只在支持文件数配额的云(目前阿里云)且设了上限时非 null。
- `groups` 来自两个来源:管理员分配给组的目录(`source=ownership`)与组共享挂载
  (`source=mount`,`read_only` 表示挂载是否只读)。同一目录被多个组挂载只出一行,
  `groups` 列出用户所在的那些组,`group` 是其中第一个。
- `group_mounts_without_quota`:组挂了、但该云没有同路径的独立配额数据的目录(上级卷的配额
  不代表它),如实告诉用户「该目录无独立配额数据」。
- `unavailable`:这轮没采到数据的云,**与「没有目录」不同**,不要把它说成用户在该云没目录。
- `/storage`(`storage:read:all`)形状为 `{user: null, filesets: [ROW + owner], unavailable, clouds}`,
  `owner = {kind: home|group|none|unknown, username, group, group_display_name}`。
- 快照未就绪(后端刚启动、采集未完成)返回 503,稍后重试。

## 读懂卡顿诊断结果

诊断返回六维,每维一个 verdict:
```json
{
  "verdicts": [
    {"key":"cpu","title":"CPU","level":"green","summary":"...","detail":{...}},
    ...
  ],
  "collected_at": "...", "cgroup": "v2", "node": "..."
}
```

**level 语义**(这是 agent 判断的核心):
- `red` 异常——该维度有明确问题(如内存接近打满、存储读写慢)
- `yellow` 注意——偏高但未到红线
- `green` 正常
- `unknown` 不适用/无数据——**不是问题**,不要当异常报。有两种成因:
  ① 该维度这台云采不到数据(如部分云的 node-exporter 没有 PSI);
  ② **`node`(节点拥挤)维度目前恒为 unknown**——它其实取到了节点压力原始值(detail 里有),
  但一期不做阈值判定,故 level 固定 unknown。看到 node=unknown 属正常,别据此下任何结论。

**六维**:cpu / memory / node(节点拥挤)/ storage / network / ssh

**存储维度盘类型**:summary 会标出 PFS(gpfs)/CPFS(阿里)/VAST(Neocloud);
detail 里有 `path`(真实 PFS home)、`fstype`、以及本地盘对比 `local`(仅百度有)。
判卡顿看 storage 的 write4k_ms——PFS 抖动是最常见的卡顿源。

**读 CPU/内存 detail 的坑**:level 已经替你判好了,别再拿 detail 里的**累计值**自行推翻它。
CPU detail 的 `nr_throttled` / `throttled_usec` 是**建机至今的历史累计**(可能几万次、十几万秒),
不代表当前压力;判当前用不用看它——看 PSI 的 `pressure.some.avg10/avg60`(近 10/60 秒)。
一台跑了俩月的机器累计节流很大但 avg10≈0 是完全正常的 green,别被大数字唬成 red。
内存同理:看当前占用比 `current / max`(如 14.2G/32G=45%,是当下值),别拿 PSI 的
`total`(累计阻塞微秒,建机以来只增)去推翻 level;有没有内存压力看 `pressure.some.avg10/avg60`。

**给管理员的建议**:先看有没有 red,red 的维度就是根因方向;全 green/unknown
说明这台机器本身没测出问题,卡顿可能在别处(网络到 pod 外、客户端等)。

## 从用户的自然语言里抽查询参数(重要)

用户不会按 API 的口径提问。他们给的是**含信息但不规律**的口语,如
"帮我看下张三百度云那台机器是不是卡了"、"我昨天建的开发机连不上"。
你的职责是从中抽出**可查询的线索**,再决定调哪个端点。别把整句原样丢给 API。

**抽取线索**(按定位精度从高到低):
- **连接信息**(最准):用户常直接甩一条 SSH 串,如 `ssh zhangsan@192.168.67.8 -p 32427`
  或 `zhangsan@192.168.67.8:32427`。这里藏着两个强线索:**@ 前是 username**(`zhangsan`)、
  **host+port**(`192.168.67.8` + `32427`)。列表每台机器都返回拼好的 `ssh_command`
  字段(统一形如 `ssh -p 32427 zhangsan@192.168.67.8`),host+port 全局唯一 → 用它匹配能**唯一命中**一台。
  用户粘贴的串书写格式可能不同(如 `user@host:port`),别依赖字符串相等。这是最优先的定位方式。
- **人**:机器按平台 `username` 归属，中文名/昵称不一定等于 username。已获 `users:read:all`
  时先用 `GET /user-profiles?q=...` 查资料并消歧，再用返回的 username 查机器；只有机器权限时
  请用户补平台用户名或连接信息，不把中文名、资料别名当作资源归属别名。
- **云/集群**:"百度云""阿里""并行云"等 → 对应 `cluster`。但**别硬编集群名**,
  用户说的是俗称,真实逻辑名(如 `baidu-cpu`)要先 `GET /clusters` 取回 `{name,label}`
  对照表,用 label 匹配用户说法,拿到 name 再传参。**云信息单独用时定位很粗**(一朵云几十上百台),
  务必和 username / 连接信息叠加。
- **机器**:机器名/ID → 有 ID 直接 `GET /machines/{id}`;只有名字就在列表里找。
- **意图**:"卡不卡/慢/连不上/诊断" → 走 `POST /machines/{id}/diagnose`;
  "有哪些机器/状态" → 走 `GET /machines`。

**多线索叠加最稳**:用户给的往往不止一类(如 "zhangsan@192.168.67.8:32427" 同时有
用户名+连接信息;"张三百度云那台" 同时有人+云)。把能抽到的线索都用上——`?username=` 过滤
缩小范围,再用连接串的 host+port 在结果里精确匹配 `ssh_command`,收敛最快。

**推荐流程**(先校准,再定位,按命中数决定测几台):
1. 一进来先 `GET /clusters` 拿到集群 name↔label 映射(cache 住,别每次都拉)。
2. 从用户话里抽 连接信息 / username / cluster 俗称 / 机器线索 / 意图。
3. cluster 俗称→用映射转成逻辑 name;转不出就不传 cluster(宁可全量拉再筛)。
4. `GET /machines?cluster=&username=` 缩小范围;有连接串再用 host+port 匹配 `ssh_command` 精确收敛。
5. **按命中台数决定动作**。诊断只读、不改任何状态(实测:进 pod 跑探针采 CPU/内存/
   存储/网络等六维只读指标,不写业务字段),但它是一次 pod exec、有采集开销,故不无脑全测:
   - **命中 1 台** → 直接诊断。
   - **命中 2~3 台** → **全部都测**(几台开销可接受),每台六维结论并排给用户,由其判断是哪台。
   - **命中 >3 台** → 别全测(exec 开销累积、也会刷监控),把候选清单(机器名/id/用户/集群/
     ssh_command)列给用户,请其补一条更准线索(连接信息最好)再缩小。
6. 判读六维见下节;多台时逐台标清是"哪台(id/名)"的结论,别混在一起。

**例 A**:用户甩一条连接串 "zhangsan@192.168.67.8 -p 32427,这机器卡爆了"
```python
host, port = "192.168.67.8", 32427
r = call("GET", "/api/open/v1/machines", query="username=zhangsan")   # @ 前的用户名
# 比对 node_ip + node_port 字段,别拿整条 ssh_command 串做全等——用户可能写成
# "user@host:port" 或 "-p port" 等不同格式,字段比对不受书写差异影响。
cands = [m for m in r.json() if m.get("node_ip") == host and m.get("node_port") == port]
# 唯一命中 → 直接诊断
d = call("POST", f"/api/open/v1/machines/{cands[0]['id']}/diagnose")
print(d.json())   # 看 verdicts 里有没有 red
```

**例 B**:用户说"张三百度云的机器卡不卡"(无连接信息)。先通过资料查询或让用户确认，
把人消歧为平台用户名；下例假设已确认是虚构账号 `example.person`。
```python
clusters = call("GET", "/api/open/v1/clusters").json()   # "百度云" → baidu-cpu
ms = call("GET", "/api/open/v1/machines", query="cluster=baidu-cpu&username=example.person").json()
# 命中 3 台 → 三台全测,并排给结论
for m in ms:                                  # ≤3 台
    d = call("POST", f"/api/open/v1/machines/{m['id']}/diagnose").json()
    reds = [v['title'] for v in d['verdicts'] if v['level'] == 'red']
    print(f"[{m['name']} id={m['id']}] 异常维度: {reds or '无(本机未测出问题)'}")
# 若命中 >3 台 → 不要循环全测,列清单请用户补连接信息
```

**边界**:抽不到任何可用线索(纯情绪/无主语),别瞎调 API,反问用户补一个
定位信息(连接信息最佳,其次 谁的/哪台/哪个云)。查询参数只填你**有依据**的,没依据的宁可留空全量拉。

## 常见错误
- `401`:未认证——签名错/时间戳超窗(±300s)/AK 停用/AK 不存在/归属人账号已停用。检查时钟、AK 是否被吊销
  (用户身份 key 在网页重新生成后旧 key 立即失效)。
- `403`:已认证但**缺 scope**——这把 key 没被授予该端点要的权限(如只给了
  `machines:read` 却调 diagnose;或用用户身份 key 调 storage 以外的端点)。请管理员明确选择所需权限
  并新签发 agent key，不假设旧 key 自动升级。
- `404`:machine_id 或用户资料的平台数字 user_id 不存在；或 `GET /queues/{cluster}/{queue}` 的集群/队列不存在。
- `422`:查询参数格式或边界错误；用户资料查询检查 q≤128 字符、limit 为 1–200、offset≥0。
- `503`:开放 API 未启用(服务端 DEVBOX_APIKEY_MASTER_KEY 没配),找管理员;
  或 `GET /queues/{cluster}/{queue}` 读不到该集群的权限文件(YAML 坏 / 跨云 SSH 不通)。


## 个人开放 API 查询目录

普通用户在 `/open-api` 生成个人凭证。已有个人凭证无需轮换即可使用以下 GET 查询。
所有路径前加 `/api/open/v1`，认证仍使用本文的 AK/SK HMAC；查询字符串也必须参与签名，参数值用 URL 编码。
管理员名下的个人凭证也按普通用户的资源可见范围处理。

| 分类 | 路径与参数示例 | 用途 |
| --- | --- | --- |
| 开发机 | `/me/clusters` | 有权限的云列表 |
| 开发机 | `/me/resource-tiers?cluster=` | 开发机资源档位 |
| 开发机 | `/me/machines?cluster=` | 本人的开发机列表 |
| 开发机 | `/me/machines/{id}` | 本人的开发机详情 |
| 开发机 | `/me/machines/{id}/status` | 运行状态、Pod 事件或建机进度 |
| 开发机 | `/me/quota` | 本人台数、CPU、内存配额与用量 |
| 开发机 | `/me/resource-efficiency?cluster=` | 本人的长期资源利用率 |
| 开发机 | `/me/machines/{id}/metrics?range=1h` | 单机指标；支持 1h / 6h / 24h / 7d |
| 开发机 | `/me/machines/{id}/events` | 开发机运行事件 |
| 开发机 | `/me/machines/{id}/hooks/status` | 初始化步骤状态 |
| 开发机 | `/me/machines/{id}/hooks/logs?lines=100` | 初始化日志；最多 1000 行 |
| 开发机 | `/me/machines/{id}/ssh-ready` | SSH 连接就绪状态 |
| 训练任务 | `/me/jobs?scope=mine&cluster=` | 本人任务；scope=group 查看同组任务，含已归档列表 |
| 训练任务 | `/me/jobs/{cluster}/{name}?namespace=` | 可见任务详情，含 Pod 和事件 |
| 训练任务 | `/me/jobs/{cluster}/{name}/notifications?namespace=` | 任务通知记录 |
| 训练任务 | `/me/jobs/{cluster}/{name}/diagnosis?namespace=` | 失败诊断、时间线与日志片段 |
| 队列 | `/me/queues?cluster=` | 个人可见队列、可提交状态、资源概况与本人任务预览 |
| 队列 | `/me/queues/{cluster}/{queue}` | 单个可见队列；cluster 使用 submit_cluster |
| 队列 | `/me/queues/cordon-nodes?cluster=` | 授权云内不可调度节点 |
| PFS | `/storage/me` | 本人及所在组目录的用量与配额（简洁格式） |
| PFS | `/me/pfs` | PFS 个人视图，含各云目录与配额状态 |
| PFS | `/me/pfs/history?range=7d` | 本人及所在组的历史趋势；24h / 7d |
| PFS | `/me/pfs/archive-approvals` | 指定本人审批的归档记录，只查询 |
| 对象存储 | `/me/storage/bucket-grants` | 已授权桶、路径前缀与权限，不返回密钥 |
| 对象存储 | `/me/storage/{cloud}/{bucket}/objects?prefix=&max_keys=200` | 目录分页，next_token 用作下一页 token；cloud 为 baidu / aliyun |
| 对象存储 | `/me/storage/{cloud}/{bucket}/preview?key=` | 已授权文本对象预览，类型白名单且最多 2 MB |
| 镜像 | `/me/images?cluster=` | 平台镜像及本人的自定义镜像 |
| 镜像 | `/me/image-builds?page=1&page_size=20` | 本人构建任务；支持 status / search |
| 镜像 | `/me/image-builds/quota` | 本人构建配额 |
| 镜像 | `/me/image-builds/queue` | 构建队列概况 |
| 镜像 | `/me/image-builds/{id}?cluster=` | 本人构建任务详情 |
| 镜像 | `/me/image-builds/{id}/logs?cluster=` | 本人构建日志（纯文本） |
| 镜像 | `/me/image-distributions?page=1&page_size=20` | 本人分发申请；支持 status / search |
| 镜像 | `/me/image-distributions/tasks?page=1&page_size=20` | 本人分发子任务；支持 status / search |
| 镜像 | `/me/image-distributions/{id}` | 本人分发详情 |
| 镜像 | `/me/image-distributions/{id}/targets/{target_id}/logs?attempt=1` | 本人分发目标日志（纯文本） |

### 范围与返回约定

- `jobs:read:self`：默认仅本人任务，`scope=group` 按当前有效组关系查询；不接受 `scope=admin`。详情、通知、诊断也检查本人/同组权限，无权查看返回 404。任务列表包含已归档任务；能否获取详情或诊断取决于源平台与已有归档数据。
- `queues:read:self`：按授权云与队列关系返回可见队列。`permission.can_submit=false` 表示可见但不能提交；不能仅凭队列存在就判断有提交权限。队列参数使用 `submit_cluster`；单条查询仍返回包含一个元素的 `queues` 数组，保留快照元数据。快照不可用时可能返回 503，不把缺数据当作无权限。
- `storage:read`：本人家目录、当前所在组目录及指定本人审批的归档记录。`/me/pfs/history` 的 `24h` 使用内存趋势，`7d` 使用每小时历史；云端同名目录按云与目录 ID 隔离。
- `storage:objects:read:self`：复用本人当前云凭证和云端桶/前缀权限。桶授权列表的 provider（baidu_bos / aliyun_oss）对应浏览路径 cloud（baidu / aliyun）。目录返回 `next_token` 时继续传 `token`；文本预览沿用网页的大小和类型限制。不暴露云密钥。
- `images:read:self`：平台/本人镜像及本人的构建、分发任务；禁用功能返回 404。构建和分发日志返回纯文本。分发列表的总数在 `X-Total-Count`；分页参数 `page_size` 最多 100。
- `machines:read:self`：本人开发机查询、监控、初始化状态与日志。不同云的指标能力不同，空指标可能附带 `reason`，不要当作零用量。
- 任务和队列的 `stale`、`refreshing`、`partial`、`errors` 等元数据按现有接口透传；数据不完整时应明确说明，不推断成零任务或零资源。
- 以上接口只查询，不创建/停止任务，不修改配额、队列权限、归档审批或凭据。全量资源、全员资料和队列完整白名单仍使用管理员签发的服务凭证。
