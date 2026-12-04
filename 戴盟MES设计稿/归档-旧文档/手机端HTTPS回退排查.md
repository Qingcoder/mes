# 手机端 HTTPS 回退排查（相机安全上下文）

> 排查日期：2026-11-29　环境：红米2024（Windows，项目根 `C:\Users\15971\Desktop\MES`）
> 分工口径：本文件只做定位排查与改动清单，**不改任何工程代码 / 不重新构建 dist**；代码改动由指定开发 AI 执行。此前已冻结的登录、扫码、过站、建档等核心业务逻辑不在本次改动范围内。

## 1. 结论速览

> **拍板口径（2026-11-29）：全部按 HTTPS 来。** 对外可触达的访问入口（手机操作员、电脑浏览器）统一走 `https://<LANIP>:8443`，不再以 http 作为手机/操作员入口；开发代理、后端间集成地址按分层单独评估，不误伤。

- **服务端 HTTPS 是通的**：8443 端口已用证书启动，`https://192.168.1.102:8443/m/login` 实测返回 200；证书 SAN 已覆盖当前局域网 IP，有效期到 2027-11-29。
- **手机掉回 http 的直接原因在前端二维码入口**：人员管理页给员工生成的手机登录二维码，地址取的是后端 `recommended`（`http://IP:8007`），**没有优先使用已下发的 `secureBase`（`https://IP:8443`）**。手机扫该码进入 `http://IP:8007/m/login`，属于非安全上下文，`window.isSecureContext === false`，实时相机被扫码组件拦截。
- 登录页（账号扫码确认）那条二维码已优先走 `secureBase`，口径正确；问题集中在人员管理页这一处。
- 前端所有接口走相对路径，跟随当前页面协议，**不会主动把 http 升级成 https**；页面一旦从 http 进入，接口与相机都留在 http。
- 本次**未改动**既有核心功能；下列改动仅涉及"入口地址取值、服务监听与启动/运维口径"，登录、扫码、过站、建档等冻结业务逻辑不动。

## 2. 实测环境与证据

### 2.1 端口与进程（本机实测）

| 端口 | 协议 | 进程 PID | 启动命令（实测命令行） | 状态 |
| --- | --- | --- | --- | --- |
| 8007 | HTTP（无证书） | 30832、15200 | `uvicorn app.main:app --host 0.0.0.0 --port 8007` | 在听，两份实例 |
| 8443 | HTTPS（带证书） | 24288、16456 | `uvicorn app.main:app --host 0.0.0.0 --port 8443 --ssl-keyfile certs\mes.key --ssl-certfile certs\mes.crt` | 在听，两份实例 |

> 提示：8007、8443 各起了两份 uvicorn（可能含 reload 父子进程）。非协议问题，但建议运维侧只保留一套，避免静态缓存/端口混淆。

### 2.2 链路实测（curl）

- `https://192.168.1.102:8443/m/login`（`-k` 忽略自签）→ **HTTP 200**。
- `http://192.168.1.102:8007/m/login` → **HTTP 200**。
- 不忽略证书校验时握手返回自签不受信任（curl 退出码 60）：手机首次访问需手动"继续/信任"，与既有口径一致（一线工人不装根证书）。

### 2.3 证书信息（`backend/certs/mes.crt`）

- Subject / Issuer：`CN=MES LAN`（自签）。
- 有效期：2026-11-29 02:16:59 ～ 2027-11-29 02:16:59。
- SAN：`DNS: localhost`、`IP: 127.0.0.1`、`IP: 192.168.1.102`。
- 注意：SAN 写死当前 IP；若路由器 DHCP 把电脑 IP 换掉，证书域名会不匹配，需重新生成证书（流程另立）。

### 2.4 后端 `lan-info` 下发的两组地址（`backend/app/main.py:336-354`）

```json
{
  "ips": ["192.168.1.102"],
  "loginUrls": ["http://192.168.1.102:8007/login"],
  "recommended": "http://192.168.1.102:8007",
  "secureBase": "https://192.168.1.102:8443",
  "secureLoginUrls": ["https://192.168.1.102:8443/m/login"]
}
```

- http 组：`loginUrls` / `recommended`（8007）。
- https 组：`secureBase` / `secureLoginUrls`（8443）。
- 两组同时下发，前端各取所需。

## 3. 安全上下文判定（相机可用前提）

扫码组件 `frontend/src/components/InAppScanner.vue:129-137`：

```js
if (!window.isSecureContext) {
  error.value = '实时相机需要 HTTPS；当前页面不是安全上下文，请点击“拍照识别”或“相册”。'
  return
}
if (!navigator.mediaDevices?.getUserMedia) { ... }
```

- 浏览器安全上下文规则：`https://`、`localhost` 为安全上下文；**局域网 IP 的 `http://` 不是安全上下文**，`getUserMedia` 不可用。
- 因此手机端要开实时相机，页面必须落在 `https://IP:8443`；落在 `http://IP:8007` 时只能走"拍照识别 / 相册"兜底。

## 4. 掉 http 根因定位（前端两处入口对照）

### 4.1 人员管理页 · 员工手机登录二维码（问题点，`PersonManage.vue:767-781`）

```js
async function renderQr() {
  if (!qrPerson.value) return
  let origin = window.location.origin
  try {
    const info = await api.lanInfo()
    if (info.recommended) origin = info.recommended          // ← 取了 http:8007
    else if (info.ips?.length) origin = `http://${info.ips[0]}:8007`
  } catch { /* 退回当前域名 */ }
  const params = new URLSearchParams({ account, name, role, v })
  qrUrl.value = `${origin}/m/login?${params.toString()}`
  ...
}
```

- `recommended` = `http://192.168.1.102:8007`，生成的二维码为 `http://IP:8007/m/login?account=...`。
- **未读取 `info.secureBase` / `info.secureLoginUrls`**，是手机入口掉 http 的主因。
- dist 打包产物 `dist/assets/index-*.js` 已核实含同一逻辑：`sn.recommended ? ke=sn.recommended : http://${sn.ips[0]}:8007`，与 src 一致。

### 4.2 登录页 · 扫码确认二维码（口径正确，`Login.vue:105-111`）

```js
let origin = window.location.origin
const info = await api.lanInfo()
if (info.secureBase) origin = info.secureBase               // ← 优先 https:8443
else if (info.ips?.length) origin = `http://${info.ips[0]}:${window.location.port || 8007}`
const url = `${origin}/scan-approve?sid=...`
```

- 已优先 `secureBase`，这条链路二维码是 https，无需改动。

### 4.3 其他环节

- `api.ts` 请求均为相对路径 `fetch(path)`，无独立 baseURL，跟随页面协议；不存在写死的 http 接口地址。
- 手机登录页 `MobileLogin` 内无协议判断 / 强制跳转逻辑。
- 启动脚本：`启动后端.bat` 起 8007 纯 HTTP；`启动后端HTTPS.bat` 起 8443 带证书；`配置手机访问.bat` 已放行 8007/8443/8010 防火墙，并提示手机走 `https://IP:8443/m/login`。

## 5. 全 HTTPS 改造清单（交开发 AI 执行，不动已冻结核心）

> 分层原则：A 对外入口必须改 HTTPS；B 服务监听/运维口径统一；C 开发调试链路保留 localhost/http，不影响生产；D 后端间集成属连带评估，未确认前不改。

### A. 对外访问入口（全部指向 `https://<LANIP>:8443`）

| 编号 | 位置 | 现状 | 建议改动 | 影响面 |
| --- | --- | --- | --- | --- |
| A1 | `PersonManage.vue` `renderQr()`（767-781） | origin 取 `recommended`（http:8007） | 取值顺序与 `Login.vue` 对齐：优先 `info.secureBase`；仅在 `secureBase` 缺失时回退当前域名。二维码一律指向 `https://IP:8443/m/login?...`，去掉 `http://IP:8007` 拼接分支 | 仅改手机二维码地址来源；不改账号预填参数、不改登录/扫码业务 |
| A2 | `Login.vue`（105-111） | 已优先 `secureBase`；回退分支仍是 `http://...:8007` | 保留优先 `secureBase`；回退分支不再拼 http:8007，改为沿用 `window.location.origin`（本机 localhost 场景） | 收口 http 出口，不影响扫码确认主流程 |
| A3 | `backend/app/main.py` `lan_info()`（347-353） | `loginUrls`/`recommended` 固定 http:8007；`secureBase`/`secureLoginUrls` 为 https:8443 | 对外下发口径改为 https:8443：`recommended`/`loginUrls` 与 https 组一致；保留字段名以兼容前端类型，避免删字段引发报错。http 组如无消费方可后续下线 | 接口返回结构兼容优先；不改鉴权/业务接口 |
| A4 | `docs/手机扫码入口.html`（46-52） | 内嵌旧 IP `http://10.30.121.220:8007/`、备选 `http://192.168.2.100:8007/` 与静态二维码 | 重新生成该入口页：地址与二维码指向 `https://<当前LANIP>:8443/m/login`；IP 取本机实时值，不写死旧网段 | 静态入口页，重新生成即可 |
| A5 | `登录入口.bat:6` | 打开 `http://127.0.0.1:8007/login` | 改为打开 `https://127.0.0.1:8443/login`（localhost 在证书 SAN 内，本机不告警） | 仅入口脚本 |
| A6 | `配置手机访问.bat`（29/32） | 同时展示"普通访问 http://IP:8007/login" | 提示文案去掉 http:8007 手机入口，仅保留 `https://IP:8443/m/login`；8007 不再作为手机/操作员入口展示 | 运维提示文案 |

### B. 服务监听与运维口径

| 编号 | 位置 | 现状 | 建议改动 | 影响面 |
| --- | --- | --- | --- | --- |
| B1 | 启动脚本 | `启动后端.bat` 起 8007 纯 HTTP；`启动后端HTTPS.bat` 起 8443 带证书；两者曾同时运行 | 对外生产只跑 8443 带证书实例；8007 是否保留见 Q1。统一启动入口，避免重复监听 | 部署/启动方式，不改业务代码 |
| B2 | 防火墙 | 已放行 8007 / 8443 / 8010 | 对外只放行 8443；8007 若仅本机调试可不对外放行 | 防火墙规则 |
| B3 | 构建产物 | dist 内仍是旧 http 拼接 | A1/A2/A3 落地后重新 `vite build` 覆盖 `frontend/dist`，手机拿到新地址 | 纯构建 |
| B4 | 进程清理 | 8007、8443 各两份实例 | 重启前确认旧进程退出，避免重复监听与静态缓存混乱 | 运维项 |
| B5 | 可选护栏 | 无协议跳转 | 若 8007 保留监听，可在 8007 对 `/login`、`/m/*` 做 301 跳转到同 IP 的 8443 https，防止工人手输 http 落到非安全上下文 | 网关层跳转，不侵入业务 |

### C. 开发调试链路（保留，不纳入对外 HTTPS 改造）

- `frontend/vite.config.ts:12` 代理 target `http://127.0.0.1:8007`：这是开发期服务端内部转发，浏览器页面跑在 `localhost:5173`（属安全上下文），**不需要改 https**。
- `docs/README.md`、`换机开发说明.md`、`技术学习地图.md` 中 5173 / 8007 的本地开发说明文字，属开发文档，按需更新，不影响生产。

### D. 后端间集成（连带评估，未确认前不改）

- `backend/app/integration.py:27-28` 与 `integration.json`：`local_base_url=http://127.0.0.1:8007`、`remote_base_url=http://10.30.120.18:8080`，是服务端用 urllib 做本地/线上双地址融合的自调用。
- 若 B1 关停 8007：`local_base_url` 需同步指向 `https://127.0.0.1:8443`，且自签证书需在 urllib 侧跳过校验；远端 8080 是否 https 取决于对接方，**不在本次前端改造范围内**，单独评估。

### 可选增强（待拍板）

- E1：在手机页面检测到 `!window.isSecureContext` 时，给出明显提示并提供"跳转 HTTPS 入口"按钮（复用 `secureBase`），避免工人停在 http 页。
- E2：人员页二维码旁标注 https 入口地址与"相机需 HTTPS"提示。

## 6. 待核实 / 待拍板

- **Q1 8007 端口处置**：全 HTTPS 后，8007 是彻底关停（不监听、防火墙不放行），还是仅保留为本机 `127.0.0.1` 调试入口？这决定 B1/B2 与 D 类 `local_base_url` 是否要跟着迁 https。
- **Q2 电脑浏览器是否一并强制 https**：电脑端是否也统一走 `https://IP:8443`；自签证书在 LAN IP 上电脑浏览器同样会告警，需手动信任（localhost 不告警）。
- **Q3 是否加 http→https 护栏**：是否做 B5 的 8007 301 跳转，以及 E1 非安全上下文提示/跳转按钮。
- **Q4 手机旧入口清理**：本次手机打开若是浏览器收藏/历史里的旧 `http://IP:8007`，需清缓存或改用新码；代码改完重新出码即可。
- **Q5 证书续期 / IP 漂移**：当前自签证书 SAN 写死 `192.168.1.102`；若现场 IP 不固定，是否固定 IP 或在证书生成脚本里自动写入当前 LAN IP。
- **Q6 后端集成地址**：D 类 `remote 10.30.120.18:8080`、`local 127.0.0.1:8007` 是否随本次迁 https，需对接方确认后单独处理。

## 7. 自检复盘

- 资料分级：A 层一手证据 = 本机进程命令行、`lan-info` 实测返回、证书解析、dist 打包产物字符串、源码行号；未引用外部二手资料。
- 边界确认：本次仅定位协议与入口取值，未改登录鉴权、扫码识别、过站校验、建档等已冻结核心逻辑；改动清单按 A/B/C/D 分层标注影响面，开发代理与后端集成未误纳入对外改造。
- 遗留：8007/8443 重复实例是否为 reload 父子进程，需在重启时观察确认；A 类落地后需重新 build dist，并在手机实机复核 `isSecureContext=true`、相机可拉起、二维码指向 https。
