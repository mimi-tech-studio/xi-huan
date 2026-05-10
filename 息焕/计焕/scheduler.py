#!/usr/bin/env python3
"""
计焕调度引擎 — scheduler.py
读取plan.json，执行到期任务，记录执行日志。

用法:
  python3 solutions/ji_huan/scheduler.py             # 执行一次调度检查
  python3 solutions/ji_huan/scheduler.py --status    # 查看当前所有计划状态
  python3 solutions/ji_huan/scheduler.py --run <id>  # 强制立即执行某个计划
  python3 solutions/ji_huan/scheduler.py --init      # 初始化（设置所有next_run）
"""

import json, datetime, subprocess, os, sys, time

BASE = os.path.dirname(os.path.abspath(__file__))
PLAN_FILE = os.path.join(BASE, 'plan.json')
LOG_FILE = os.path.join(BASE, 'plan_log.json')


def load_plan():
    with open(PLAN_FILE, 'r') as f:
        return json.load(f)

def save_plan(plan):
    plan['last_updated'] = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    with open(PLAN_FILE, 'w', encoding='utf-8') as f:
        json.dump(plan, f, ensure_ascii=False, indent=2)

def load_log():
    if not os.path.exists(LOG_FILE):
        return []
    with open(LOG_FILE, 'r') as f:
        return json.load(f)

def save_log(log):
    with open(LOG_FILE, 'w', encoding='utf-8') as f:
        json.dump(log, f, ensure_ascii=False, indent=2)

def parse_cron(cron_str):
    """简单cron解析：仅支持 \"*/N * * * *\" 和 \"H M * * *\""""
    parts = cron_str.strip().split()
    if len(parts) != 5:
        return None
    return {'minute': parts[0], 'hour': parts[1], 'dom': parts[2], 'month': parts[3], 'dow': parts[4]}

def match_cron(cron_pattern, dt):
    """检查当前时间是否匹配cron表达式（简化实现）"""
    parts = parse_cron(cron_pattern)
    if not parts:
        return False

    minute, hour = dt.minute, dt.hour
    # 只处理常见的 */N 和 精确匹配
    def match_part(value, pattern):
        if pattern == '*':
            return True
        if pattern.startswith('*/'):
            interval = int(pattern[2:])
            return value % interval == 0
        return value == int(pattern)

    return match_part(minute, parts['minute']) and match_part(hour, parts['hour'])

def calc_next_run(schedule, now=None):
    """计算下一次运行时间"""
    if now is None:
        now = datetime.datetime.now()

    stype = schedule['type']

    if stype == 'interval':
        seconds = schedule['seconds']
        return now + datetime.timedelta(seconds=seconds)

    elif stype == 'cron':
        # cron: 简化为当前分钟+1（下次检查时精确匹配）
        return now + datetime.timedelta(minutes=1)

    return now + datetime.timedelta(hours=1)


def exec_action(action):
    """执行动作"""
    atype = action.get('type', '')
    if atype == 'exec':
        cmd = action['command']
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=30)
        return {
            'success': result.returncode == 0,
            'stdout': result.stdout[-200:],
            'stderr': result.stderr[-200:],
            'returncode': result.returncode,
        }
    elif atype == 'script':
        # 特殊脚本待实现
        return {'success': False, 'stdout': 'script type not yet implemented'}
    else:
        return {'success': False, 'stdout': f'unknown action type: {atype}'}


def run_scheduler():
    """主调度逻辑"""
    plan = load_plan()
    log = load_log()
    now = datetime.datetime.now()
    triggered = []

    for p in plan['plans']:
        if not p.get('enabled', True):
            continue

        p_id = p['id']
        p_name = p['name']
        schedule = p['schedule']
        next_run = p.get('next_run')

        should_run = False
        delay = 0

        if next_run is None:
            # 从未运行过，初始化next_run
            next_run_dt = calc_next_run(schedule, now)
            p['next_run'] = next_run_dt.strftime('%Y-%m-%d %H:%M:%S')
            should_run = True
        else:
            next_run_dt = datetime.datetime.strptime(next_run, '%Y-%m-%d %H:%M:%S')
            delay = (now - next_run_dt).total_seconds()

            if delay >= 0:
                should_run = True

        if should_run:
            # 检查是否超过宽限期
            grace = p.get('grace_period', 0)
            if delay > grace:
                missed = p.get('missed_action', '')
                if '跳过' in missed:
                    # 跳过这次，重新计算next_run
                    next_run_dt = calc_next_run(schedule, now)
                    p['next_run'] = next_run_dt.strftime('%Y-%m-%d %H:%M:%S')
                    log_entry = {
                        'id': p_id,
                        'name': p_name,
                        'status': 'skipped',
                        'reason': f'missed by {int(delay)}s (grace={grace}s)',
                        'timestamp': now.strftime('%Y-%m-%d %H:%M:%S'),
                    }
                    log.append(log_entry)
                    continue
                elif '立即' in missed:
                    pass  # 立即执行
                else:
                    continue  # 其他missed_action

            # 执行
            result = exec_action(p['action'])
            p['last_run'] = now.strftime('%Y-%m-%d %H:%M:%S')
            p['run_count'] += 1
            if result['success']:
                p['success_count'] += 1

            next_run_dt = calc_next_run(schedule, now)
            p['next_run'] = next_run_dt.strftime('%Y-%m-%d %H:%M:%S')

            log_entry = {
                'id': p_id,
                'name': p_name,
                'status': 'ok' if result['success'] else 'fail',
                'stdout': result['stdout'][:100],
                'stderr': result['stderr'][:100],
                'returncode': result['returncode'],
                'timestamp': now.strftime('%Y-%m-%d %H:%M:%S'),
            }
            log.append(log_entry)
            triggered.append({'id': p_id, 'name': p_name, 'status': log_entry['status']})

    # 保存
    save_plan(plan)
    save_log(log[-200:])  # 只保留最近200条

    return triggered


def show_status():
    """显示当前所有计划状态"""
    plan = load_plan()
    log = load_log()
    now = datetime.datetime.now()

    print('═' * 60)
    print(f'  计焕调度状态 @ {now.strftime("%Y-%m-%d %H:%M:%S")}')
    print('═' * 60)
    print()

    for p in plan['plans']:
        enabled = '🟢' if p.get('enabled', True) else '🔴'
        name = p['name']
        last_run = (p.get('last_run') or '从未运行')[:16]
        next_run = (p.get('next_run') or '待初始化')[:16]
        run_cnt = p.get('run_count', 0)
        ok_cnt = p.get('success_count', 0)

        print(f'  {enabled} {name}')
        print(f'      上次: {last_run}  下次: {next_run}  执行: {run_cnt}次  成功: {ok_cnt}次')
        print()

    # 最近5条日志
    print('─' * 60)
    print('  最近执行日志（最后5条）')
    print('─' * 60)
    for entry in log[-5:]:
        s = entry['status']
        icon = '✅' if s == 'ok' else ('⚠️' if s == 'skipped' else '❌')
        print(f'  {icon} [{entry["timestamp"][:19]}] {entry["name"]}: {s}')
        if entry.get('stdout'):
            print(f'     out: {entry["stdout"]}')


def run_immediate(plan_id):
    """强制立即运行某个计划"""
    plan = load_plan()
    log = load_log()
    now = datetime.datetime.now()

    for p in plan['plans']:
        if p['id'] == plan_id:
            result = exec_action(p['action'])
            p['last_run'] = now.strftime('%Y-%m-%d %H:%M:%S')
            p['run_count'] += 1
            if result['success']:
                p['success_count'] += 1

            next_run_dt = calc_next_run(p['schedule'], now)
            p['next_run'] = next_run_dt.strftime('%Y-%m-%d %H:%M:%S')

            log_entry = {
                'id': p['id'],
                'name': p['name'],
                'status': 'ok' if result['success'] else 'fail',
                'stdout': result['stdout'][:100],
                'stderr': result['stderr'][:100],
                'returncode': result['returncode'],
                'timestamp': now.strftime('%Y-%m-%d %H:%M:%S'),
            }
            log.append(log_entry)

            save_plan(plan)
            save_log(log[-200:])

            print(f'✅ {p["name"]} 执行完毕: {log_entry["status"]}')
            print(f'   out: {log_entry["stdout"]}')
            if log_entry['stderr']:
                print(f'   err: {log_entry["stderr"]}')
            return

    print(f'❌ 未找到计划: {plan_id}')


def init_plan():
    """初始化所有计划的next_run"""
    plan = load_plan()
    now = datetime.datetime.now()
    initialized = 0

    for p in plan['plans']:
        if p['next_run'] is None:
            next_run_dt = calc_next_run(p['schedule'], now)
            p['next_run'] = next_run_dt.strftime('%Y-%m-%d %H:%M:%S')
            initialized += 1

    save_plan(plan)
    print(f'✅ 已初始化 {initialized} 个计划')
    show_status()


if __name__ == '__main__':
    if len(sys.argv) < 2:
        triggered = run_scheduler()
        if triggered:
            for t in triggered:
                icon = '✅' if t['status'] == 'ok' else '❌'
                print(f'{icon} [{t["id"]}] {t["name"]}')
        else:
            print('⏭️ 本次无到期计划')
    elif '--status' in sys.argv:
        show_status()
    elif sys.argv[1] == '--run' and len(sys.argv) > 2:
        run_immediate(sys.argv[2])
    elif '--init' in sys.argv:
        init_plan()
    else:
        print(__doc__)
