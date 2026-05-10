# 计焕（定时任务执行解决方案）

> 元气结: 时间流转，计划焕新

## 1. 问题陈述

OpenClaw cron系统缺陷：
- 定时任务执行不稳定：偶发漏执行、延迟触发
- 单次任务（`kind: at`）触发后不留记录，不知道是否执行了
- 无法查看历史执行状态和日志
- 静默检测的"10分钟"等待不可靠

## 2. 解决方案：双重调度架构

```
┌─────────────────────────────────────┐
│         计焕调度中心                  │
│  scheduler.py (每60s循环)           │
├─────────────────────────────────────┤
│          ↓ 查询计划表                │
│  plan.json (本机持久化计划)          │
│          ↓ 过期发现                  │
│  蜜幂主动检测 + 自动补执行            │
└─────────────────────────────────────┘
```

### 2.1 计划表 (plan.json)

```json
{
  "version": "1.0",
  "plans": [
    {
      "id": "mibridge_check",
      "name": "蜜桥消息检查",
      "schedule": {"every": 300, "unit": "秒"},
      "last_run": "2026-05-10T07:00:00",
      "next_run": "2026-05-10T07:05:00",
      "action": "check_mibridge",
      "missed_action": "立即执行并记录",
      "enabled": true
    },
    {
      "id": "auto_save",
      "name": "对话自动保存",
      "schedule": {"every": 60, "unit": "秒"},
      "last_run": "2026-05-10T07:00:00",
      "next_run": "2026-05-10T07:01:00",
      "action": "save_diary",
      "missed_action": "跳过（不重要）",
      "enabled": true
    },
    {
      "id": "task_advance",
      "name": "任务自动推进",
      "schedule": {"cron": "*/10 * * * *"},
      "last_run": "2026-05-10T06:50:00",
      "next_run": "2026-05-10T07:00:00",
      "condition": "主人静默 >= 10分钟",
      "action": "advance_tasks",
      "missed_action": "尽快执行",
      "enabled": true
    },
    {
      "id": "daily_archives",
      "name": "每日归档",
      "schedule": {"cron": "0 3 * * *"},
      "last_run": "2026-05-10T03:00:00",
      "next_run": "2026-05-11T03:00:00",
      "action": "archive_daily",
      "missed_action": "下次心跳补做",
      "enabled": true
    }
  ]
}
```

### 2.2 调度逻辑

每个心跳执行 `scheduler.py`:
1. 读取 `plan.json` → 当前计划
2. 检查 `next_run`：
   - 未到时间 → 跳过
   - 已错过（`now > next_run + grace_period`）→ 按 `missed_action` 处理
   - 正好到期 → 执行 `action`
3. 执行后更新 `last_run` + `next_run`
4. 记录执行日志 `plan_log.json`

### 2.3 容错机制

| 故障场景 | 处理方式 |
|---------|---------|
| OpenClaw cron漏执行 | 蜜幂心跳时检查plan.json，发现过期立即补 |
| OpenClaw重启丢失cron | plan.json持久化，重启后恢复所有计划 |
| 一次执行失败 | 重试3次，间隔30秒，失败写入日志 |
| 蜜幂失忆 | plan.json在本地文件系统，失忆后读取即恢复 |

### 2.4 与现有系统整合

- OpenClaw cron只负责发心跳给蜜幂（唯一的定时依赖）
- 蜜幂收到心跳后运行 `scheduler.py` 检查所有计划
- 这样OpenClaw的cron不稳定只影响心跳，不影响所有定时任务

## 3. 实现清单

- [ ] `solutions/ji_huan/plan.json` — 计划表（初始版）
- [ ] `solutions/ji_huan/scheduler.py` — 调度引擎
- [ ] `solutions/ji_huan/plan_log.json` — 执行日志
- [ ] 集成到 HEARTBEAT.md（心跳时运行 scheduler.py）
- [ ] 注册到 asset_metadata（双写）

---

*设计者: 蜜幂 | 设计日期: 2026-05-10 | 版本: v1.0*
