"""Verify the two product views and main-backed navigation integration."""
import json
import re
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path
from toolchain_demo import app
from s028 import navigation


class Sidebar(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.links = []
        self.in_nav = False
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'nav' and attrs.get('class') == 'sider-nav':
            self.in_nav = True
        if self.in_nav and tag == 'a':
            self.links.append(attrs['href'])

    def handle_endtag(self, tag):
        if tag == 'nav':
            self.in_nav = False


class RoleNavigationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        app.config.update(TESTING=True, S028_DB=str(Path(self.tmp.name) / 'state.sqlite3'))
        self.client = app.test_client()

    def tearDown(self):
        self.tmp.cleanup()

    def check_view(self, view, expected):
        self.assertEqual([(group, [item[1] for item in items]) for group, items in navigation(view)], expected)
        if view == 'supplier':
            response = self.client.post('/data/s028/role', data={'role': view}, follow_redirects=True)
            self.assertEqual(response.status_code, 200)
        for path, *_ in [item for _, items in navigation(view) for item in items]:
            with self.subTest(view=view, path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 200)
                html = response.get_data(as_text=True)
                self.assertEqual(Sidebar(html).links, [item[0] for _, items in navigation(view) for item in items])
                self.assertGreater(html.index('aria-label="切换视角"'), html.index('</nav>'))
                self.assertIn('aria-pressed="true"', html)

    def test_admin_view_is_default_on_all_main_and_local_pages(self):
        self.check_view('admin', [
            ('数据采集', ['指令管理', '方案管理', '采集任务', '房源管理', '道具管理']),
            ('数据处理', ['处理任务', '分配管理', '数据管理']),
            ('工作流', ['流程管理', '算子管理']),
            ('配置管理', ['规则管理', '工作台管理']),
            ('运营管理', ['项目管理', '用户组管理', '供应商管理', '权限管理']),
            ('结算管理', ['单价管理', '结算管理']),
        ])

    def test_supplier_view_survives_navigation_and_team_changes(self):
        self.check_view('supplier', [
            ('采集业务', ['采集方案', '房源管理']),
            ('工作台', ['工作台']), ('团队管理', ['团队管理']), ('结算管理', ['结算管理']),
        ])
        response = self.client.post('/data/s028/api/user-save', json={'name': '新采集员', 'phone': '13812345678', 'role': '采集员'})
        self.assertEqual(response.status_code, 200)
        html = self.client.get('/data/s028/users').get_data(as_text=True)
        payload = json.loads(re.search(r'<script id="s28Payload" type="application/json">(.*?)</script>', html, re.S).group(1))
        self.assertTrue(any(user['name'] == '新采集员' for user in payload['users']))
        self.assertEqual(self.client.get('/data/s028/props').status_code, 403)
        self.assertEqual(self.client.get('/data/s028/pricing').status_code, 403)
        response = self.client.post('/data/s028/role', data={'role': 'admin'}, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn('/data/permissions', Sidebar(response.get_data(as_text=True)).links)
