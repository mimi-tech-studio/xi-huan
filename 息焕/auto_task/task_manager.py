#!/usr/bin/env python3
"""
息焕·AutoTask — 任务融合子系统
================================
把任务变成进化的一部分——不是"完成任务"，是"融合任务成为能力"。

用法:
  python3 息焕/auto_task/task_manager.py list           # 所有活跃任务
  python3 息焕/auto_task/task_manager.py status <uid>    # 某个任务详情
  python3 息焕/auto_task/task_manager.py advance         # 自动推进当前任务
  python3 息焕/auto_task/task_manager.py next            # 推荐下一个任务
"""

import sys, os, json, datetime, sqlite3

DB_PATH = '/Users/yiran/Documents/mine/work/svn/mine/mine/000521.ai_damimi/000000.mimi_base/000006.mimi_memory/mimi_permanent.db'
WORKSPACE = '/Users/yiran/.openclaw/workspace'

# 任务状态编码
TASK_PENDING = 3000100000
TASK_IN_PROGRESS = 3000200000
TASK_COMPLETED = 3000300000

STATUS_LABEL = {
    TASK_PENDING: '📋 待开始',
    TASK_IN_PROGRESS: '🔄 进行中',
    TASK_COMPLETED: '✅ 已完成',
}

def get_db():
    db = sqlite3.connect(DB_PATH)
    db.execute('PRAGMA journal_mode=WAL')
    db.row_factory = sqlite3.Row
    return db


def list_tasks(status_filter=None):
    """列出所有任务（asset_type=3000000000的资产）"""
    db = get_db()
    where = ''
    params = []
    if status_filter:
        where = 'AND status = ?'
        params.append(status_filter)

    rows = db.execute(f'''
        SELECT uid, name, status, reason, purpose, design_process, notes,
               created_at, updated_at, sort_order
        FROM asset_metadata
        WHERE asset_type >= 3000000000 AND asset_type < 4000000000 {where}
        ORDER BY sort_order, updated_at DESC
    ''', params).fetchall()
    db.close()
    return [dict(r) for r in rows]


def task_status(uid):
    """查看单个任务详情"""
    db = get_db()
    row = db.execute('SELECT * FROM asset_metadata WHERE uid = ?', (uid,)).fetchone()
    db.close()
    if not row:
        return None
    return dict(row)


def next_task():
    """推荐下一个最该做的任务"""
    db = get_db()
    # 先找in_progress的
    row = db.execute('''
        SELECT uid, name, reason, design_process, notes, sort_order
        FROM asset_metadata
        WHERE asset_type >= 3000000000 AND status = ?
        ORDER BY sort_order ASC, updated_at ASC
        LIMIT 1
    ''', (TASK_IN_PROGRESS,)).fetchone()

    if row:
        return {'task': dict(row), 'reason': '已有进行中任务，继续推进'}

    # 再找pending中优先级最高的
    row = db.execute('''
        SELECT uid, name, reason, design_process, notes, sort_order
        FROM asset_metadata
        WHERE asset_type >= 3000000000 AND status = ?
        ORDER BY sort_order ASC, created_at ASC
        LIMIT 1
    ''', (TASK_PENDING,)).fetchone()

    if row:
        return {'task': dict(row), 'reason': '无进行中任务，推荐下一个待开始'}

    db.close()
    return {'task': None, 'reason': '暂无待处理任务'}


def advance_task(uid=None):
    """自动推进：读取任务进度→确认下一步→更新design_process"""
    db = get_db()

    if uid:
        row = db.execute('SELECT * FROM asset_metadata WHERE uid = ?', (uid,)).fetchone()
    else:
        # 自动选一个进行中的
        row = db.execute('''
            SELECT * FROM asset_metadata
            WHERE asset_type >= 3000000000 AND status = ?
            ORDER BY sort_order ASC, updated_at ASC
            LIMIT 1
        ''', (TASK_IN_PROGRESS,)).fetchone()

    if not row:
        print('⏭️ 无任务可推进')
        db.close()
        return

    task = dict(row)
    now = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')

    print(f'🔄 推进任务: {task["name"]}')
    print(f'   UID: {task["uid"]}')
    print(f'   当前状态: {STATUS_LABEL.get(task["status"], "未知")}')
    print(f'   原因: {task.get("reason", "")[:60]}')
    if task.get('design_process'):
        print(f'   进度: {task["design_process"]}')
    else:
        print(f'   进度: (无进度记录)')

    # 标记为in_progress
    if task['status'] == TASK_PENDING:
        db.execute('UPDATE asset_metadata SET status = ?, updated_at = ?, updater = ? WHERE uid = ?',
            (TASK_IN_PROGRESS, now, '蜜幂(息焕)', task['uid']))
        print(f'   📝 状态: 待开始 → 进行中')

    db.execute('UPDATE asset_metadata SET updated_at = ?, updater = ? WHERE uid = ?',
        (now, '蜜幂(息焕)', task['uid']))
    db.commit()
    db.close()

    return task


def register_task(name, reason, purpose, significance, effect='',
                  design_philosophy='', design_process='', notes='',
                  sort_order=5, status='task.pending'):
    """注册一个新任务"""
    import uuid as uuid_mod
    from tools.asset_register import register

    task = register({
        'name': name,
        'path_abs': '',
        'path_rel': '',
        'root_path': WORKSPACE,
        'asset_type': 'task.normal',
        'reason': reason,
        'purpose': purpose,
        'significance': significance,
        'effect': effect,
        'design_philosophy': design_philosophy,
        'design_process': design_process,
        'notes': notes,
        'status': status,
        'sort_order': sort_order,
    })
    return task


def show_summary():
    """显示任务概览"""
    tasks = list_tasks()
    in_progress = [t for t in tasks if t['status'] == TASK_IN_PROGRESS]
    pending = [t for t in tasks if t['status'] == TASK_PENDING]
    completed = [t for t in tasks if t['status'] == TASK_COMPLETED]

    print(f'📊 任务概览')
    print(f'   进行中: {len(in_progress)}')
    print(f'   待开始: {len(pending)}')
    print(f'   已完成: {len(completed)}')
    print()

    if in_progress:
        print('🔄 进行中:')
        for t in in_progress:
            progress = t.get('design_process', '')[:50]
            print(f'   {t['name']}')
            if progress:
                print(f'     进度: {progress}')

    if pending:
        print(f'\n📋 待开始:')
        for t in pending:
            print(f'   {t['name']} — {t.get("reason","")[:50]}')


def auto_execute(task_uid):
    """
    根据任务ID，自动执行对应的推进动作。
    核心逻辑：读取任务的design_process/notes → 判断下一步 → 执行。
    当前支持：
    - 编码类任务：尝试找到对应的文件路径（从notes或关联文件）
    - 学习类任务：输出学习建议
    - 阻塞类任务：提示阻塞项
    """
    db = get_db()
    row = db.execute('SELECT * FROM asset_metadata WHERE uid = ?', (task_uid,)).fetchone()
    if not row:
        print(f'❌ 未找到任务: {task_uid}')
        db.close()
        return
    task = dict(row)
    db.close()

    now = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    notes = task.get('notes') or ''
    design_process = task.get('design_process') or ''
    name = task['name']

    print(f'🎯 自动执行: {name}')

    # 检查是否阻塞
    if '阻塞' in notes or 'block' in notes.lower():
        blocker = notes.split('阻塞')[1].split('，')[0] if '阻塞' in notes else ''
        print(f'   ⛔ 阻塞项: {blocker.strip()}')
        print(f'   💡 建议: 检查阻塞条件是否已满足，或继续预研替代方案')
        return

    # 编码类任务：找关联文件路径
    if '编码' in name or '实现' in name or '编码' in notes:
        # 从notes或design_process提取文件路径
        import re
        paths = re.findall(r'[a-zA-Z/_\-.]+\.py', design_process + notes)
        if paths:
            for p in paths[:3]:
                fp = os.path.join(WORKSPACE, p.lstrip('/'))
                if os.path.exists(fp):
                    print(f'   📄 关联文件: {p}')
        print(f'   📝 当前进度: {design_process[:80] if design_process else "(无记录)"}')
        print(f'   💡 建议: 检查文件完整性 → 补充设计过程 → 标记完成')

    # 学习类任务
    elif '学习' in name or '知识' in name or '积累' in name:
        print(f'   📚 进度: {design_process[:100] if design_process else "(无记录)"}')
        print(f'   💡 建议: 继续产出下一篇知识资产')

    # 部署/启动类
    elif '部署' in name or '启动' in name or 'SSH' in name:
        print(f'   🔧 需要外部环境支持，检查条件是否就绪')

    else:
        print(f'   📝 进度: {design_process[:80] if design_process else "(无记录)"}')
        print(f'   💡 建议: 手动补充具体动作')

    # 更新updated_at
    db2 = get_db()
    db2.execute('UPDATE asset_metadata SET updated_at = ?, updater = ? WHERE uid = ?',
        (now, '蜜幂(息焕/AutoTask)', task_uid))
    db2.commit()
    db2.close()


# 扩展CLI支持 --exec
if __name__ == '__main__':
    if len(sys.argv) < 2:
        show_summary()
        sys.exit(0)

    cmd = sys.argv[1]

    if cmd == 'list':
        tasks = list_tasks()
        for t in tasks:
            s = STATUS_LABEL.get(t['status'], '?')
            n = t['name'][:40]
            r = (t.get('reason') or '')[:50]
            print('  [%s] %s - %s' % (s, n, r))

    elif cmd == 'status' and len(sys.argv) > 2:
        t = task_status(sys.argv[2])
        if t:
            for k, v in t.items():
                if v:
                    val = str(v)[:120]
                    print('  %s: %s' % (k, val))
        else:
            print('❌ 未找到任务: %s' % sys.argv[2])

    elif cmd == 'advance':
        uid = sys.argv[2] if len(sys.argv) > 2 else None
        advance_task(uid)

    elif cmd == 'execute':
        uid = sys.argv[2] if len(sys.argv) > 2 else None
        if uid:
            auto_execute(uid)
        else:
            print('❌ 请指定任务UID')

    elif cmd == 'next':
        n = next_task()
        if n['task']:
            t = n['task']
            nm = t['name']
            print(f'🎯 推荐: {nm}')
            rs = n['reason']
            print(f'   原因: {rs}')
            rn = t.get('reason','')[:80]
            print(f'   理由: {rn}')
            dp = t.get('design_process')
            if dp:
                print(f'   进度: {dp[:80]}')
        else:
            print(n['reason'])

    else:
        print('未知命令: %s\n%s' % (cmd, __doc__))
