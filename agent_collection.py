"""Task-scoped Agent instruction generation and package progress."""
import json
import os
import time
from collections import Counter
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from uuid import uuid4

from flask import abort, current_app, g, jsonify, request, session

DEFAULT_WORKSPACES = ("厨房", "客厅", "卧室", "卫生间", "书房", "桌面")
MODE = "Agent 指令包模式"
LEASE_SECONDS = 180
DESKTOP_DEMO_TASKS = {"02607": "家庭", "02609": "办公"}
DEMO_PHOTO = "/static/agent_collection/photo-demo.jpg"
_executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="collection-agent")


def queue(task, supplement=None):
    if task["mode"] == MODE and task["publication_status"] == "published":
        task["agent_generation"] = {"status": "generating", "stage": "queued", "id": uuid4().hex,
                                    "expires": time.time() + LEASE_SECONDS, "supplement": supplement}
        job_id = task["agent_generation"]["id"]
        task.setdefault("agent_batches", {})[job_id] = dict(
            status="generating", stage="queued", expires=task["agent_generation"]["expires"],
            images=0, uploaded_at=datetime.now().astimezone().isoformat(timespec="seconds"))
        return task["id"], job_id
    return None


def generation(task):
    job = task.get("agent_generation", {"status": "unpublished"})
    if job["status"] == "generating" and job["expires"] < time.time():
        return {"status": "failed", "error": "生成已超时，请重试"}
    return {key: value for key, value in job.items() if key in ("status", "stage", "error")}


def submit(app, job):
    if job:
        _executor.submit(run, app, *job)


def house_media(home):
    result = []
    for workspace in home["workspaces"]:
        photos = home.get("photos", {}).get(workspace) or []
        result.append(dict(workspace=workspace, photos=photos if isinstance(photos, list) else [photos],
                           video=home.get("videos", {}).get(workspace) or ""))
    return result


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def settings(key):
    return current_app.config.get(key) or os.getenv(key)


def demo_enabled():
    enabled = current_app.config.get("COLLECTION_AGENT_DEMO", os.getenv("COLLECTION_AGENT_DEMO"))
    if enabled is None:
        enabled = not current_app.testing and current_app.config.get("COLLECTION_DEMO_AUTO_SEED", False)
    return not settings("COLLECTION_AGENT_URL") and enabled in (True, "1")


def agent_response(task, media, props, job_id):
    endpoint = settings("COLLECTION_AGENT_URL")
    if not any(item["photos"] or item["video"] for item in media):
        raise ValueError("房源没有可提交的照片或视频")
    if not endpoint:
        if demo_enabled():
            instructions = [dict(id=str(index), name=f"{item['workspace']} · 整理操作台",
                                 workspace=item["workspace"], description="将操作台上的物品依次移到收纳区。",
                                 iteration="演示 Agent", version="v1", difficulty="简单", props=demo_props(props, index))
                            for index, item in enumerate(media, 1) if item["photos"]]
            return dict(instructions=instructions, packages=[dict(id="1", name="演示 · 工作区整理",
                                                                  instruction_ids=[i["id"] for i in instructions])])
        raise ValueError("尚未配置 Agent 服务")
    if urlsplit(endpoint).scheme != "https":
        raise ValueError("Agent 服务地址必须使用 HTTPS")
    base = (settings("COLLECTION_AGENT_MEDIA_BASE") or "").rstrip("/")
    def media_url(value):
        if value.startswith("/"):
            if urlsplit(base).scheme != "https":
                raise ValueError("请配置 Agent 可访问的 HTTPS 素材地址")
            return base + value
        return value
    payload = dict(task_id=task["id"], home_id=task.get("home_id"), plan_id=task.get("plan_id"),
                   props=props, media=[dict(workspace=m["workspace"], photos=[media_url(p) for p in m["photos"]],
                                           video=media_url(m["video"])) for m in media])
    headers = {"Content-Type": "application/json", "Idempotency-Key": job_id}
    token = settings("COLLECTION_AGENT_TOKEN")
    if token:
        headers["Authorization"] = "Bearer " + token
    req = Request(endpoint, json.dumps(payload).encode(), headers=headers)
    try:
        with build_opener(NoRedirect()).open(req, timeout=60) as response:
            raw = response.read(4 * 1024 * 1024 + 1)
            if len(raw) > 4 * 1024 * 1024:
                raise ValueError()
            result = json.loads(raw)
    except HTTPError as error:
        raise ValueError(f"Agent 请求失败（HTTP {error.code}）") from None
    except (OSError, ValueError):
        raise ValueError("Agent 请求失败或返回格式无效，请联系管理员") from None
    if isinstance(result, dict) and isinstance(result.get("error"), str) and result["error"].strip():
        raise ValueError(result["error"].strip()[:300])
    return result


def validate_response(result, task_id, media, target, suffix=""):
    media_by_workspace = {item["workspace"]: item["photos"] for item in media}
    instructions, packages, ids = [], [], {}
    for item in result["instructions"]:
        ident = item["id"]
        workspace = item["workspace"]
        if not isinstance(ident, str) or not ident or len(ident) > 80 or ident in ids or workspace not in media_by_workspace:
            raise ValueError("Agent 返回了无效的指令 ID 或工作区")
        scoped_id = f"AI-{task_id}{suffix}-{len(ids) + 1:03}"
        ids[ident] = scoped_id
        fields = {}
        for key in ("name", "version", "description", "iteration", "difficulty", "mirror"):
            value = item.get(key, "")
            if key == "mirror" and isinstance(value, bool):
                value = "是" if value else "否"
            if not isinstance(value, str) or len(value) > 5000 or (key == "name" and not value.strip()):
                raise ValueError("Agent 返回了无效的指令字段")
            fields[key] = value
        for key in ("props", "tags"):
            value = item.get(key, [])
            if not isinstance(value, list) or any(not isinstance(v, str) or len(v) > 120 for v in value):
                raise ValueError("Agent 返回了无效的道具或标签")
            fields[key] = value
        photos = media_by_workspace[workspace]
        indexes = item.get("reference_photo_indexes", list(range(len(photos))))
        if not isinstance(indexes, list) or any(type(i) is not int or not 0 <= i < len(photos) for i in indexes):
            raise ValueError("Agent 返回了无效的参考图")
        instructions.append(dict(id=scoped_id, workspace=workspace, target=target,
                                 references=[photos[i] for i in dict.fromkeys(indexes)], **fields))
    package_ids = set()
    for item in result["packages"]:
        ident, name, members = item["id"], item["name"], item["instruction_ids"]
        if (not isinstance(ident, str) or not ident or ident in package_ids or not isinstance(name, str)
                or not name.strip() or len(name) > 200 or not isinstance(members, list) or not members
                or len(members) != len(set(members)) or any(member not in ids for member in members)):
            raise ValueError("Agent 返回了无效的组包关系")
        package_ids.add(ident)
        packages.append(dict(id=f"AP-{task_id}{suffix}-{len(packages) + 1:03}", name=name,
                             instruction_ids=[ids[member] for member in members]))
    if not instructions or not packages or {i["id"] for i in instructions} != {
        ident for pkg in packages for ident in pkg["instruction_ids"]
    }:
        raise ValueError("Agent 未返回完整的指令和组包结果")
    return instructions, packages


def demo_photo_rows(task):
    if not demo_enabled():
        return []
    is_edge_sample = ((task.get("agent_edge_fixture") or task["id"] == "02611") and task.get("agent_demo")
                      and generation(task)["status"] == "ready" and not task.get("agent_photo_history"))
    if not is_edge_sample and (task["id"] not in DESKTOP_DEMO_TASKS or task["mode"] == MODE):
        return []
    return [
        dict(workspace="厨房" if is_edge_sample else "桌面", url=DEMO_PHOTO, status=status, uploaded_by=["ben", "joanna", "tina", "leo"][index],
             uploaded_at=f"2026-12-07T10:{index * 5:02}:00+08:00",
             error="示例：图片清晰度不足" if status == "failed" else None)
        for index, status in enumerate(("pending", "processing", "completed", "failed"))
    ]


def demo_task_results(task):
    sample = (
        ("拿起水杯放到桌垫", "将水杯平稳放到桌垫中央。", ["水杯", "桌垫"], 0),
        ("把保温杯移到桌角", "将保温杯移到桌角并保持直立。", ["保温杯", "桌面"], 0),
        ("把保温杯放到笔记本旁", "移动保温杯，停在笔记本右侧。", ["保温杯", "笔记本电脑"], 2),
        ("将桌上的纸盒归位", "拿起纸盒并放回桌面左侧。", ["纸盒", "桌面"], 5),
        ("把保温杯放回原位", "将保温杯放回桌面右侧并松开夹爪。", ["保温杯", "桌面"], 5),
        ("移开笔记本旁的纸盒", "将纸盒移到桌面左侧的空处。", ["笔记本电脑", "纸盒"], 5),
    )
    if task["id"] == "02609":
        sample = (
            ("将文件整理成一叠", "将散放的文件对齐并叠在桌面左侧。", ["文件", "办公桌"], 0),
            ("将签字笔放回笔筒", "拿起签字笔并竖直放入笔筒。", ["签字笔", "笔筒"], 0),
            ("将文件夹移到桌角", "将文件夹移到桌面右后角并平放。", ["文件夹", "办公桌"], 2),
            ("将便签放入收纳盒", "拿起便签并放入桌边的收纳盒。", ["便签", "收纳盒"], 5),
            ("将订书机放回托盘", "将订书机放回桌面托盘内。", ["订书机", "托盘"], 5),
            ("将笔记本放到文件夹旁", "将笔记本平放在文件夹左侧。", ["笔记本", "文件夹"], 5),
        )
    reference_photos = [DEMO_PHOTO, "/static/post_training_collection/media/left.png",
                        "/static/post_training_collection/media/right.png"]
    instructions = [
        dict(display_id=f"1{task['id']}{index+900000:06}", name=name, description=description,
             workspace="桌面", iteration="演示 Agent", version="v1", difficulty="简单", mirror="否",
             props=props, references=reference_photos[:(index - 1) % 3 + 1] if task["id"] == "02609" else [DEMO_PHOTO],
             progress=f"{count}/5",
             status="已采满" if count == 5 else "未采满" if count else "未提交")
        for index, (name, description, props, count) in enumerate(sample, 1)
    ]
    packages = []
    first_package = "办公文件与文具整理" if task["id"] == "02609" else "饮具定点取放"
    for index, (name, status, progress) in enumerate((
        (first_package, "待采集", "0/2"),
        ("桌面物品整理", "采集中", "2/2"),
        ("桌面道具归位", "已完成", "2/2"),
    ), 1):
        props = dict.fromkeys(prop for row in instructions[(index - 1) * 2:index * 2] for prop in row["props"])
        packages.append(dict(display_id=f"2{task['id']}{index+900000:06}", name=name, props=list(props),
                             status=status, progress=progress, instruction_count=2))
    return instructions, packages


def generation_media(home, supplement):
    media = house_media(home) if home else []
    if supplement:
        return [dict(item, photos=supplement["photos"]) for item in media
                if item["workspace"] == supplement["workspace"]]
    return media


def photo_rows(media):
    return [dict(workspace=item["workspace"], url=url)
            for item in media for url in item["photos"]]


def active_job(task, job_id):
    batch = task.get("agent_batches", {}).get(job_id)
    if (batch and batch.get("batch") and batch["status"] == "generating"
            and batch["expires"] >= time.time()):
        return batch
    latest = task.get("agent_generation", {})
    if latest.get("id") == job_id and generation(task)["status"] == "generating":
        return latest
    return None


def batch_rows(task):
    rows = []
    for job_id, job in reversed(list(task.get("agent_batches", {}).items())):
        expired = job["status"] == "generating" and job["expires"] < time.time()
        status = "failed" if expired else job["status"]
        rows.append(dict(id=job_id, images=job["images"], instructions=job.get("instructions", 0),
                         packages=job.get("packages", 0), uploaded_by=job.get("uploaded_by"),
                         uploaded_at=job.get("uploaded_at"),
                         state=job["stage"] if status == "generating" else "completed",
                         result=status if status in ("ready", "failed") else "",
                         error="生成已超时" if expired else job.get("error"),
                         workspace="、".join(item["workspace"] for item in job.get("media", [])),
                         can_view=any(item["photos"] for item in job.get("media", [])),
                         can_retry=status == "failed" and bool(job.get("media")) and not job.get("retried_as")))
    edge_example = task.get("agent_edge_fixture") or (task["id"] == "02611" and task["mode"] == MODE)
    desktop_example = task["id"] in DESKTOP_DEMO_TASKS and task["mode"] != MODE
    if demo_enabled() and (edge_example or desktop_example):
        workspaces = ("厨房", "客厅", "厨房", "客厅", "客厅") if edge_example else ("桌面",) * 5
        examples = (
            ("queued", "", "ben", 3, 0, 0),
            ("processing", "", "joanna", 5, 0, 0),
            ("completed", "ready", "tina", 4, 6, 3),
            ("completed", "failed", "leo", 2, 0, 0),
            ("waiting", "", "ben", 3, 0, 0),
        )
        if edge_example and "agent_instructions" in task:
            # The edge demo shows the initial generation outputs, independent of later uploads.
            initial_instructions, initial_packages = initial_demo_outputs(task)
            examples = (*examples[:2], ("completed", "ready", "tina", 4,
                        len(initial_instructions), len(initial_packages)), *examples[3:])
        rows.extend(
            dict(id=f"DEMO-{task['id']}-{index:02}", state=state, result=result,
                 images=images, instructions=instructions, packages=packages,
                 workspace=workspaces[index - 1], can_view=True, can_retry=result == "failed" and not task.get("agent_demo_job_retried"),
                 uploaded_by=user, uploaded_at=f"2026-12-07T10:{25-index*5:02}:00+08:00",
                 error="图片清晰度不足" if result == "failed" else None)
            for index, (state, result, user, images, instructions, packages) in enumerate(examples, 1)
        )
    return rows


def run(app, task_id, job_id):
    from post_training_collection import database, get_task
    from s028 import state
    with app.app_context():
        photos = []
        try:
            with database() as conn, conn:
                conn.execute("BEGIN IMMEDIATE")
                task = get_task(conn, task_id)
                job = active_job(task, job_id)
                if not job or job["stage"] != "queued" or job["expires"] < time.time():
                    return
                job.update(stage="processing", expires=time.time() + LEASE_SECONDS)
                record = task.get("agent_batches", {}).get(job_id)
                if record is not None:
                    record.update(stage=job["stage"], expires=job["expires"])
                save(conn, task)
                plan_row = conn.execute("SELECT payload FROM collection_agent_plans WHERE id=?", (task.get("plan_id"),)).fetchone()
            with state() as catalog:
                home = next((h for h in catalog["homes"] if h["id"] == task.get("home_id")), None)
                if home is None and not job.get("batch"):
                    raise ValueError("任务关联的房源已不存在")
                media = job["media"] if job.get("batch") else generation_media(home, job.get("supplement"))
                props = [p["name"] for p in catalog["props"] if p["id"] in (home or {}).get("props", [])]
            supplement = job.get("supplement")
            photos = photo_rows(media)
            uploaded = { (row["workspace"], row["url"]): row for row in job.get("uploads", []) }
            photos = [uploaded.get((row["workspace"], row["url"]), row) for row in photos]
            with database() as conn, conn:
                conn.execute("BEGIN IMMEDIATE")
                latest = get_task(conn, task_id)
                latest_job = active_job(latest, job_id)
                if not latest_job:
                    return
                latest_job["photos"] = photos
                record = latest.get("agent_batches", {}).get(job_id)
                if record is not None:
                    record.update(images=len(photos), media=media)
                    if job.get("uploads"):
                        record.update({key: job["uploads"][0].get(key) for key in ("uploaded_by", "uploaded_at")})
                save(conn, latest)
            target = json.loads(plan_row[0])["target"] if plan_row else 1
            result = agent_response(task, media, props, job_id)
            instructions, packages = validate_response(result, task_id, media, target, "-" + job_id if supplement or job.get("batch") else "")
            changes = dict(agent_instructions=instructions, agent_packages=packages)
            status = {"status": "ready"}
        except ValueError as error:
            changes, status = {}, {"status": "failed", "error": str(error)}
        except (KeyError, TypeError, AttributeError):
            changes, status = {}, {"status": "failed", "error": "Agent 返回格式无效"}
        except Exception:
            app.logger.exception("Agent generation failed for task %s", task_id)
            changes, status = {}, {"status": "failed", "error": "生成服务暂时不可用"}
        with database() as conn, conn:
            conn.execute("BEGIN IMMEDIATE")
            task = get_task(conn, task_id)
            job = active_job(task, job_id)
            if not job:
                return
            supplement = job.get("supplement")
            if changes and not supplement and not job.get("batch"):
                task["agent_demo"] = demo_enabled()
            if supplement and status["status"] == "failed":
                status["supplement"] = supplement
            for key, items in changes.items():
                task.setdefault(key, []).extend(items)
            if status["status"] == "ready":
                task.setdefault("agent_photo_history", []).extend(photos)
                task["agent_completed_photos"] = task.get("agent_completed_photos", 0) + len(photos)
            else:
                status["failed_photos"] = len(photos)
                status["photos"] = photos
                status["uploads"] = job.get("uploads", [])
            if job.get("batch"):
                for key in ("photos", "uploads"):
                    job.pop(key, None)
            else:
                task["agent_generation"] = status
            record = task.get("agent_batches", {}).get(job_id)
            if record is not None:
                record.update(status=status["status"], error=status.get("error"),
                              instructions=len(changes.get("agent_instructions", [])),
                              packages=len(changes.get("agent_packages", [])),
                              instruction_ids=[item["id"] for item in changes.get("agent_instructions", [])],
                              package_ids=[item["id"] for item in changes.get("agent_packages", [])])
            save(conn, task)


def save(conn, task):
    conn.execute("UPDATE collection_tasks SET payload=? WHERE id=?",
                 (json.dumps(task, ensure_ascii=False), task["id"]))


def demo_props(props, index):
    unique = list(dict.fromkeys(props))
    if not unique:
        return []
    start = (index - 1) * 2 % len(unique)
    return (unique[start:] + unique[:start])[:2 + index % 2]


def results(task):
    collected = Counter(record.get("agent_instruction_id") for record in task["records"]
                        if record.get("upload") == "uploaded" and record.get("collection_result") == "success")
    instructions = []
    for index, item in enumerate(task.get("agent_instructions", []), 1):
        count, target = collected[item["id"]], item["target"]
        props = item["props"]
        if task.get("agent_demo") and item.get("iteration") == "演示 Agent" and len(props) > 3:
            props = demo_props(props, index)
        instructions.append(dict(item, display_id=f"1{task['id']}{index:06}", props=props, progress=f"{count}/{target}",
                                 status="已采满" if count >= target else "未采满" if count else "未提交"))
    by_id = {i["id"]: i for i in instructions}
    packages = []
    for index, pkg in enumerate(task.get("agent_packages", []), 1):
        children = [by_id[ident] for ident in pkg["instruction_ids"]]
        started = sum(item["status"] != "未提交" for item in children)
        done = all(item["status"] == "已采满" for item in children)
        packages.append(dict(pkg, display_id=f"2{task['id']}{index:06}", props=list(dict.fromkeys(prop for i in children for prop in i["props"])),
                             progress=f"{started}/{len(children)}",
                             workspaces=list(dict.fromkeys(i["workspace"] for i in children)),
                             status="已完成" if done else "采集中" if started or pkg.get("claimed") else "待采集"))
    return instructions, packages


def initial_demo_outputs(task):
    instructions, packages = results(task)
    def is_initial(item, prefix):
        return item["id"].removeprefix(f"{prefix}-{task['id']}-").isdigit()
    return ([item for item in instructions if is_initial(item, "AI")],
            [item for item in packages if is_initial(item, "AP")])


def ensure_edge_demo(conn, owner):
    """Persist one fallback task per demo supplier using the shared task ID sequence."""
    from post_training_collection import now

    for row in conn.execute("SELECT payload FROM collection_tasks"):
        task = json.loads(row[0])
        if task.get("agent_edge_fixture") and task.get("supplier_id") == owner:
            return

    number = int(conn.execute("SELECT value FROM collection_meta WHERE key='next_task_id'").fetchone()[0])
    highest = conn.execute("SELECT MAX(CAST(id AS INTEGER)) FROM collection_tasks").fetchone()[0] or 0
    number = max(number, highest + 1)
    if number > 99999:
        return
    task_id = f"{number:05d}"
    stamp = now()
    media = [dict(workspace=zone, photos=[DEMO_PHOTO]) for zone in ("厨房", "客厅")]
    instructions, packages = validate_response({
        "instructions": [
            dict(id=str(index), name=f"{entry['workspace']} · 整理操作台", workspace=entry["workspace"],
                 description="将操作台上的物品依次移到收纳区。", iteration="演示 Agent",
                 version="v1", difficulty="简单", props=["收纳盒"])
            for index, entry in enumerate(media, 1)
        ],
        "packages": [dict(id="1", name="演示 · 工作区整理", instruction_ids=["1", "2"])],
    }, task_id, media, 2)
    task = dict(id=task_id, name="演示 · 家庭整理", project=current_app.config["COLLECTION_PROJECTS"][0]["id"],
                source="udas", mode=MODE, supplier_id=owner, publication_status="published",
                status="open", creator="ben", revision=1, created_at=stamp, updated_at=stamp,
                description="端侧拍照生成指令演示", spec_url="", tags=[], location="", prompts=[],
                checkpoint="", generalization=[], records=[], events=[], agent_demo=True,
                agent_edge_fixture=True, agent_generation={"status": "ready"},
                agent_instructions=instructions, agent_packages=packages)
    conn.execute("INSERT INTO collection_tasks VALUES (?, ?)", (task_id, json.dumps(task, ensure_ascii=False)))
    conn.execute("UPDATE collection_meta SET value=? WHERE key='next_task_id'", (str(number + 1),))


def plans(conn):
    return [json.loads(row[0]) for row in conn.execute("SELECT payload FROM collection_agent_plans ORDER BY rowid DESC")]


def register(bp, api, database, get_task):
    from s028 import PHOTO_LIMIT, encode_photo, require_admin, role, state, supplier_id

    def photo_upload_metadata():
        name = getattr(g, "user_name", None) or session.get("user_name")
        return dict(uploaded_by=name or "ben", uploaded_at=datetime.now().astimezone().isoformat(timespec="seconds"))

    @bp.route(api + "/agent/plans", methods=["GET", "POST"])
    def agent_plans():
        if request.method == "GET":
            with database() as conn:
                items = plans(conn)
            if role() == "supplier":
                items = [p for p in items if p["status"] == "上线" and supplier_id() in p["suppliers"]]
            return jsonify(plans=items)
        require_admin()
        body = request.get_json(silent=True) or {}
        if not isinstance(body, dict):
            return jsonify(error="方案格式无效"), 422
        name, scene, target = body.get("name"), body.get("scene"), body.get("target")
        suppliers, status = body.get("suppliers", []), body.get("status", "待发布")
        if (not isinstance(name, str) or not 0 < len(name.strip()) <= 100
                or not isinstance(scene, str) or not scene.strip() or len(scene) > 80
                or type(target) is not int or not 1 <= target <= 10000
                or not isinstance(suppliers, list) or any(s not in ("01", "03") for s in suppliers)
                or status not in ("待发布", "上线", "下线")):
            return jsonify(error="请填写完整基础信息和有效的采集策略"), 422
        with database() as conn, conn:
            conn.execute("BEGIN IMMEDIATE")
            ident = body.get("id")
            if ident and not conn.execute("SELECT 1 FROM collection_agent_plans WHERE id=?", (str(ident),)).fetchone():
                abort(404)
            plan = dict(id=ident or "ACP-" + uuid4().hex[:12], name=name.strip(), scene=scene,
                        mode=MODE, target=target, suppliers=list(dict.fromkeys(suppliers)), status=status)
            strategies = body.get("strategies")
            if strategies is not None:
                if not isinstance(strategies, list) or not all(
                    isinstance(row, dict)
                    and isinstance(row.get("version"), str) and row["version"].startswith("V")
                    and row["version"][1:].isascii() and row["version"][1:].isdigit()
                    and row.get("status") in ("待发布", "上线", "下线")
                    and type(row.get("perInstruction")) is int and 1 <= row["perInstruction"] <= 10000
                    for row in strategies
                ):
                    return jsonify(error="采集策略格式无效"), 422
                plan["strategies"] = strategies
            conn.execute("INSERT INTO collection_agent_plans VALUES (?, ?) ON CONFLICT(id) DO UPDATE SET payload=excluded.payload",
                         (plan["id"], json.dumps(plan, ensure_ascii=False)))
        return jsonify(plan=plan)

    @bp.get(api + "/agent/catalog")
    def agent_catalog():
        edge = request.args.get("edge") == "1"
        if not edge:
            require_admin()
        scenes = {}
        if not edge:
            with state() as catalog:
                scenes = {home["id"]: home.get("scene", "") for home in catalog["homes"]}
        items = []
        with database() as conn, conn:
            if edge and not current_app.testing and demo_enabled():
                conn.execute("BEGIN IMMEDIATE")
                ensure_edge_demo(conn, supplier_id())
            for row in conn.execute("SELECT payload FROM collection_tasks"):
                task = json.loads(row[0])
                if task.get("agent_edge_fixture") and not demo_enabled():
                    continue
                if task.get("mode") != MODE or task.get("publication_status") != "published":
                    continue
                if role() == "supplier" and task.get("supplier_id") != supplier_id():
                    continue
                entry = dict(id=task["id"], name=task["name"], generation=generation(task))
                instructions, packages = results(task)
                if edge:
                    entry.update(open=task["status"] == "open", packages=packages, demo_fallback=task.get("agent_edge_fixture", False))
                else:
                    entry.update(scene=scenes.get(task.get("home_id"), ""),
                                 instructions=[{k: v for k, v in i.items() if k != "references"} for i in instructions],
                                 packages=packages)
                items.append(entry)
        return jsonify(tasks=items)

    @bp.get(api + "/tasks/<task_id>/agent")
    def agent_detail(task_id):
        with database() as conn:
            task = get_task(conn, task_id)
        if task["source"] != "udas" or (role() == "supplier" and task["publication_status"] != "published"):
            abort(404)
        sample = demo_photo_rows(task)
        instructions, packages = results(task)
        if task["id"] in DESKTOP_DEMO_TASKS and sample:
            sample_instructions, sample_packages = demo_task_results(task)
            instructions = sample_instructions + instructions
            packages = sample_packages + packages
        batches = batch_rows(task)
        counts = Counter(row["result"] or row["state"] for row in batches)
        with state() as catalog:
            home = next((h for h in catalog["homes"] if h["id"] == task.get("home_id")), {})
            workspaces = ["厨房", "客厅"] if task.get("agent_edge_fixture") else home.get("workspaces", [])
        job = task.get("agent_generation", {})
        progress = dict(pending=0, processing=0, completed=task.get("agent_completed_photos", 0),
                        failed=job.get("failed_photos", 0))
        for photo in sample:
            progress[photo["status"]] += 1
        job_state = generation(task)
        if task["mode"] == MODE and job_state["status"] == "generating" and home:
            count = len(job.get("photos", photo_rows(generation_media(home, job.get("supplement")))))
            progress["pending" if job_state.get("stage") == "queued" else "processing"] = count
        progress["pending"] += len(task.get("agent_pending_photos", []))
        return jsonify(id=task["id"], name=task["name"], scene=home.get("scene") or (DESKTOP_DEMO_TASKS.get(task["id"], "家庭") if sample else ""), generation=job_state,
                       photo_progress=progress, job_progress={key: counts[key] for key in ("waiting", "queued", "processing", "ready", "failed")},
                       generation_workspaces=workspaces or DEFAULT_WORKSPACES, instructions=instructions,
                       packages=packages, workspaces=workspaces, open=task["status"] == "open",
                       published=task["publication_status"] == "published", demo=task.get("agent_demo", False),
                       demo_fallback=task.get("agent_edge_fixture", False))

    @bp.get(api + "/tasks/<task_id>/agent/photos")
    def agent_photo_detail(task_id):
        with database() as conn:
            task = get_task(conn, task_id)
        if task["source"] != "udas" or (role() == "supplier" and task["publication_status"] != "published"):
            abort(404)
        rows = [dict(photo, status="completed") for photo in task.get("agent_photo_history", [])]
        if task["mode"] == MODE:
            job = task.get("agent_generation", {})
            status = generation(task)["status"]
            if status in ("generating", "failed"):
                photos = job.get("photos")
                if photos is None and job.get("status") == "generating":
                    with state() as catalog:
                        home = next((h for h in catalog["homes"] if h["id"] == task.get("home_id")), None)
                    uploads = {(row["workspace"], row["url"]): row for row in job.get("uploads", [])}
                    photos = [uploads.get((row["workspace"], row["url"]), row)
                              for row in photo_rows(generation_media(home, job.get("supplement")))]
                key = "failed" if status == "failed" else "pending" if job.get("stage") == "queued" else "processing"
                rows.extend(dict(photo, status=key, error=generation(task).get("error") if key == "failed" else None)
                            for photo in (photos or []))
        return jsonify(photos=(rows or demo_photo_rows(task)) +
                       [dict(photo, status="pending") for photo in task.get("agent_pending_photos", [])])

    @bp.route(api + "/tasks/<task_id>/agent/jobs", methods=["GET", "POST"])
    def generation_jobs(task_id):
        if request.method == "GET":
            with database() as conn:
                task = get_task(conn, task_id)
            if task["source"] != "udas" or (role() == "supplier" and task["publication_status"] != "published"):
                abort(404)
            return jsonify(jobs=batch_rows(task))

        files = request.files.getlist("photos")
        if not 1 <= len(files) <= PHOTO_LIMIT:
            return jsonify(error=f"每批请选择 1–{PHOTO_LIMIT} 张图片"), 422
        workspace = request.form.get("workspace", "")
        try:
            urls = [encode_photo(file) for file in files]
        except ValueError as error:
            return jsonify(error=str(error)), 422
        with state() as catalog, database() as conn, conn:
            conn.execute("BEGIN IMMEDIATE")
            task = get_task(conn, task_id)
            if task["source"] != "udas" or task["publication_status"] != "published":
                abort(404)
            if task["status"] != "open":
                return jsonify(error="采集任务已结束"), 409
            home = next((h for h in catalog["homes"] if h["id"] == task.get("home_id")), {})
            if workspace not in (home.get("workspaces") or DEFAULT_WORKSPACES):
                return jsonify(error="请选择当前任务的工作区"), 422
            job_id = uuid4().hex
            metadata = photo_upload_metadata()
            task.setdefault("agent_batches", {})[job_id] = dict(
                batch=True, status="generating", stage="queued", expires=time.time() + LEASE_SECONDS,
                images=len(urls), media=[dict(workspace=workspace, photos=urls, video="")],
                uploads=[dict(workspace=workspace, url=url, **metadata) for url in urls], **metadata)
            save(conn, task)
        submit(current_app._get_current_object(), (task_id, job_id))
        return jsonify(id=job_id), 201

    def job_media(task, job_id):
        job = task.get("agent_batches", {}).get(job_id)
        if job is not None:
            return job.get("media", [])
        example = next((row for row in batch_rows(task) if row["id"] == job_id), None)
        if example is None:
            abort(404)
        return [dict(workspace=example["workspace"], video="",
                     photos=[DEMO_PHOTO] * example["images"])]

    @bp.get(api + "/tasks/<task_id>/agent/jobs/<job_id>/photos")
    def generation_job_photos(task_id, job_id):
        with database() as conn:
            task = get_task(conn, task_id)
            if task["source"] != "udas" or (role() == "supplier" and task["publication_status"] != "published"):
                abort(404)
            return jsonify(photos=photo_rows(job_media(task, job_id)))

    @bp.get(api + "/tasks/<task_id>/agent/jobs/<job_id>/results")
    def generation_job_results(task_id, job_id):
        with database() as conn:
            task = get_task(conn, task_id)
        if task["source"] != "udas" or (role() == "supplier" and task["publication_status"] != "published"):
            abort(404)
        row = next((entry for entry in batch_rows(task) if entry["id"] == job_id), None)
        if not row:
            abort(404)
        if row["result"] != "ready":
            return jsonify(instructions=[], packages=[])
        if job_id.startswith("DEMO-") and task["mode"] == MODE:
            instructions, packages = initial_demo_outputs(task)
            packages = [dict(item, instruction_count=len(item["instruction_ids"])) for item in packages]
        elif job_id.startswith("DEMO-"):
            instructions, packages = demo_task_results(task)
        else:
            job = task["agent_batches"][job_id]
            instructions, packages = results(task)

            def output_rows(rows, field, prefix, count):
                if field in job:
                    ids = set(job[field])
                    return [item for item in rows if item["id"] in ids]
                base = f"{prefix}-{task['id']}-"
                scoped = base + job_id + "-"
                selected = [item for item in rows if item["id"].startswith(scoped)]
                if not selected and not job.get("batch"):
                    # Older initial generation jobs used unsuffixed IDs.
                    initial = [item for item in rows if item["id"].startswith(base)
                               and item["id"][len(base):].isdigit()]
                    if len(initial) == count:
                        return initial
                return selected

            instructions = output_rows(instructions, "instruction_ids", "AI", row["instructions"])
            packages = [dict(item, instruction_count=len(item["instruction_ids"])) for item in
                        output_rows(packages, "package_ids", "AP", row["packages"])]
        return jsonify(
            instructions=[{key: item[key] for key in ("display_id", "name", "description")} for item in instructions],
            packages=[{key: item[key] for key in ("display_id", "name", "instruction_count", "status")} for item in packages],
        )

    @bp.post(api + "/tasks/<task_id>/agent/jobs/<job_id>/retry")
    def retry_generation_job(task_id, job_id):
        with database() as conn, conn:
            conn.execute("BEGIN IMMEDIATE")
            task = get_task(conn, task_id)
            if task["source"] != "udas" or task["publication_status"] != "published":
                abort(404)
            if task["status"] != "open":
                return jsonify(error="采集任务已结束"), 409
            row = next((row for row in batch_rows(task) if row["id"] == job_id), None)
            if not row or not row["can_retry"]:
                return jsonify(error="该生成任务不可重试"), 409
            batches = task.setdefault("agent_batches", {})
            previous = batches.get(job_id, {})
            if previous.get("retried_as"):
                return jsonify(error="该生成任务已重试"), 409
            media = job_media(task, job_id)
            new_id = uuid4().hex
            if previous:
                previous["retried_as"] = new_id
            else:
                task["agent_demo_job_retried"] = True
            metadata = photo_upload_metadata()
            batches[new_id] = dict(
                batch=True, status="generating", stage="queued", expires=time.time() + LEASE_SECONDS,
                images=len(photo_rows(media)), media=media,
                uploads=[dict(photo, **metadata) for photo in photo_rows(media)], **metadata)
            save(conn, task)
        submit(current_app._get_current_object(), (task_id, new_id))
        return jsonify(id=new_id), 201

    @bp.post(api + "/tasks/<task_id>/agent/photos/pending")
    def add_pending_photos(task_id):
        files = request.files.getlist("photos")
        if not 1 <= len(files) <= PHOTO_LIMIT:
            return jsonify(error=f"每批请选择 1–{PHOTO_LIMIT} 张图片"), 422
        with state() as catalog, database() as conn, conn:
            conn.execute("BEGIN IMMEDIATE")
            task = get_task(conn, task_id)
            if task["source"] != "udas" or task["publication_status"] != "published":
                abort(404)
            if task["status"] != "open":
                return jsonify(error="采集任务已结束"), 409
            home = next((h for h in catalog["homes"] if h["id"] == task.get("home_id")), {})
            workspaces = home.get("workspaces", [])
            workspace = request.form.get("workspace", "")
            if workspaces and workspace not in workspaces:
                return jsonify(error="请选择当前任务的工作区"), 422
            try:
                metadata = photo_upload_metadata()
                rows = [dict(url=encode_photo(file), workspace=workspace if workspaces else "—", **metadata) for file in files]
            except ValueError as error:
                return jsonify(error=str(error)), 422
            task.setdefault("agent_pending_photos", []).extend(rows)
            save(conn, task)
        return jsonify(uploaded=len(rows)), 201

    @bp.post(api + "/tasks/<task_id>/agent/retry")
    def agent_retry(task_id):
        require_admin()
        return schedule(task_id)

    def schedule(task_id, supplement=None):
        with database() as conn, conn:
            conn.execute("BEGIN IMMEDIATE")
            task = get_task(conn, task_id)
            if task["mode"] != MODE or task["publication_status"] != "published":
                abort(404)
            status = generation(task)["status"]
            if status == "generating":
                return jsonify(error="指令正在生成，请稍候"), 409
            if supplement is None and status != "failed":
                return jsonify(error="只有生成失败的任务可以重试"), 409
            previous = task.get("agent_generation", {})
            job = queue(task, supplement or previous.get("supplement"))
            task["agent_generation"]["uploads"] = previous.get("uploads", [])
            save(conn, task)
        submit(current_app._get_current_object(), job)
        return jsonify(generation=generation(task)), 202

    @bp.post(api + "/tasks/<task_id>/agent/photos")
    def supplement(task_id):
        with state() as catalog, database() as conn, conn:
            conn.execute("BEGIN IMMEDIATE")
            task = get_task(conn, task_id)
            if task["mode"] != MODE or task["publication_status"] != "published":
                abort(404)
            if task["status"] != "open":
                return jsonify(error="采集任务已结束"), 409
            if generation(task)["status"] == "generating":
                return jsonify(error="指令正在生成，请稍后补拍"), 409
            workspace = request.form.get("workspace")
            home = next((h for h in catalog["homes"] if h["id"] == task.get("home_id")), None)
            files = request.files.getlist("photos")
            if not home or workspace not in home["workspaces"] or not files:
                return jsonify(error="请选择当前房源的工作区和照片"), 422
            existing = home.setdefault("photos", {}).get(workspace) or []
            if isinstance(existing, str):
                existing = [existing]
            if len(existing) + len(files) > PHOTO_LIMIT:
                return jsonify(error=f"每个工作区最多上传 {PHOTO_LIMIT} 张照片"), 422
            try:
                new_photos = [encode_photo(file) for file in files]
            except ValueError as error:
                return jsonify(error=str(error)), 422
            home["photos"][workspace] = existing + new_photos
            supplement = dict(workspace=workspace, photos=new_photos) if task.get("agent_packages") else None
            job = queue(task, supplement)
            metadata = photo_upload_metadata()
            task["agent_generation"]["uploads"] = [dict(url=url, workspace=workspace, **metadata) for url in new_photos]
            save(conn, task)
        submit(current_app._get_current_object(), job)
        return jsonify(uploaded=len(files), generation=generation(task)), 201

    @bp.post(api + "/tasks/<task_id>/agent/packages/<package_id>/claim")
    def claim(task_id, package_id):
        with database() as conn, conn:
            conn.execute("BEGIN IMMEDIATE")
            task = get_task(conn, task_id)
            if task["mode"] != MODE or task["publication_status"] != "published":
                abort(404)
            if task["status"] != "open":
                return jsonify(error="采集任务已结束"), 409
            package = next((p for p in task.get("agent_packages", []) if p["id"] == package_id), None)
            if package is None:
                abort(404)
            progress = next(item for item in results(task)[1] if item["id"] == package_id)
            if progress["status"] == "已完成":
                return jsonify(error="指令包已完成"), 409
            package["claimed"] = True
            save(conn, task)
        return jsonify(ok=True)
