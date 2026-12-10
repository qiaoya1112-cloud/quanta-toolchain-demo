"""Business checks for batch UDAS creation, supplier restrictions and team accounts."""
import json
import re
import tempfile
import unittest
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from toolchain_demo import app
from s028 import state


class UdasBatchAndTeamTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old = {key: app.config.get(key) for key in ('S028_DB','COLLECTION_DEMO_DB','TESTING')}
        app.config.update(TESTING=True, S028_DB=str(Path(self.tmp.name)/'houses.sqlite3'), COLLECTION_DEMO_DB=str(Path(self.tmp.name)/'tasks.sqlite3'))
        self.client = app.test_client()
        with app.app_context(), state() as data:
            for h in data['homes']:
                if h['id'] in ('H001','H005'):
                    h['status']='已通过'; h['task_limit']=2
        self.project = app.config['COLLECTION_PROJECTS'][0]['id']
        self.api = '/api/post-training-collection'

    def tearDown(self):
        app.config.update(self.old)
        self.tmp.cleanup()

    def supplier(self, client=None, supplier='01'):
        with (client or self.client).session_transaction() as session:
            session['s028_role']='supplier'; session['s028_supplier']=supplier

    def body(self, **updates):
        body=dict(name='批量厨房采集', source='udas', mode='自由采集', supplier_id='01', home_ids=['H001','H005'], project=self.project, description='按要求采集', tags=[], generalization=[], self_check=True)
        body.update(updates)
        return body

    def test_batch_atomic_hours_defaults_overrides_and_idempotency(self):
        response=self.client.post(self.api+'/tasks/batch',json=self.body(hours_by_home={'H005':12}),headers={'Idempotency-Key':'batch-test'})
        self.assertEqual(response.status_code,201,response.json)
        tasks=response.json['tasks']
        self.assertEqual([45,12],[t['expected_hours'] for t in tasks])
        self.assertEqual(['H001','H005'],[t['home_id'] for t in tasks])
        self.assertTrue(all(t['self_check'] for t in tasks))
        self.assertEqual(2,len({t['id'] for t in tasks}))
        with app.app_context(),state() as catalog: original_count=len(catalog['tasks'])
        for _ in range(2): self.assertEqual(self.client.get('/data/s028/homes').status_code,200)
        with app.app_context(),state() as catalog: self.assertEqual(original_count,len(catalog['tasks']))
        replay=self.client.post(self.api+'/tasks/batch',json=self.body(hours_by_home={'H005':12}),headers={'Idempotency-Key':'batch-test'})
        self.assertEqual(replay.status_code,200)
        self.assertEqual([t['id'] for t in tasks],[t['id'] for t in replay.json['tasks']])
        self.assertEqual(self.client.post(self.api+'/tasks/batch',json=self.body()).status_code,422)
        available=self.client.get(self.api+'/udas-options').json['homes']
        self.assertFalse(any(h['id'] in ('H001','H005') for h in available))

    def test_invalid_batch_writes_nothing(self):
        before=len(self.client.get(self.api+'/tasks').json['tasks'])
        for body in (self.body(home_ids=['H001','H002']), self.body(home_ids=['H001','H004']), self.body(home_ids=['H001','H001']),self.body(hours_by_home={'H001':-1}),self.body(supplier_id=''),self.body(mode='NORMAL')):
            response=self.client.post(self.api+'/tasks/batch',json=body)
            self.assertEqual(response.status_code,422,response.json)
        self.assertEqual(before,len(self.client.get(self.api+'/tasks').json['tasks']))

    def test_plan_mode_and_self_check_persist(self):
        options=self.client.get(self.api+'/udas-options').json
        plan=options['plans'][0]
        result=self.client.post(self.api+'/tasks/batch',json=self.body(home_ids=['H001'],mode='指令包采集',plan_id=plan['id'],self_check=False))
        self.assertEqual(result.status_code,201,result.json)
        task=result.json['tasks'][0]
        self.assertEqual(plan['name'],task['plan_name'])
        self.assertFalse(task['self_check'])
        edit=self.client.patch(self.api+'/tasks/'+task['id'],json={'revision':1,'expected_hours':30})
        self.assertEqual(edit.status_code,200,edit.json)
        self.assertEqual((task['home_id'],task['supplier_id'],task['plan_name'],False),(edit.json['task']['home_id'],edit.json['task']['supplier_id'],edit.json['task']['plan_name'],edit.json['task']['self_check']))

    def test_supplier_cannot_create_or_open_creation_form(self):
        self.supplier()
        for path in ('/tasks','/tasks/batch'):
            self.assertEqual(self.client.post(self.api+path,json=self.body()).status_code,403)
        self.assertEqual(self.client.get('/data/post-training-collection/new?source=udas').status_code,403)
        html=self.client.get('/data/collection-plans/assigned').get_data(as_text=True)
        self.assertNotIn('新建采集任务',html)
        self.assertNotIn('/data/s028/self-check',html)
        with self.client.session_transaction() as session: session['s028_role']='admin'
        html=self.client.get('/data/instruction-management').get_data(as_text=True)
        self.assertNotIn('href="/data/s028/tasks"',html)
        for path in ('tasks','self-check','collection-tasks/T001'):
            self.assertEqual(self.client.get('/data/s028/'+path).status_code,404)

    def test_concurrent_batches_cannot_exceed_house_quota(self):
        self.client.get(self.api+'/udas-options')
        def create(_):
            return app.test_client().post(self.api+'/tasks/batch',json=self.body(home_ids=['H001'])).status_code
        with ThreadPoolExecutor(max_workers=2) as pool:
            statuses=list(pool.map(create,range(2)))
        self.assertEqual([201,422],sorted(statuses))

    def test_team_phone_unique_credentials_one_time_and_status_on_list(self):
        self.supplier()
        payload=dict(name='新成员',phone='13800001111',role='管理员',enabled=False)
        response=self.client.post('/data/s028/api/user-save',json=payload)
        self.assertEqual(response.status_code,200,response.json)
        self.assertEqual(payload['phone'],response.json['credentials']['account'])
        self.assertGreaterEqual(len(response.json['credentials']['password']),12)
        self.assertEqual(self.client.post('/data/s028/api/user-save',json=payload).status_code,400)
        with app.app_context(),state() as data:
            user=next(u for u in data['users'] if u.get('phone')==payload['phone'])
            self.assertTrue(user['enabled'])
            self.assertNotIn(response.json['credentials']['password'],user['password_hash'])
            user_id=user['id']
        html=self.client.get('/data/s028/users').get_data(as_text=True)
        self.assertNotIn('password_hash',html)
        self.assertNotIn(response.json['credentials']['password'],html)
        result=self.client.post('/data/s028/api/user-save',json={**payload,'id':user_id,'role':'作业员'})
        self.assertNotIn('credentials',result.json)
        self.assertEqual(self.client.post('/data/s028/api/user-toggle',json={'id':user_id,'enabled':False}).status_code,200)
        self.supplier(supplier='03')
        self.assertEqual(self.client.post('/data/s028/api/user-save',json=payload).status_code,400)
        self.assertEqual(self.client.post('/data/s028/api/user-toggle',json={'id':user_id,'enabled':True}).status_code,403)

    def test_permission_role_types_are_visible(self):
        html=self.client.get('/data/permissions').get_data(as_text=True)
        self.assertIn('角色类型',html)
        self.assertIn('管理员',html)
        self.assertIn('供应商',html)

    def test_mixed_supplier_batch_uses_house_owner_and_individual_names(self):
        body=self.body(home_ids=['H001','H004'],names_by_home={'H001':'20261028_厨房_甲','H004':'自定义任务名称'})
        body.pop('supplier_id');body.pop('name')
        response=self.client.post(self.api+'/tasks/batch',json=body)
        self.assertEqual(response.status_code,201,response.json)
        self.assertEqual(['01','03'],[t['supplier_id'] for t in response.json['tasks']])
        self.assertEqual(['20261028_厨房_甲','自定义任务名称'],[t['name'] for t in response.json['tasks']])

    def test_publication_lifecycle_and_fixed_fields(self):
        response=self.client.post(self.api+'/tasks/batch',json=self.body(home_ids=['H001']))
        self.assertEqual(201,response.status_code,response.json)
        task=response.json['tasks'][0];path=self.api+'/tasks/'+task['id']
        self.assertEqual('draft',task['publication_status'])
        edited=self.client.patch(path,json={'revision':task['revision'],'name':'修改后的任务','description':'新的要求'} )
        self.assertEqual(200,edited.status_code,edited.json)
        task=edited.json['task']
        published=self.client.post(path+'/publish',json={'revision':task['revision']})
        self.assertEqual(200,published.status_code,published.json)
        task=published.json['task'];self.assertEqual('published',task['publication_status'])
        self.assertEqual(409,self.client.delete(path,json={'revision':task['revision']}).status_code)
        self.assertEqual(422,self.client.patch(path,json={'revision':task['revision'],'project':'bad'}).status_code)
        edit=self.client.patch(path,json={'revision':task['revision'],'priority':9,'self_check':False,'expected_hours':25})
        self.assertEqual(200,edit.status_code,edit.json)
        self.assertFalse(edit.json['task']['self_check'])
        draft=self.client.post(self.api+'/tasks/batch',json=self.body(home_ids=['H005'])).json['tasks'][0]
        self.assertEqual(200,self.client.delete(self.api+'/tasks/'+draft['id'],json={'revision':draft['revision']}).status_code)
