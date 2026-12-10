import io
import json
import re
import tempfile
import unittest
from pathlib import Path
from PIL import Image
from toolchain_demo import app
from s028 import state


class S028Test(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        app.config.update(TESTING=True,S028_DB=str(Path(self.tmp.name)/'state.sqlite3'),S028_MEDIA_DIR=str(Path(self.tmp.name)/'media'))
        self.client=app.test_client()
    def tearDown(self): self.tmp.cleanup()
    def switch(self,role): self.client.post('/data/s028/role',data={'role':role})
    def post(self,action,**body): return self.client.post('/data/s028/api/'+action,json=body)
    def data(self):
        with app.app_context(),state() as s: return json.loads(json.dumps(s))
    def upload_video(self):
        sample=Path('static/s028/media/collection-demo.mp4').read_bytes()
        response=self.client.post('/data/s028/upload-video',data={'video':(io.BytesIO(sample),'workspace.mp4')})
        self.assertEqual(response.status_code,200)
        return response.json['url']
    def house(self,**override):
        return dict(province='北京市',city='北京市',district='朝阳区',place_id='A009',address_detail='3号楼2单元501室',area=80,scene='家庭',attribute='真实家庭',workspaces=['厨房'],photos={'厨房':['/static/annotation_workbench/assets/frame.png']},videos={'厨房':self.upload_video()},props=['P01'],**override)
    def test_supplier_review_reject_and_resubmit(self):
        self.switch('supplier')
        result=self.post('home-save',**self.house());self.assertEqual(result.status_code,200)
        id=result.json['id'];h=next(h for h in self.data()['homes'] if h['id']==id)
        self.assertEqual((h['status'],h['task_limit']),('待审核',1));self.assertNotIn('hour_limit',h)
        self.assertEqual(self.post('home-submit',id=id).status_code,200)
        self.switch('admin')
        self.assertEqual(self.post('home-review',id=id,decision='驳回',hour_limit=40,task_limit=1,reason='').status_code,400)
        self.assertEqual(self.post('home-review',id=id,decision='驳回',hour_limit=40,task_limit=1,reason='照片不清晰').status_code,200)
        self.switch('supplier');self.assertEqual(self.post('home-save',id=id,**self.house()).status_code,200)
        self.assertEqual(self.post('home-submit',id=id).status_code,200)
        self.switch('admin');self.assertEqual(self.post('home-review',id=id,decision='通过',hour_limit=30,unlimited=True).status_code,200)
        h=next(h for h in self.data()['homes'] if h['id']==id);self.assertNotIn('hour_limit',h);self.assertIsNone(h['task_limit'])
    def test_home_area_requires_positive_integer_for_both_roles(self):
        for role in ('admin', 'supplier'):
            self.switch(role)
            for area in (0, -1, 3.01):
                body = self.house(); body['area'] = area
                self.assertEqual(self.post('home-save', **body).status_code, 400)

    def test_every_workspace_photo_required(self):
        self.switch('supplier');body=self.house();body['workspaces']=['厨房','客厅']
        self.assertEqual(self.post('home-save',**body).status_code,400)
    def test_admin_create_no_review(self):
        r=self.post('home-save',**self.house(),hour_limit=35,task_limit=2)
        self.assertEqual(r.status_code,200);self.assertEqual(self.data()['homes'][-1]['status'],'已通过')
    def test_supplier_isolation_and_admin_permissions(self):
        self.switch('supplier')
        self.assertEqual(self.post('prop-save',category='水果',name='榴莲').status_code,403)
        self.assertEqual(self.post('home-save',id='H004',**self.house()).status_code,403)
        self.assertEqual(self.client.get('/data/s028/tasks').status_code,404)
        html=self.client.get('/data/s028/homes').get_data(as_text=True)
        payload=json.loads(re.search(r'<script id="s28Payload"[^>]*>(.*?)</script>',html,re.S).group(1))
        self.assertTrue(all(h['supplier_id']=='01' for h in payload['homes']))
    def test_categories_props_and_requests(self):
        self.assertEqual(self.post('category-save',name='文具',code='stationery').status_code,200)
        self.assertEqual(self.post('prop-save',category='文具',name='笔',code='writing_pen').status_code,200)
        prop=self.data()['props'][-1]
        self.assertEqual(self.post('prop-save',id=prop['id'],category='文具',name='铅笔',code='writing_pencil').status_code,400)
        self.assertEqual(self.post('prop-save',id=prop['id'],category='文具',name='铅笔',code='writing_pen').status_code,200)
        self.assertEqual(self.post('category-delete',name='文具').status_code,400)
        self.assertEqual(self.post('prop-delete',id=prop['id']).status_code,200)
        self.assertEqual(self.post('category-delete',name='文具').status_code,200)
        self.switch('supplier');self.assertEqual(self.post('prop-request',category='水果',name='榴莲').status_code,200)
        rid=self.data()['prop_requests'][-1]['id'];self.switch('admin')
        self.assertEqual(self.post('prop-review',id=rid,decision='通过').status_code,200)
        self.assertTrue(any(p['name']=='榴莲' for p in self.data()['props']))
    def test_upload_verifies_images(self):
        self.assertEqual(self.client.post('/data/s028/upload',data={'photo':(io.BytesIO(b'bad'),'image.jpg')}).status_code,400)
        buf=io.BytesIO();Image.new('RGB',(10,10)).save(buf,'PNG');buf.seek(0)
        r=self.client.post('/data/s028/upload',data={'photo':(buf,'photo.png')});self.assertEqual(r.status_code,200);self.assertTrue(r.json['url'].startswith('data:image/jpeg;base64,'))
    def test_role_navigation_and_pages(self):
        for p in ('homes','props'): self.assertEqual(self.client.get('/data/s028/'+p).status_code,200)
        self.switch('supplier');s=self.client.get('/data/s028/homes').get_data(as_text=True)
        self.assertNotIn('href="/data/s028/self-check"',s);self.assertNotIn('href="/data/s028/props"',s)
    def test_limits_and_duplicate_validation(self):
        body=self.house();body['area']=-5;self.assertEqual(self.post('home-save',**body).status_code,400)
        self.assertEqual(self.post('prop-delete',id='P01').status_code,400)
        self.assertEqual(self.post('home-review',id='H001',decision='通过').status_code,400)

    def test_original_pages_are_reused(self):
        self.assertEqual(self.client.get('/data/s028/plans').location, '/data/collection-plans/assigned')
        self.assertEqual(self.client.get('/data/s028/users').status_code, 200)
        s=self.client.get('/data/s028/homes').get_data(as_text=True)
        self.assertTrue(s.index('s28-rolebar--sidebar') < s.index('</aside>'))
    def test_structured_address_selection_and_duplicates(self):
        first=self.post('home-save',**self.house())
        self.assertEqual(first.status_code,200)
        second=self.house();second['address_detail']='３号楼 ２单元 ５０１室'
        self.assertEqual(self.post('home-save',**second).status_code,400)
        second['address_detail']='3号楼2单元502室'
        self.assertEqual(self.post('home-save',**second).status_code,200)
        second['place_id']='A003'
        self.assertEqual(self.post('home-save',**second).status_code,400)
    def test_draft_partial_save_edit_and_submit(self):
        self.switch('supplier')
        r=self.post('home-draft',area='',scene='家庭',workspaces=[],photos={},props=[])
        self.assertEqual(r.status_code,200)
        ident=r.json['id']
        h=next(h for h in self.data()['homes'] if h['id']==ident)
        self.assertTrue(h['is_draft']);self.assertEqual(h['status'],'待审核')
        self.switch('admin')
        self.assertEqual(self.post('home-review',id=ident,decision='通过').status_code,400)
        self.switch('supplier')
        self.assertEqual(self.post('home-save',id=ident,**self.house()).status_code,200)
        h=next(h for h in self.data()['homes'] if h['id']==ident)
        self.assertFalse(h['is_draft']);self.assertEqual(h['status'],'待审核')
    def test_draft_checks_duplicates_only_on_submit(self):
        self.assertEqual(self.post('home-save',**self.house()).status_code,200)
        r=self.post('home-draft',**self.house())
        self.assertEqual(r.status_code,200)
        self.assertEqual(self.post('home-save',id=r.json['id'],**self.house()).status_code,400)


    def test_home_editor_routes_and_scope(self):
        self.switch('supplier')
        html=self.client.get('/data/s028/homes/new').get_data(as_text=True)
        self.assertIn('id="s28Editor"',html)
        self.assertIn('房源填写导航',html)
        self.assertEqual(self.client.get('/data/s028/homes/H003/edit').status_code,200)
        self.assertEqual(self.client.get('/data/s028/homes/H001/edit').status_code,403)
        self.assertEqual(self.client.get('/data/s028/homes/H004/edit').status_code,404)
        self.assertEqual(self.client.get('/data/s028/homes/unknown/edit').status_code,404)

    def test_workspace_media_requirements_and_draft(self):
        self.switch('supplier')
        body=self.house()
        video=body['videos']['厨房']
        self.assertEqual(self.client.get(video).status_code,200)
        for images in ([], ['/static/annotation_workbench/assets/frame.png']*4):
            body['photos']['厨房']=images
            self.assertEqual(self.post('home-save',**body).status_code,400)
        body['photos']['厨房']=['/static/annotation_workbench/assets/frame.png']*3
        body['videos']={}
        self.assertEqual(self.post('home-save',**body).status_code,400)
        body['videos']={'厨房':'https://example.test/not-uploaded.mp4'}
        self.assertEqual(self.post('home-save',**body).status_code,400)
        body['videos']={'厨房':video}
        draft=self.post('home-draft',**body)
        ident=draft.json['id']
        self.assertEqual(next(h for h in self.data()['homes'] if h['id']==ident)['videos'],body['videos'])
        self.assertEqual(self.post('home-save',id=ident,**body).status_code,200)
        bad=self.client.post('/data/s028/upload-video',data={'video':(io.BytesIO(b'not a video'),'fake.mp4')})
        self.assertEqual(bad.status_code,400)

    def test_direct_submit_and_status_guards(self):
        self.switch('supplier')
        response=self.post('home-draft',**self.house())
        ident=response.json['id']
        self.assertEqual(self.post('home-submit',id=ident).status_code,200)
        self.assertEqual(next(h for h in self.data()['homes'] if h['id']==ident)['status'],'审核中')
        self.assertEqual(self.post('home-submit',id=ident).status_code,400)
        self.assertEqual(self.post('home-draft',id=ident,**self.house()).status_code,400)
        self.switch('admin')
        self.assertEqual(self.post('home-review',id=ident,decision='驳回',reason='补充视频').status_code,200)
        self.switch('supplier')
        self.assertEqual(self.post('home-submit',id=ident).status_code,200)
        self.assertEqual(self.post('home-submit',id='H004').status_code,403)
        draft=self.post('home-draft',photos={},props=[],workspaces=[])
        self.assertEqual(self.post('home-submit',id=draft.json['id']).status_code,400)


    def test_catalog_and_instruction_matching(self):
        from s028_catalog import instruction_matches
        data=self.data()
        self.assertGreater(len(data['props']),80)
        task=data['tasks'][0]
        matches=instruction_matches(data,task)
        self.assertTrue(any(i['id']=='100021' for i in matches))
        self.assertTrue(all(len(i['packages'])==len(set(i['packages'])) for i in matches))
        target=next(h for h in data['homes'] if h['id']==task['home_id'])
        target['props']=['P01']
        self.assertEqual(instruction_matches(data,task),[])
        target['props']=[p['id'] for p in data['props']]
        task['plan_type']='无指令'
        self.assertEqual(instruction_matches(data,task),[])



    def test_mock_draft_completed_task_and_record_schema(self):
        data=self.data()
        drafts=[h for h in data['homes'] if h['status']=='待审核']
        self.assertTrue(any(h.get('is_draft') and h['supplier_id']=='01' for h in drafts))
        task=next(t for t in data['tasks'] if '已达上限' in t['name'])
        records=[r for r in data['records'] if r['task_id']==task['id']]
        self.assertFalse(task['enabled'])
        self.assertEqual(sum(r['duration'] for r in records), task['hour_limit']*3600)
        self.assertEqual({r['result'] for r in records},{'无需自检'})
        self.assertEqual({r['collection_result'] for r in records},{'成功','失败'})
        self.assertEqual({r['qc_progress'] for r in records},{'未开始','待处理','处理中','已归档'})
        self.assertEqual(len({r['serial_no'] for r in data['records']}),len(data['records']))
        self.assertEqual(self.post('task-toggle',id=task['id'],enabled=True).status_code,404)
        self.assertEqual(len(self.data()['tasks']),len(data['tasks']))
        for current in data['tasks']:
            results={r['result'] for r in data['records'] if r['task_id']==current['id']}
            self.assertFalse('无需自检' in results and len(results)>1)


    def test_review_sample_history_is_chronological_and_preserves_real_entries(self):
        data=self.data()
        approved=next(h for h in data['homes'] if h['id']=='H001')
        self.assertEqual([e['action'] for e in approved['history']],['提交审核','驳回','重新提交','通过'])
        self.assertEqual([e['time'] for e in approved['history']],sorted(e['time'] for e in approved['history']))
        self.assertTrue(approved['history'][1]['reason'])
        self.assertEqual(next(h for h in data['homes'] if h['id']=='H003')['history'][-1]['action'],'驳回')
        custom=[dict(action='提交审核',actor='供应商01',time='2026-10-20 09:00',reason=''),dict(action='通过',actor='管理员',time='2026-10-20 10:00',reason='')]
        with app.app_context(),state() as saved:
            saved.pop('history_samples_v4')
            next(h for h in saved['homes'] if h['id']=='H001')['history']=custom
        self.assertEqual(next(h for h in self.data()['homes'] if h['id']=='H001')['history'],custom)

    def test_admin_hides_supplier_drafts_and_preserves_supplier_view(self):
        def payload():
            html=self.client.get('/data/s028/homes').get_data(as_text=True)
            return json.loads(re.search(r'<script id="s28Payload"[^>]*>(.*?)</script>',html,re.S).group(1))
        self.assertFalse(any(h['status']=='待审核' for h in payload()['homes']))
        self.switch('supplier')
        self.assertTrue(any(h['status']=='待审核' for h in payload()['homes']))

    def test_english_identifiers_validation_and_rename(self):
        data=self.data()
        self.assertTrue(all(re.fullmatch('[A-Za-z][A-Za-z0-9_]*',p['code']) for p in data['props']))
        self.assertEqual(self.post('category-save',name='测试类型',code='test_category').status_code,200)
        self.assertEqual(self.post('category-save',name='重复标识',code='TEST_CATEGORY').status_code,400)
        self.assertEqual(self.post('category-save',name='无效标识',code='中文').status_code,400)
        self.assertEqual(self.post('prop-save',category='测试类型',name='示例道具',code='sample_prop').status_code,200)
        prop=self.data()['props'][-1]
        self.assertEqual(self.post('prop-save',category='水果',name='新道具',code='SAMPLE_PROP').status_code,400)
        self.assertEqual(self.post('prop-save',category='测试类型',name='缺标识').status_code,400)
        self.assertEqual(self.post('prop-save',id=prop['id'],category='测试类型',name='更新道具',code='updated_prop').status_code,400)
        self.assertEqual(self.post('prop-save',id=prop['id'],category='测试类型',name='更新道具',code='sample_prop').status_code,200)
        self.assertEqual(self.post('category-save',previous='测试类型',name='更新类型',code='updated_category').status_code,400)
        self.assertEqual(self.post('category-save',previous='测试类型',name='更新类型',code='test_category').status_code,200)
        data=self.data()
        self.assertEqual(next(p for p in data['props'] if p['id']==prop['id'])['category'],'更新类型')
        self.assertEqual(data['category_codes']['更新类型'],'test_category')
        self.assertNotIn('测试类型',data['category_codes'])



if __name__=='__main__':unittest.main()
