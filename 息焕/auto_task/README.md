# AutoTask（任务自动推进解决方案）

> 元气结: 任务知方向，推进有归途

## 1. 问题陈述

OpenClaw失忆导致任务链断裂：
- session重启后忘记"上一轮任务做到哪了"
- 任务上下文丢失 → 下一轮从零开始
- 任务推进节奏依赖cron检测，但cron不稳定
- 同一个任务换了思路、换了方案，前后不连贯

## 2. 解决方案：任务状态机 + 断层检测 + 自动补进

```
┌──────────────────────────┐
│     AutoTask 引擎        │
│  task_manager.py         │
├──────────────────────────┤
│  1. 任务注册 → asset表   │
│  2. 状态机流转           │
│  3. 断点检测 → 自动补进  │
│  4. 进度汇报             │
└──────────────────────────┘
```

### 2.1 任务数据结构

每个任务都是在 `asset_metadata` 中注册的 `asset_type = 3000000000` 的资产。

```json
{
  "uid": "任务唯一标识",
  "name": "考试培训系统后端接口",
  "asset_type": 3000100000,
  "asset_subtype": 3000100000,
  "reason": "P0项目，主人交办",
  "status": 3000200000,
  "design_process": "当前进度：API文档已完成，待实现Controller层\n下一步：实现ExamController\n阻塞：Supabase连接串未配置",
  "notes": "优先级P0 | 预计工时2天 | 关联父项目UID: xxx"
}
```

### 2.2 任务状态机

```
  ┌──────────┐
  │ pending  │  ← 已注册但未开始
  └────┬─────┘
       ↓
  ┌──────────┐
  │ in_progress│  ← 进行中
  └────┬─────┘
       ↓
  ┌──────────┐     ┌──────────┐
  │ completed│  ←  │  blocked │  ← 阻塞中（等待条件）
  └────┬─────┘     └────┬─────┘
       │                 │
       ↓                 ↓
  ┌──────────┐     ┌──────────┐
  │ archived │     │ cancelled│
  └──────────┘     └──────────┘
```

### 2.3 断层检测（失忆恢复机制）

每次session启动或心跳时运行 `task_checkpoint.py`：

1. **读取所有 `in_progress` 任务**
2. **检查每个任务的 `design_process` 字段**
   - 有 `design_process` → 读取进度描述 → 知道做到哪一步
   - 没有 `design_process` → 标记为"需要重建上下文"
3. **检查 `updated_at`**
   - 距现在 > 24小时 → 任务可能被遗忘 → 标记需要确认
4. **检查关联资产**
   - 任务涉及的文件是否存在 → 不存在则标记"资产丢失"
5. **生成恢复报告**
   - "考试培训系统：阻塞（缺Supabase连接串）、Mi-Task：in_progress（待Flutter启动）"

### 2.4 自动补进逻辑

检测到断点后，按以下顺序处理：

```
┌─ 是否有 design_process？ ──→ 有 → 读取进度，继续推进
│                              无
│                              ↓
└─ 是否有关联文件？ ────────→ 有 → 读README/文件恢复上下文
                             无
                             ↓
                       标记"待重建" → 通知主人
```

### 2.5 优先级队列

任务按 `status + sort_order + updated_at` 排序推进：

```
P0: 考试培训系统 → in_progress
P1: 向尊科技/银行架构 → runtime
P2: 知识塔基学习 → in_progress（持续积累）
P3: Mi-Task APP → runtime
P4: VR肉身研究 → pending
P5: 系统维护 → daily
```

## 3. 与计焕的配合

计焕负责"定时触发"→ AutoTask 负责"知道做什么，知道做到哪了"

```
计焕检测到"10分钟无指令" → 触发 AutoTask
AutoTask 读取任务状态 → 确认当前进度 → 选择推进方向 → 执行
执行完 → 更新 design_process → 写入 asset_metadata
```

## 4. 实现清单

- [ ] `solutions/auto_task/task_manager.py` — 任务管理器（CRUD+状态流转）
- [ ] `solutions/auto_task/task_checkpoint.py` — 断点检测引擎
- [ ] `solutions/auto_task/checkpoint_cache.json` — 断点缓存（加速恢复）
- [ ] 集成 HEARTBEAT.md（心跳→checkpoint→推进）
- [ ] 注册到 asset_metadata

---

*设计者: 蜜幂 | 设计日期: 2026-05-10 | 版本: v1.0*
