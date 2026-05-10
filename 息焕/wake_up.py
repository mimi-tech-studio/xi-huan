#!/usr/bin/env python3
"""
息焕（全息唤醒引擎）— wake_up.py
session启动或心跳时运行，生成息焕卷轴唤醒报告。

用法:
  python3 solutions/mimo_recovery/wake_up.py          # 完整扫描+输出报告
  python3 solutions/mimo_recovery/wake_up.py --light   # 快速检查（心跳用）
  python3 solutions/mimo_recovery/wake_up.py --save    # 生成并保存卷轴
"""

import sqlite3, json, datetime, os, sys

DB_PATH = '/Users/yiran/Documents/mine/work/svn/mine/mine/000521.ai_damimi/000000.mimi_base/000006.mimi_memory/mimi_permanent.db'
WORKSPACE = '/Users/yiran/.openclaw/workspace'
CACHE_FILE = os.path.join(os.path.dirname(__file__), 'scroll_cache.json')

# 类型名称映射
TYPE_NAMES = {
    1000000000: '项目', 1000100000: 'Web项目', 1000200000: '移动项目',
    1000300000: '后端项目', 1000400000: '前端项目', 1000500000: '学习项目',
    2000000000: '文件', 2000100000: '文本', 2000100020: 'Markdown',
    2000100050: 'Python', 2000100060: 'JavaScript',
    3000000000: '任务', 3000100000: '普通任务', 3000200000: '定时任务',
}

STATUS_NAMES = {
    1000100000: '草稿', 1000200000: '活跃', 1000300000: '暂停',
    1000400000: '已完成', 1000500000: '归档',
    2000100000: '草稿', 2000200000: '已发布', 2000300000: '已修改',
    2000400000: '归档',
    3000100000: '待开始', 3000200000: '进行中', 3000300000: '已完成',
}

def get_db():
    db = sqlite3.connect(DB_PATH)
    db.execute('PRAGMA journal_mode=WAL')
    db.row_factory = sqlite3.Row
    return db

def type_name(code):
    return TYPE_NAMES.get(code, f'类型#{code}')

def status_name(code):
    return STATUS_NAMES.get(code, f'状态#{code}')


class WakeUp:
    def __init__(self, light=False):
        self.light = light
        self.report = {
            'generated_at': datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'asset_count': {'projects': 0, 'files': 0, 'tasks': 0},
            'active_assets': [],
            'blocked_assets': [],
            'recent_designs': [],
            'evolutions': [],
            'recommendations': [],
        }
        self.db = get_db()

    def scan(self):
        """全息扫描"""
        rows = self.db.execute('SELECT * FROM asset_metadata ORDER BY asset_type, name').fetchall()
        for row in rows:
            r = dict(row)
            atype = r['asset_type']
            status = r['status']

            # 分类计数
            if atype >= 3000000000:
                self.report['asset_count']['tasks'] += 1
            elif atype >= 2000000000:
                self.report['asset_count']['files'] += 1
            elif atype >= 1000000000:
                self.report['asset_count']['projects'] += 1

            # 活跃资产（in_progress/published/active）
            if status in (1000200000, 2000200000, 3000200000):
                self.report['active_assets'].append({
                    'name': r['name'],
                    'type': type_name(atype),
                    'status': status_name(status),
                    'reason': (r.get('reason', '') or '')[:60],
                    'progress': (r.get('design_process', '') or '')[:80],
                    'notes': (r.get('notes', '') or '')[:80],
                    'uid': r['uid'][:12],
                })

            # 阻塞状态
            if status == 1000300000:
                self.report['blocked_assets'].append({
                    'name': r['name'],
                    'reason': (r.get('notes', '') or '')[:80],
                })

            # 最近设计过程（有design_process的记录）
            dp = r.get('design_process', '') or ''
            if dp and len(dp) > 10:
                self.report['recent_designs'].append({
                    'name': r['name'],
                    'dp': dp[:80],
                })

        # 按sort_order排序活跃资产
        self.report['active_assets'].sort(key=lambda x: len(x.get('progress', '')), reverse=True)

        # 读取进化记录
        evos = self.db.execute('''
            SELECT e.*, a.name as asset_name
            FROM evolutions e
            JOIN asset_metadata a ON a.uid = e.asset_uid
            ORDER BY e.created_at DESC
            LIMIT 20
        ''').fetchall()
        for e in evos:
            self.report['evolutions'].append({
                'name': e['asset_name'],
                'version': e['version'],
                'title': e['title'],
                'summary': e['summary'],
                'created_at': e['created_at'][:16],
            })

        # 生成推荐
        self._recommend()

    def _recommend(self):
        """生成下一步行动建议"""
        # P0优先
        for a in self.report['active_assets']:
            if 'P0' in a.get('notes', '') or 'P0' in a.get('reason', ''):
                self.report['recommendations'].append(f'🔴 [高优] {a["name"]}: {a["progress"][:40] or a["reason"][:40]}')

        # 阻塞资产
        for b in self.report['blocked_assets']:
            self.report['recommendations'].append(f'🚫 [阻塞] {b["name"]}: {b["reason"][:40]}')

        # 最近更新
        for d in self.report['recent_designs'][:3]:
            self.report['recommendations'].append(f'📝 [最近] {d["name"]}: {d["dp"][:40]}')

        if not self.report['recommendations']:
            self.report['recommendations'].append('💤 无活跃任务，建议进入学习模式')

    def generate_scroll(self):
        """生成息焕卷轴"""
        c = self.report
        scroll = f"""
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  息焕卷轴 · 蜜幂全息唤醒报告
  {c['generated_at']}
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

📊 资产全景
  项目: {c['asset_count']['projects']}个
  文件: {c['asset_count']['files']}个
  任务: {c['asset_count']['tasks']}个

🎯 活跃资产（{len(c['active_assets'])}项）
"""
        for a in c['active_assets']:
            scroll += f"  [{a['type']}] {a['name']} ({a['status']})\n"
            if a['reason']:
                scroll += f"    原因: {a['reason']}...\n"
            if a['progress']:
                scroll += f"    进度: {a['progress']}...\n"

        if c['blocked_assets']:
            scroll += f"\n🚫 阻塞资产（{len(c['blocked_assets'])}项）\n"
            for b in c['blocked_assets']:
                scroll += f"  {b['name']}: {b['reason']}\n"

        if c['recent_designs']:
            scroll += f"\n🧠 最近设计过程\n"
            for d in c['recent_designs'][:5]:
                scroll += f"  {d['name']}: {d['dp']}...\n"

        if c['evolutions']:
            scroll += f"\n🔄 进化迭代史\n"
            for e in c['evolutions']:
                scroll += f"  [{e['version']}] {e['name']}: {e['title']} — {e['summary']}\n"

        scroll += f"\n⏭️ 推荐下一步\n"
        for r in c['recommendations'][:5]:
            scroll += f"  → {r}\n"

        scroll += f"\n━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        return scroll

    def save_cache(self, scroll):
        """保存卷轴缓存"""
        cache = {
            'generated_at': self.report['generated_at'],
            'scroll': scroll,
            'summary': {
                'projects': self.report['asset_count']['projects'],
                'files': self.report['asset_count']['files'],
                'tasks': self.report['asset_count']['tasks'],
                'active': len(self.report['active_assets']),
                'blocked': len(self.report['blocked_assets']),
            }
        }
        with open(CACHE_FILE, 'w', encoding='utf-8') as f:
            json.dump(cache, f, ensure_ascii=False, indent=2)
        return cache

    def run(self):
        """主执行入口"""
        self.scan()
        scroll = self.generate_scroll()
        return scroll


def main():
    light = '--light' in sys.argv
    save = '--save' in sys.argv

    wu = WakeUp(light=light)
    scroll = wu.run()
    print(scroll)

    if save:
        wu.save_cache(scroll)
        print(f'💾 卷轴已缓存到 {CACHE_FILE}')


if __name__ == '__main__':
    main()
