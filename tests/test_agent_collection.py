import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

import agent_collection as agent
from s028 import state
from toolchain_demo import app


class AgentCollectionTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        config = patch.dict(app.config, TESTING=True, COLLECTION_DEMO_DB=str(root / "tasks.db"),
                            S028_DB=str(root / "homes.db"), COLLECTION_AGENT_DEMO=True)
        config.start()
        self.addCleanup(config.stop)
        submit = patch.object(agent, "submit", side_effect=lambda app, job: agent.run(app, *job) if job else None)
        self.submit = submit.start()
        self.addCleanup(submit.stop)
        self.client = app.test_client()
        self.api = "/api/post-training-collection"
        with app.app_context(), state() as catalog:
            home = next(h for h in catalog["homes"] if h["id"] == "H001")
            home["task_limit"] = 2
            home["props"] = []
        response = self.client.post(self.api + "/agent/plans", json={
            "name": "Agent 采集方案", "scene": "家庭", "status": "上线", "target": 1})
        self.assertEqual(response.status_code, 200, response.json)
        self.plan = response.json["plan"]

    def create(self, **overrides):
        payload = dict(name="Agent 任务", source="udas", mode=agent.MODE, home_ids=["H001"],
                       project=app.config["COLLECTION_PROJECTS"][0]["id"], description="采集说明",
                       plan_id=self.plan["id"], tags=[], generalization=[])
        return self.client.post(self.api + "/tasks/batch", json={**payload, **overrides})

    def test_publish_claim_progress_and_supplement(self):
        response = self.create()
        self.assertEqual(response.status_code, 201, response.json)
        task = response.json["task"]
        url = self.api + "/tasks/" + task["id"]
        self.assertEqual(task["mode"], agent.MODE)
        self.assertEqual(self.client.get(url + "/agent").json["generation"]["status"], "unpublished")
        self.assertEqual(self.client.post(url + "/publish", json={"revision": task["revision"]}).status_code, 200)

        detail = self.client.get(url + "/agent").json
        self.assertEqual(detail["generation"]["status"], "ready", detail)
        first = detail["packages"][0]
        instruction = detail["instructions"][0]
        self.assertTrue(instruction["references"])
        self.assertTrue(instruction["id"].startswith("AI-" + task["id"]))
        supplier = app.test_client()
        with supplier.session_transaction() as session:
            session.update(s028_role="supplier", s028_supplier="03")
        self.assertEqual(supplier.get(url + "/agent").status_code, 403)
        with supplier.session_transaction() as session:
            session["s028_supplier"] = "01"
        self.assertEqual(supplier.get(url + "/agent").status_code, 200)
        claim = supplier.post(url + "/agent/packages/" + first["id"] + "/claim")
        self.assertEqual(claim.status_code, 200, claim.json)
        response = supplier.post(url + "/recordings/start", json=dict(
            id="record-1", agent_package_id=first["id"], agent_instruction_id=instruction["id"]))
        self.assertEqual(response.status_code, 201, response.json)
        response = supplier.post(url + "/recordings/record-1/upload-complete", json={"collection_result": "success"})
        self.assertEqual(response.status_code, 200, response.json)
        self.assertEqual(supplier.get(url + "/agent").json["instructions"][0]["status"], "已采满")

        photo = io.BytesIO()
        Image.new("RGB", (4, 4), "red").save(photo, "PNG")
        photo.seek(0)
        response = supplier.post(url + "/agent/photos", data={"workspace": instruction["workspace"],
                                                           "photos": (photo, "onsite.png")})
        self.assertEqual(response.status_code, 201, response.json)
        updated = supplier.get(url + "/agent").json
        self.assertEqual(len(updated["packages"]), 2)
        self.assertEqual(updated["packages"][0]["id"], first["id"])
        self.assertEqual(updated["packages"][1]["status"], "待采集")
        self.assertEqual(updated["instructions"][0]["status"], "已采满")
        self.assertTrue(updated["instructions"][-1]["references"][0].startswith("data:image/jpeg;"))
        with app.app_context(), state() as catalog:
            home = next(h for h in catalog["homes"] if h["id"] == "H001")
            photos = home["photos"][instruction["workspace"]]
            self.assertIn(updated["instructions"][-1]["references"][0], photos)

    def test_failure_is_visible_and_retry_does_not_duplicate_packages(self):
        with patch.object(agent, "agent_response", side_effect=ValueError("演示失败原因")):
            response = self.create(publish=True)
        self.assertEqual(response.status_code, 201, response.json)
        url = self.api + "/tasks/" + response.json["task"]["id"] + "/agent"
        result = self.client.get(url).json
        self.assertEqual(result["generation"], {"status": "failed", "error": "演示失败原因"})
        self.assertEqual(result["packages"], [])
        self.assertEqual(self.client.post(url + "/retry").status_code, 202)
        self.assertEqual(self.client.get(url).json["generation"]["status"], "ready")
        self.assertEqual(self.client.post(url + "/retry").status_code, 409)
        self.assertEqual(len(self.client.get(url).json["packages"]), 1)

    def test_catalog_navigation_and_plan_type_are_integrated(self):
        for path, kind, standard, agent_name in (
            ("/data/instruction-management", "instructions", "标准化指令", "Agent 指令"),
            ("/data/instruction-packages", "packages", "标准化指令包", "Agent 指令包"),
        ):
            for suffix in ("", "?agent=1"):
                response = self.client.get(path + suffix)
                self.assertEqual(response.status_code, 200)
                html = response.get_data(as_text=True)
                self.assertIn("s026-management-subtabs", html)
                self.assertIn("指令审批</a>", html)
                self.assertIn(f'href="{path}">{standard}</a>', html)
                self.assertIn(f'href="{path}?agent=1">{agent_name}</a>', html)
                self.assertEqual(f'data-agent-page="{kind}"' in html, bool(suffix))

        response = self.client.get("/data/collection-plans/detail?id=" + self.plan["id"])
        html = response.get_data(as_text=True)
        self.assertIn('id="s026PlanBaseType"', html)
        self.assertIn("<option>Agent 指令包模式</option>", html)
        self.assertIn('<option value="指令包采集">标准化指令包模式</option>', html)
        self.assertIn(self.plan["id"], html)
        self.assertNotIn('data-agent-page="plans"', html)

    def test_edge_queue_and_task_share_the_phone_preview(self):
        for suffix, kind in (("", "edge-queue"), ("?task=02611", "edge")):
            response = self.client.get("/data/edge-collection" + suffix)
            self.assertEqual(response.status_code, 200)
            html = response.get_data(as_text=True)
            phone = html.split('data-pane="edge">', 1)[1].split('data-pane="edge-package-detail">', 1)[0]
            self.assertIn('class="s026-phone-screen"', phone)
            self.assertNotIn('aria-label="端侧采集类型"', phone)
            self.assertIn('id="s026EdgePhotoButton"', phone)
            self.assertIn('id="s026EdgeAgentProgress"', phone)
            self.assertIn(f'data-agent-page="{kind}"', phone)
            self.assertEqual('class="s026-edge-packages" hidden' in phone, kind == "edge")

    def test_edge_generation_has_its_own_page(self):
        html = self.client.get("/data/edge-collection?view=generate").get_data(as_text=True)
        self.assertIn('data-agent-page="edge-generation"', html)
        self.assertIn('class="s026-edge-packages" hidden', html)
        self.assertIn('生成指令详情', html)
        queue = self.client.get("/data/edge-collection").get_data(as_text=True)
        self.assertRegex(queue, r'href="/data/edge-collection\?view=generate"\s*>生成指令</a>')
        self.assertIn('id="s026EdgeIdSearch"', queue)
        self.assertIn('id="s026EdgePropOptions"', queue)

    def test_edge_queue_reports_generation_and_completed_packages(self):
        with patch.object(agent, "submit") as submit:
            response = self.create(publish=True)
        self.assertEqual(response.status_code, 201, response.json)
        queue_url = self.api + "/agent/catalog?edge=1"
        task, = self.client.get(queue_url).json["tasks"]
        self.assertEqual(task["generation"], {"status": "generating", "stage": "queued"})
        self.assertEqual(task["packages"], [])
        photo_url = self.api + "/tasks/" + task["id"] + "/agent/photos"
        pending = self.client.get(photo_url).json["photos"]
        self.assertTrue(pending)
        self.assertEqual({row["status"] for row in pending}, {"pending"})
        original = agent.agent_response

        def check_processing(*args):
            current, = self.client.get(queue_url).json["tasks"]
            self.assertEqual(current["generation"], {"status": "generating", "stage": "processing"})
            self.assertEqual({row["status"] for row in self.client.get(photo_url).json["photos"]}, {"processing"})
            return original(*args)

        with patch.object(agent, "agent_response", side_effect=check_processing):
            agent.run(app, *submit.call_args.args[1])
        task, = self.client.get(queue_url).json["tasks"]
        self.assertEqual(task["generation"]["status"], "ready")
        self.assertTrue(task["packages"][0]["workspaces"])
        self.assertEqual({row["status"] for row in self.client.get(photo_url).json["photos"]}, {"completed"})

    def test_udas_without_agent_has_empty_progress_and_robot_is_excluded(self):
        with patch.dict(app.config, COLLECTION_AGENT_DEMO=False):
            result = self.client.get(self.api + "/tasks/02607/agent")
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json["photo_progress"], dict(pending=0, processing=0, completed=0, failed=0))
        self.assertEqual(result.json["instructions"], [])
        self.assertEqual(self.client.get(self.api + "/tasks/02602/agent").status_code, 404)

    def test_edge_demo_has_all_generation_job_states(self):
        with app.app_context():
            rows = agent.batch_rows({"id": "02611", "mode": agent.MODE})
        self.assertEqual({row["result"] or row["state"] for row in rows},
                         {"queued", "processing", "ready", "failed", "waiting"})
        self.assertEqual({row["workspace"] for row in rows}, {"厨房", "客厅"})

    def test_office_demo_instructions_and_jobs_are_available_on_each_request(self):
        path = self.api + "/tasks/02609/agent"
        for _ in range(2):
            detail = self.client.get(path).json
            self.assertEqual((len(detail["instructions"]), len(detail["packages"])), (6, 3))
            self.assertEqual(detail["scene"], "办公")
            self.assertEqual([len(row["references"]) for row in detail["instructions"]], [1, 2, 3, 1, 2, 3])
            self.assertEqual(detail["job_progress"], dict(queued=1, waiting=1, processing=1, ready=1, failed=1))
            self.assertEqual(len(self.client.get(path + "/jobs/DEMO-02609-01/photos").json["photos"]), 3)
            output = self.client.get(path + "/jobs/DEMO-02609-03/results").json
            self.assertEqual(output["instructions"][0]["name"], detail["instructions"][0]["name"])
            self.assertEqual((len(output["instructions"]), len(output["packages"])), (6, 3))
            self.assertEqual([item["instruction_count"] for item in output["packages"]], [2, 2, 2])

    def test_edge_catalog_reuses_demo_task_and_submissions(self):
        catalog = self.api + "/agent/catalog?edge=1"
        from post_training_collection import database
        with app.app_context(), database() as conn, conn:
            conn.execute("UPDATE collection_meta SET value='2609' WHERE key='next_task_id'")
        with patch.dict(app.config, TESTING=False, COLLECTION_DEMO_AUTO_SEED=False):
            first = self.client.get(catalog).json["tasks"]
            self.assertEqual(len(first), 1)
            task = first[0]
            self.assertTrue(task["demo_fallback"])
            path = self.api + f"/tasks/{task['id']}/agent"
            detail = self.client.get(path).json
            self.assertEqual(detail["workspaces"], ["厨房", "客厅"])
            self.assertTrue(all(detail["job_progress"].values()))
            photo = io.BytesIO()
            Image.new("RGB", (4, 4), "red").save(photo, "PNG")
            photo.seek(0)
            response = self.client.post(path + "/jobs", data={"workspace": "厨房", "photos": (photo, "desk.png")})
            self.assertEqual(response.status_code, 201)
            second = self.client.get(catalog).json["tasks"]
            self.assertEqual([entry["id"] for entry in second], [task["id"]])
            self.assertEqual(len(second[0]["packages"]), len(task["packages"]) + 1)
            self.assertEqual(self.client.get(path).json["job_progress"]["ready"], 2)

    def test_sample_photo_states_match_summary(self):
        path = self.api + "/tasks/02607/agent"
        photos = self.client.get(path + "/photos").json["photos"]
        self.assertEqual(self.client.get(path).json["photo_progress"], {row["status"]: 1 for row in photos})
        self.assertEqual(len(photos), 4)
        detail = self.client.get(path).json
        self.assertEqual({row["status"] for row in detail["instructions"]}, {"未提交", "未采满", "已采满"})
        self.assertEqual({row["status"] for row in detail["packages"]}, {"待采集", "采集中", "已完成"})
        self.assertTrue(all(row["display_id"].isdigit() for row in detail["instructions"] + detail["packages"]))
        self.assertTrue(all(row["url"] == "/static/agent_collection/photo-demo.jpg" for row in photos))

    def test_uploaded_batches_record_results_independently(self):
        path = self.api + "/tasks/02607/agent"

        def upload():
            photo = io.BytesIO()
            Image.new("RGB", (4, 4), "red").save(photo, "PNG")
            photo.seek(0)
            response = self.client.post(path + "/jobs", data={
                "workspace": "桌面", "photos": (photo, "desk.png")})
            self.assertEqual(response.status_code, 201, response.json)
            return response.json["id"]

        success = upload()
        with patch.object(agent, "agent_response", side_effect=ValueError("图片清晰度不足")):
            failure = upload()
        jobs = {row["id"]: row for row in self.client.get(path + "/jobs").json["jobs"]}
        self.assertEqual({row["state"] for row in jobs.values()}, {"waiting", "queued", "processing", "completed"})
        self.assertEqual(jobs[success]["result"], "ready")
        self.assertEqual(jobs[success]["images"], 1)
        self.assertEqual(jobs[success]["instructions"], 1)
        self.assertEqual(jobs[success]["packages"], 1)
        self.assertEqual(jobs[failure]["state"], "completed")
        self.assertEqual(jobs[failure]["result"], "failed")
        output = self.client.get(f"{path}/jobs/{success}/results").json
        self.assertEqual((len(output["instructions"]), len(output["packages"])), (1, 1))
        self.assertEqual(output["packages"][0]["instruction_count"], 1)
        self.assertEqual(self.client.get(f"{path}/jobs/{failure}/results").json, dict(instructions=[], packages=[]))
        detail = self.client.get(path).json
        self.assertEqual(detail["job_progress"], dict(waiting=1, queued=1, processing=1, ready=2, failed=2))
        self.assertTrue(any(row.get("id", "").startswith("AI-02607-" + success) for row in detail["instructions"]))
        self.assertEqual(jobs[failure]["workspace"], "桌面")
        photos = self.client.get(f"{path}/jobs/{failure}/photos").json["photos"]
        self.assertEqual(len(photos), 1)
        retry = self.client.post(f"{path}/jobs/{failure}/retry")
        self.assertEqual(retry.status_code, 201)
        retried = self.client.get(f"{path}/jobs/{retry.json['id']}/photos").json["photos"]
        self.assertEqual(retried, photos)
        self.assertEqual(self.client.post(f"{path}/jobs/{failure}/retry").status_code, 409)

    def test_batch_upload_persists_pending_photos(self):
        path = self.api + "/tasks/02607/agent"

        def image_file(name):
            photo = io.BytesIO()
            Image.new("RGB", (4, 4), "red").save(photo, "PNG")
            photo.seek(0)
            return photo, name

        response = self.client.post(path + "/photos/pending", data={
            "photos": [image_file("first.png"), image_file("second.png")]})
        self.assertEqual(response.status_code, 201, response.json)
        self.assertEqual(response.json["uploaded"], 2)
        self.assertEqual(self.client.get(path).json["photo_progress"]["pending"], 3)
        rows = self.client.get(path + "/photos").json["photos"]
        self.assertEqual([row["status"] for row in rows[-2:]], ["pending", "pending"])

    def test_standard_task_cannot_import_agent_plan(self):
        response = self.create(mode="指令包采集")
        self.assertEqual(response.status_code, 422)
        self.assertIn("plan_id", response.json["errors"])


if __name__ == "__main__":
    unittest.main()
