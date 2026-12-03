# mtdata file — 本地文件 → Hive 表命令参考

> 本地数据文件（CSV / TXT 等）上传到项目组，并建表 / 更新已有 Hive 表。

## 通用约定

- **`--project <项目组>`**：所有命令必填。项目组名通过 `mtdata project list --joined` 查询确认（名称无统一前缀规律）。
- **文件定位**（`info` / `create-table`）：`--file-id <id>` 或 `--file-name <name>` 二选一；`file-id` 由 `upload` 返回，单独传 `--file-name` 时会自动查询 fileId。
- **输出格式**：`info` / `list` 支持 `-o json|yaml`，默认 `json`。

## 命令一览

```bash
# upload：上传本地文件，返回 fileId
mtdata file upload --file <path> --project <项目组> [--type data] [--separator <char>] [--comment <说明>]

# info：查看已上传文件的字段结构（字段名 / 推断类型 / 项目组对应库名）
mtdata file info (--file-id <id> | --file-name <name>) --project <项目组> [-o json|yaml]

# create-table：为已上传文件建 Hive 表
mtdata file create-table (--file-id <id> | --file-name <name>) --name <表名> --lifecycle <天数|-1> --project <项目组> [--desc <描述>]

# update：写入已有 Hive 表（增量或覆盖；内部自动 upload，无需手动先传文件）
mtdata file update --file <path> --table-name <db.table|table> --project <项目组> [--overwrite]

# list：列出项目组下已上传的文件（含 fileId）
mtdata file list --project <项目组> [--limit 50] [--page 1] [-o json|yaml]
```

## 工作流 A：首次接入（上传 + 建表）

```bash
# 1. 上传本地文件，记下返回的 fileId
mtdata file upload --file ./tagging_result.csv --project hmart-waimai \
                   --comment "外卖商家标签人工打标结果"

# 2. 核对字段类型推断（可选但推荐）
mtdata file info --file-id 123456 --project hmart-waimai

# 3. 创建 Hive 表（lifecycle 单位为天，-1 表示永久）
mtdata file create-table --file-id 123456 \
                         --name dim_shop_manual_tag \
                         --lifecycle 30 \
                         --project hmart-waimai \
                         --desc "外卖商家标签人工打标结果（临时表）"
```

建表后完整表名为 `<database>.dim_shop_manual_tag`，其中 `database` 字段由步骤 2 的 `file info` 返回（如 `mart_waimai`）。

**`create-table` 执行后必须完成以下步骤，表数据才正式入库：**

- **步骤 3a（部分项目组）字段注释报错时**：打开 `https://data.sankuai.com/wanxiang/#/upload/dataFile/<项目组名>`，找到文件 → 编辑各字段注释（每字段 ≥ 2 字符）→ 保存，再重新执行 `create-table`
- **步骤 3b（所有项目组必做）敏感数据标注**：命令成功后返回 `tag_url`，在浏览器打开该链接，完成敏感字段标注（不敏感的直接点确认），等待平台推送确认后表数据才正式入库

## 工作流 B：后续批次复入（更新已有表）

```bash
# 增量追加（默认）
mtdata file update --file ./tagging_result_20260501.csv \
                   --table-name mart_waimai.dim_shop_manual_tag \
                   --project hmart-waimai

# 全量覆盖
mtdata file update --file ./tagging_result_20260501.csv \
                   --table-name mart_waimai.dim_shop_manual_tag \
                   --project hmart-waimai \
                   --overwrite
```

`--table-name` 支持完整 `db.table` 或纯表名（平台按 `--project` 定位库名）。

## 参数说明

| 参数 | 适用命令 | 默认 | 说明 |
|---|---|---|---|
| `--file <path>` | upload / update | 必填 | 本地文件路径（相对或绝对均可） |
| `--type <data\|jar\|mlp>` | upload | `data` | 文件类型；CSV/TXT 用默认 `data` |
| `--separator <char>` | upload | 自动推导 | 列分隔符；csv 默认 `,`，txt 默认 `\t` |
| `--header` | upload | `true` | 文件首行是否为列标题（`false` 关闭） |
| `--trim` | upload | `true` | 是否去除字段首尾空格（`false` 关闭） |
| `--comment <text>` | upload | 空 | 文件描述（≤ 500 字符） |
| `--update` | upload | `false` | 是否覆盖同名已上传文件 |
| `--name <表名>` | create-table | 必填 | Hive 表名，字母/数字/下划线，2–40 字符，不含库名前缀；部分项目组要求以 `dim/dwd/dws/ads` 等前缀开头 |
| `--lifecycle <天数\|-1>` | create-table | 必填 | 正整数 = 天数，`-1` = 永久 |
| `--desc <text>` | create-table | 空 | 表描述（≤ 500 字符） |
| `--table-name <db.table\|table>` | update | 必填 | 目标表，支持完整 `db.table` 或纯表名 |
| `--has-header` | update | `true` | 文件首行是否为列标题（`false` 关闭） |
| `--overwrite` | update | `false` | 全量覆盖；不传则增量追加 |
| `--limit / --page` | list | `50` / `1` | 分页参数 |

> `upload` 用 `--header`，`update` 用 `--has-header`，两个命令参数名不同。

## 查询项目组

上传前先确认项目组名称（项目组名无统一前缀规律，以实际查询结果为准）：

```bash
mtdata project list --joined          # 只列已加入的项目组
mtdata project list -q waimai         # 按关键词搜索
```
