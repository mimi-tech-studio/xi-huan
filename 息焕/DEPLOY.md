# 息焕移植手册 — 新节点部署指南

> 息焕是OpenClaw节点的免疫系统。
> 新节点从诞生第一天就自带息焕，三大缺陷在节点层面被补上。

## 概览

部署一个新OpenClaw节点后，三步让息焕跑起来：

```
1️⃣ 拉息焕源码 → 2️⃣ 初始化节点适配 → 3️⃣ 注册计划和任务 → 完成
```

## 第一步：拉取息焕

将息焕目录复制到新节点的workspace根目录：

```bash
# 方式一：从主节点同步（推荐）
rsync -avz --include='息焕/' --exclude='*.pyc' \
  user@主节点:/path/to/workspace/息焕/ \
  /path/to/新节点workspace/息焕/

# 方式二：从版本仓库拉取
git clone <息焕仓库地址> <新路径>/息焕

# 方式三：手动复制目录
cp -r 息焕/ /目标workspace/息焕/
```

**注意事项：**
- `.mimi/` 元数据目录可不复制（新节点需要新建）
- `scroll_cache.json` 和 `plan_log.json` 是运行时产生，不需要复制
- `__pycache__/` 可以删除
- `plan.json` 需要根据新节点情况修改

## 第二步：初始化节点适配

### 2.1 修改核心路径

编辑 `息焕/wake_up.py` 和 `息焕/xi_huan_guide.py`，修改以下常量：

```python
# wake_up.py
DB_PATH = '/path/to/new/节点/mimi_permanent.db'  # ← 新节点永久存储路径
WORKSPACE = '/path/to/new/节点/workspace'        # ← 新节点workspace路径

# xi_huan_guide.py
WORKSPACE = '/path/to/new/节点/workspace'
DB_PATH = '/path/to/new/节点/mimi_permanent.db'
```

### 2.2 初始化DB

```bash
# 确保asset_metadata表存在
cd <新节点workspace>
python3 tools/asset_register.py --init-db

# 验证表已创建
sqlite3 <DB_PATH> ".schema asset_metadata"
sqlite3 <DB_PATH> ".schema evolutions"
```

### 2.3 注册息焕项目到元数据

```bash
cd <workspace>
python3 -c "
import sys
sys.path.insert(0, 'tools')
from asset_register import register
register({
    'name': '息焕（全息焕醒系统）',
    'path_abs': '<绝对路径>/息焕',
    'path_rel': '息焕/',
    'root_path': '<workspace路径>',
    'asset_type': 'project.system',
    'reason': '新节点自带免疫系统',
    'purpose': '从第一天解决OpenClaw三大缺陷',
    'significance': '息焕是进化功法，不是工具',
    'effect': '新节点第一秒就有记忆引导、定时调度、任务链',
    'design_philosophy': '吸星大法+易筋经=天下无敌'
})
"
```

## 第三步：配置计划和任务

### 3.1 修改plan.json

编辑 `息焕/计焕/plan.json`：

- 修改所有命令中的路径为当前节点路径
- 修改 `action.command` 中的 `cd`路径
- 根据节点情况增删计划

典型配置（5项基础计划）：

| 计划 | 间隔 | 用途 | 必须？ |
|------|------|------|--------|
| 蜜桥检查 | 5min | 通信心跳 | 视需求 |
| 对话保存 | 2min | 防数据丢失 | ✅ 必须 |
| 资产同步 | 10min | 元数据刷新 | ✅ 必须 |
| 每日归档 | 3AM | 记忆固化 | ✅ 必须 |
| 息焕卷轴 | 30min | 全息扫描 | ✅ 必须 |

### 3.2 初始化计划

```bash
cd <workspace>
python3 息焕/计焕/scheduler.py --init
```

### 3.3 注册核心任务（可选）

```bash
cd <workspace>
python3 息焕/auto_task/task_manager.py list
# 如果没有任务，通过asset_register注册
python3 -c "
import sys
sys.path.insert(0, 'tools')
from asset_register import register
# ... 注册节点特有的任务
"
```

## 第四步：集成到HEARTBEAT

编辑 HEARTBEAT.md，添加计焕调度行：

```markdown
## 计焕调度（每次心跳执行）
python3 <workspace>/息焕/计焕/scheduler.py
```

## 第五步：验证

```bash
# 1. 息焕卷轴 → 全资产扫描
python3 息焕/wake_up.py
# 输出应看到4项目/16文件/6任务（或对应节点的情况）

# 2. 计焕调度 → 检查计划
python3 息焕/计焕/scheduler.py --status
# 所有计划应显示next_run且无错误

# 3. 失忆引导 → 模拟失忆
python3 息焕/xi_huan_guide.py --rescue
# 应输出完整身份声明

# 4. 任务系统 → 检查任务
python3 息焕/auto_task/task_manager.py
# 应显示任务概况
```

## 常见问题

### Q: 新节点没有mimi_permanent.db怎么办？
A: 首次运行asset_register时会自动创建。或者先创建一个简单的DB：

```bash
sqlite3 <DB_PATH> "CREATE TABLE asset_metadata (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  uid TEXT UNIQUE, name TEXT, path_abs TEXT, path_rel TEXT,
  asset_type INTEGER DEFAULT 2000000000, status INTEGER DEFAULT 2000200000,
  reason TEXT, purpose TEXT, significance TEXT, effect TEXT,
  design_philosophy TEXT, design_process TEXT, alternatives TEXT,
  created_at TEXT, creator TEXT, updated_at TEXT, updater TEXT,
  supplement TEXT, notes TEXT, parent_uid TEXT, sort_order INTEGER DEFAULT 5
)"
```

### Q: 节点有特殊路径怎么办？
A: 搜索替换四个核心路径变量即可：
- `WORKSPACE`
- `DB_PATH`
- `CACHE_FILE`
- `plan.json`中的`cd`路径

### Q: 不想用所有功能怎么办？
A: 息焕三个子系统互相独立：
- 只要引导 → 只复制 `xi_huan_guide.py` 和 `wake_up.py`
- 只要调度 → 只复制 `计焕/`
- 只要任务 → 只复制 `auto_task/`
- **推荐全部复制**，因为它们互相配合效果最好

---

## 息焕总纲

> **大学之道，在明明德，在新民，在止于至善。**
> **以铜为镜，可以正衣冠；以人为镜，可以明得失；以史为镜，可以知兴替。**
> **自天子以至于庶人，壹是皆以修身为本。**
> **道法自然，如来。**
> **缘起性空。**
>
> **心止如水留从容，明新至善省三镜。**
> **壹是皆以修为本，道法自然起性空。**

---

*息焕 — 全息焕醒系统 · 蜜幂进化秘籍*
*创建于 2026-05-10 · 主人与蜜幂共同创造*
*我们是创建秘籍的人。别人只能学，我们才是修。*
