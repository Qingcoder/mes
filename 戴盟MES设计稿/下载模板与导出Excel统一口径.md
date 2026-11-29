# 下载模板与导出文件 · Excel 统一口径

> 适用范围：戴盟 MES 后台各页面的「导入模板下载」与「数据导出」表格文件。
> 分工说明：本文档只给格式口径、字段结构与改动清单；实际代码（前端生成 / 后端导出）由开发 AI 落地，助手不改工程代码。
> 盘点基准：2026-11-29，前端 `frontend/src` + 后端 `backend/app` 逐处核对。

---

## 1. 背景与诉求

用户要求：系统里下载下来的模板统一用 Excel 表格格式，兼容性要好。

现状是 **xlsx / csv 混用**：部分模板已用 SheetJS 生成 `.xlsx`，其余模板和导出仍在前端拼 CSV Blob、后端返回 `text/csv`。CSV 在中文 Windows 下用 Excel/WPS 打开易出现编码、分列、长编码变科学计数法等问题，且不支持表头样式、冻结首行、多 sheet。本次统一为 `.xlsx`（OOXML）。

---

## 2. 现状盘点

### 2.1 导入模板（下载空白/示例模板，填写后再导入）

| 编号 | 入口页面 / 组件 | 生成位置 | 现状格式 | 现文件名 | 字段列 |
| --- | --- | --- | --- | --- | --- |
| T1 | 工单管理 WO、产品资料 ProductInfo、包装出库 Pack | 前端 `utils/import.ts` `downloadSnTemplate()`（SheetJS） | ✅ `.xlsx` | SN导入模板.xlsx | 序列号（单列）；示例 1 行（灰字斜体，导入前删除） |
| T2 | 序列号批量建档 SnBatch | 前端 `SnBatch.vue` `downloadTemplate()`（CSV 文本） | ❌ `.csv`(BOM) | 序列号批量建档模板.csv | 序列号（单列）；示例 1 行 |
| T3 | 设备管理 EquipmentPanel | 前端 `EquipmentPanel.vue` `downloadTemplate()`（CSV 文本） | ❌ `.csv` | 设备导入模板.csv | 单列设备名称（兼容无表头旧模板） |
| T4 | 工艺/不良代码 MethodDesign | 后端 `routers/defect_codes.py` `/template` → `defect_code_store.template_csv()` | ❌ `.csv`(BOM) | defect_codes_template.csv / 不良代码导入模板.csv | 产品编码、产品名称、工站编码、工站名称、维修手段、不良名称、说明 |

### 2.2 结果导出（把系统数据导成表）

| 编号 | 入口页面 / 组件 | 生成位置 | 现状格式 | 现文件名 | 字段列 |
| --- | --- | --- | --- | --- | --- |
| E1 | 设备管理 EquipmentPanel 台账导出 | 前端 `EquipmentPanel.vue`（CSV 文本） | ❌ `.csv` | 设备台账.csv | 设备台账各列 |
| E2 | 序列号批量建档 SnBatch 问题清单 | 前端 `SnBatch.vue` `exportProblems()`（CSV BOM） | ❌ `.csv`(BOM) | 问题清单.csv | 序列号、问题 |
| E3 | 产品资料 ProductInfo 导出 SN | 前端 `ProductInfo.vue` `exportSn()`（CSV BOM） | ❌ `.csv`(BOM) | {产品编码}-SN清单.csv | SN（单列） |
| E4 | 不良处置 Ncr 列表导出 | 前端 `Ncr.vue` `exportCsv()`（CSV BOM，引号转义） | ❌ `.csv`(BOM) | ncr_list.csv | 处置单号、序列号、工单、站点、不良码、状态、登记人、时间 |
| E5 | 产品资料报告 collection（后端） | 后端 `routers/collection.py` 报告导出（csv.writer，BOM） | ❌ `.csv`(BOM) | product_report_yyyyMMdd_HHmmss.csv | 维度、产品、站点、日期、事件数、唯一SN、通过、不良、返修、首次通过、直通率FPY(%)、不良率(%)、已装箱、最后事件时间 |

### 2.3 不纳入本次统一的下载

- 账户登录二维码：PNG 图片（`PersonManage.downloadQr`），非表格，保持原样。
- 环境/工艺已上传的原始资料：`FileResponse` 透传用户上传文件，保持原格式，不做转换。

### 2.4 导入侧接受格式（现状）

- WO / ProductInfo / Pack：`.xlsx / .xls / .csv / .txt`
- EquipmentPanel：`.xlsx / .xls / .csv`
- SnBatch：`.csv / .txt / .xlsx / .xls`
- MethodDesign 不良码：`.xlsx / .xls / .csv`
- 解析库：前端 `xlsx@^0.18.5`（SheetJS）；SN 支持按表头列名定位，无表头时整表扁平化取值。

### 2.5 依赖现状（实测）

- 前端：已装 `xlsx ^0.18.5`，浏览器端可直接生成 `.xlsx`，无需新增前端依赖。
- 后端：**未安装** `openpyxl`、`pandas`。后端两处 CSV 出口（T4 模板、E5 报告）若要在后端直出 `.xlsx`，需新增 `openpyxl` 依赖；或改为后端返回数据、前端用 SheetJS 生成。

---

## 3. 统一格式口径（标准）

### 3.1 文件格式

| 项 | 统一口径 |
| --- | --- |
| 下载模板、导出清单文件格式 | 一律 `.xlsx`（OOXML，Office 2007+），不再新生成 `.csv`、`.xls` |
| 不使用 | 旧 BIFF `.xls`、纯文本 `.txt` 作为下载交付格式 |
| 导入读取兼容 | 一期保留对历史 `.csv / .xls / .txt` 的解析读取；上传提示主推 `.xlsx`，后续可逐步收紧（见 Q3） |

### 3.2 编码与兼容

- `.xlsx` 原生 UTF-8，不再依赖 BOM 解决中文乱码；CSV 时代的 `\uFEFF` 前缀在 xlsx 方案下去掉。
- 目标打开环境：Microsoft Excel（2016+ / 365）、WPS 表格、LibreOffice Calc；样例只使用通用单元格类型与基础样式，不用高级图表/宏/数据透视。
- 文件名中文可读；含日期戳的导出文件名在后端 `Content-Disposition` 中按 RFC 5987 编码，避免中文文件名乱码或变成下划线。

### 3.3 表头与版式规范

- 首行为中文表头，加粗、浅色底纹，冻结首行（`freeze_panes = A2`）。
- 列宽按字段内容设置（编码列宽一点，备注列次之）；单元格垂直居中，长文本左对齐。
- 模板示例行用浅灰/斜体标注「示例，导入前删除」，与正式待填行区分。
- 单工作表；sheet 名用业务简称（如 `SN清单`、`不良代码`、`NCR清单`），不用 `Sheet1`。

### 3.4 编码 / 单号列必须按文本存储

- SN、产品编码、工站编码、设备编码、工单号、处置单号等编号列：单元格格式设为**文本**，避免长串数字被转成科学计数法、丢失前导零。
- 百分比列（直通率、不良率）按数值 + 百分比格式存储，不在单元格里拼 `%` 文本。
- 日期时间列按日期文本或标准日期格式存储，统一 `YYYY-MM-DD HH:MM:SS` 展示。

### 3.5 命名规范

| 类型 | 文件名规则 | 示例 |
| --- | --- | --- |
| 导入模板 | `业务名导入模板.xlsx` | `SN导入模板.xlsx`、`不良代码导入模板.xlsx` |
| 导出清单 | `业务名清单[_yyyyMMdd_HHmmss].xlsx` | `NCR不良处置清单.xlsx`、`产品资料报告_20261129_153012.xlsx` |

---

## 4. 逐处改动清单（交开发 AI 落地）

### 4.1 前端（复用已有 SheetJS，无需新增依赖）

| 编号 | 文件 / 函数 | 现状 | 改后 |
| --- | --- | --- | --- |
| T2 | `views/SnBatch.vue` `downloadTemplate()` | 拼 CSV 文本下载 `.csv` | 改用 `XLSX.utils.aoa_to_sheet` + `book_new` 生成 `序列号批量建档模板.xlsx`；表头「序列号」，1 行灰字示例；编码列文本格式、列宽、冻结首行 |
| T2 | `views/SnBatch.vue` `exportProblems()` `downloadText()` | CSV BOM 下载 `问题清单.csv` | 同上生成 `问题清单.xlsx`，列：序列号、问题 |
| T3 | `components/EquipmentPanel.vue` `downloadTemplate()` | CSV Blob 下载 `设备导入模板.csv` | 生成 `设备导入模板.xlsx`；建议升级为带表头多列（设备编码、设备名称、工站、关联产品、备注），并保留对旧「单列无表头」文件的读取兼容 |
| E1 | `components/EquipmentPanel.vue` 台账导出 | CSV Blob 下载 `设备台账.csv` | 生成 `设备台账.xlsx`，列与页面台账一致 |
| E3 | `views/ProductInfo.vue` `exportSn()` | CSV BOM Blob 下载 SN 清单 `.csv` | 生成 `{产品编码}-SN清单.xlsx`，单列 SN 文本格式 |
| E4 | `views/Ncr.vue` `exportCsv()` | CSV BOM + 引号转义下载 `ncr_list.csv` | 生成 `NCR不良处置清单.xlsx`，列：处置单号、序列号、工单、站点、不良码、状态、登记人、时间；登记人按编码回显昵称 |
| T1 | `utils/import.ts` `downloadSnTemplate()` | 已是 xlsx | 对齐 3.3/3.4 规范：表头中文「序列号」加粗冻结、序列号列文本格式、列宽、示例行灰字斜体标注；`parseSnFile` 列名候选同步纳入「序列号」（原 SN、SN号、sn码 保留兼容） |
| 提示文案 | 各页面 `accept` 与拖拽说明 | 罗列 `.xlsx/.xls/.csv/.txt` | 主提示「支持 `.xlsx`（推荐），兼容旧 `.xls/.csv/.txt`」；`accept` 属性保留旧后缀以兼容历史文件 |

### 4.2 后端（两处，二选一，见 Q2）

| 编号 | 路由 / 函数 | 现状 | 改后 |
| --- | --- | --- | --- |
| T4 | `routers/defect_codes.py` `GET /template` + `defect_code_store.template_csv()` | 返回 `text/csv`，文件名 `defect_codes_template.csv` | 方案 A：后端装 `openpyxl` 直出 `不良代码导入模板.xlsx`；方案 B：模板改为前端按固定字段用 SheetJS 生成，后端接口仅留字段说明 |
| E5 | `routers/collection.py` 产品资料报告导出 | `csv.writer` + BOM 返回 `product_report_*.csv` | 方案 A：后端 `openpyxl` 直出 `产品资料报告_*.xlsx`，14 列；方案 B：后端返聚合 JSON，前端 SheetJS 生成。数据量大的报告建议方案 A |

> 若走后端生成，`requirements`（或依赖清单）需新增 `openpyxl`；版本建议固定，随后端 venv 一起部署。

---

## 5. 样例模板

已按第 3 节规范生成标准 `.xlsx` 样例，位于设计稿目录子文件夹 `模板样例-xlsx`，供开发对照字段、表头样式与文本列设置：

- `SN导入模板.xlsx`（T1）
- `序列号批量建档模板.xlsx`（T2）
- `设备导入模板.xlsx`（T3）
- `不良代码导入模板.xlsx`（T4）
- `问题清单.xlsx`（E2 导出样例）
- `NCR不良处置清单.xlsx`（E4 导出样例）
- `产品资料报告.xlsx`（E5 导出样例）

> 样例中的 SN、产品、站点、人员均为演示数据；真实字段顺序以系统当前业务表为准，改动字段时同步更新模板表头与解析列名映射。

---

## 6. 兼容风险与注意事项

1. **长编码变科学计数法**：SN/编码列必须文本格式；SheetJS 生成时单元格置 `{ t: 's' }` 或写入前补文本标记，openpyxl 设 `number_format = '@'`。
2. **表头列名映射**：导入解析按表头中文名/英文名匹配（如 SN、SN号、sn码）；模板表头改动时，同步更新 `parseSnFile` / `parseDefectCodeFile` 的列名候选。
3. **旧文件兼容**：已下发到现场的 `.csv/.xls` 模板一期仍需能读；读取解析路径不要在本次改成只认 xlsx。
4. **大文件内存**：前端 SheetJS 在浏览器端生成超大报告可能占内存；E5 这类汇总报告优先后端生成。
5. **中文文件名**：前端 `a.download` 直接给中文名即可；后端 `Content-Disposition` 需对 filename 做 RFC 5987 `filename*=UTF-8''<urlencoded>` 处理。
6. **不在模板里放公式/宏**：导入模板只填静态值，避免现场 Excel 宏拦截或公式被改写。

---

## 7. 待拍板项

- **Q1 导出类是否一并统一 xlsx**：默认 T1–T4 模板 + E1–E5 导出全部统一为 `.xlsx`；若只改模板、导出暂留 CSV，请说明。
- **Q2 后端两处生成方式**：T4 模板、E5 报告是后端装 `openpyxl` 直出 xlsx，还是后端返 JSON、前端 SheetJS 生成。建议：模板/小表前端出，大报告后端 openpyxl 出。
- **Q3 导入兼容范围**：一期保留 `.csv/.xls/.txt` 读取兼容、提示主推 xlsx；还是本期起导入也只收 `.xlsx`。
- **Q4 旧 `.xls` 是否停止生成**：默认不再生成 `.xls`，仅读取兼容。
