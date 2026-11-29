# -*- coding: utf-8 -*-
"""
workflow_engine.py — Trình thiết kế, kiểm định & thực thi Workflow Node-based cho HAPPY SOCIAL AI FACTORY 20.0.

Hỗ trợ đúng 16 loại Node chuẩn:
- Trigger, Schedule, FacebookInsights, TrendResearch, AIPrompt, ScriptGenerator,
  ImageRenderer, VideoRenderer, QualityControl, Condition, HumanApproval,
  Publish, CommentReply, Learning, Report, Notification.

Bảo mật & An toàn:
- CẤM thực thi mã tùy ý (`eval`, `exec`, shell command tự do đều bị chặn hoàn toàn).
- Nhánh điều kiện (`Condition`) chỉ dùng bộ so sánh thuộc tính an toàn (`==`, `!=`, `>`, `>=`, `<`, `<=`, `in`).
- Vòng lặp có giới hạn cứng (`MAX_WORKFLOW_STEPS = 50`, `max_loop_iterations <= 10`).
- Tự động khởi tạo 6 workflow mẫu cho 6 Fanpage tại thư mục `workflows/`.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from meta_connection_manager import VN_TZ

BASE_DIR = Path(__file__).resolve().parent
WORKFLOWS_DIR = BASE_DIR / "workflows"

ALLOWED_NODE_TYPES = {
    "Trigger",
    "Schedule",
    "FacebookInsights",
    "TrendResearch",
    "AIPrompt",
    "ScriptGenerator",
    "ImageRenderer",
    "VideoRenderer",
    "QualityControl",
    "Condition",
    "HumanApproval",
    "Publish",
    "CommentReply",
    "Learning",
    "Report",
    "Notification",
}

FORBIDDEN_CONFIG_KEYS = {"code", "python_code", "eval", "exec", "shell", "cmd", "powershell", "bash"}
MAX_LOOP_ITERATIONS = 10
MAX_WORKFLOW_STEPS = 50


def safe_eval_condition(context: Dict[str, Any], field: str, operator: str, expected: Any) -> bool:
    """Bộ đánh giá điều kiện an toàn, không dùng eval()."""
    actual = context.get(field)
    if operator == "==":
        return actual == expected
    if operator == "!=":
        return actual != expected
    if operator == ">":
        return actual is not None and float(actual) > float(expected)
    if operator == ">=":
        return actual is not None and float(actual) >= float(expected)
    if operator == "<":
        return actual is not None and float(actual) < float(expected)
    if operator == "<=":
        return actual is not None and float(actual) <= float(expected)
    if operator == "in":
        return isinstance(expected, (list, tuple, str)) and actual in expected
    raise ValueError(f"Toán tử điều kiện không được phép: {operator}")


class WorkflowEngine:
    def __init__(self, workflows_dir: Path = WORKFLOWS_DIR):
        self.workflows_dir = Path(workflows_dir)
        self.workflows_dir.mkdir(parents=True, exist_ok=True)
        self.node_handlers: Dict[str, Callable[[Dict[str, Any], Dict[str, Any]], Dict[str, Any]]] = {}

    def register_node_handler(self, node_type: str, fn: Callable[[Dict[str, Any], Dict[str, Any]], Dict[str, Any]]) -> None:
        if node_type not in ALLOWED_NODE_TYPES:
            raise ValueError(f"Node type không hợp lệ: {node_type}")
        self.node_handlers[node_type] = fn

    def validate_workflow(self, wf: Dict[str, Any]) -> Dict[str, Any]:
        errors: List[str] = []
        if not isinstance(wf, dict):
            return {"valid": False, "errors": ["Workflow phải là JSON object."]}

        nodes = wf.get("nodes")
        edges = wf.get("edges", [])
        if not isinstance(nodes, list) or not nodes:
            errors.append("Workflow phải có danh sách `nodes` không rỗng.")
            return {"valid": False, "errors": errors}

        node_ids = set()
        for n in nodes:
            nid = n.get("id")
            ntype = n.get("type")
            cfg = n.get("config") or {}
            if not nid:
                errors.append("Có node thiếu `id`.")
            elif nid in node_ids:
                errors.append(f"Trùng node id: {nid}")
            node_ids.add(nid)

            if ntype not in ALLOWED_NODE_TYPES:
                errors.append(f"Loại node không được phép (chặn thực thi mã tùy ý): {ntype}")

            if not isinstance(cfg, dict):
                errors.append(f"Config của node {nid} phải là object.")
            else:
                bad_keys = FORBIDDEN_CONFIG_KEYS.intersection({k.lower() for k in cfg.keys()})
                if bad_keys:
                    errors.append(f"Node {nid} chứa khóa bị cấm thực thi mã tùy ý: {sorted(bad_keys)}")
                max_iter = int(cfg.get("max_iterations", 1))
                if max_iter > MAX_LOOP_ITERATIONS:
                    errors.append(f"Node {nid} vượt giới hạn vòng lặp cho phép ({max_iter} > {MAX_LOOP_ITERATIONS}).")

        for e in edges:
            if e.get("from") not in node_ids or e.get("to") not in node_ids:
                errors.append(f"Edge nối tới node không tồn tại: {e}")

        return {"valid": len(errors) == 0, "errors": errors}

    def save_workflow(self, wf: Dict[str, Any], filename: Optional[str] = None) -> Path:
        chk = self.validate_workflow(wf)
        if not chk["valid"]:
            raise ValueError("Workflow không hợp lệ: " + "; ".join(chk["errors"]))
        fname = filename or f"{wf.get('workflow_id', 'custom')}.workflow.json"
        out_p = self.workflows_dir / fname
        out_p.write_text(json.dumps(wf, ensure_ascii=False, indent=2), encoding="utf-8")
        return out_p

    def load_workflow(self, path_or_name: str | Path) -> Dict[str, Any]:
        p = Path(path_or_name)
        if not p.exists():
            p = self.workflows_dir / str(path_or_name)
        wf = json.loads(p.read_text(encoding="utf-8"))
        chk = self.validate_workflow(wf)
        if not chk["valid"]:
            raise ValueError("Workflow tải lên không hợp lệ: " + "; ".join(chk["errors"]))
        return wf

    def execute(self, wf: Dict[str, Any], initial_context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        chk = self.validate_workflow(wf)
        if not chk["valid"]:
            return {"ok": False, "status": "invalid_workflow", "errors": chk["errors"]}

        ctx: Dict[str, Any] = dict(initial_context or {})
        nodes_by_id = {n["id"]: n for n in wf["nodes"]}
        edges = wf.get("edges", [])
        start_id = wf.get("entry_node") or wf["nodes"][0]["id"]

        visit_counts: Dict[str, int] = {}
        trace: List[Dict[str, Any]] = []
        current_id: Optional[str] = start_id
        steps = 0

        while current_id is not None:
            steps += 1
            if steps > MAX_WORKFLOW_STEPS:
                return {"ok": False, "status": "max_steps_exceeded", "trace": trace, "context": ctx}

            node = nodes_by_id[current_id]
            ntype = node["type"]
            cfg = node.get("config") or {}
            max_iter = min(MAX_LOOP_ITERATIONS, int(cfg.get("max_iterations", 3)))
            visit_counts[current_id] = visit_counts.get(current_id, 0) + 1
            if visit_counts[current_id] > max_iter:
                return {"ok": False, "status": "loop_limit_reached", "node_id": current_id, "trace": trace}

            # Tạm dừng nếu gặp HumanApproval chưa được phê duyệt
            if ntype == "HumanApproval" and not ctx.get("human_approved", False):
                trace.append({"node_id": current_id, "type": ntype, "outcome": "awaiting_human_approval"})
                return {"ok": True, "status": "paused_for_approval", "paused_at": current_id, "trace": trace, "context": ctx}

            branch = "default"
            try:
                if ntype == "Condition":
                    cond_ok = safe_eval_condition(
                        ctx,
                        field=str(cfg.get("field", "")),
                        operator=str(cfg.get("operator", "==")),
                        expected=cfg.get("value"),
                    )
                    branch = "true" if cond_ok else "false"
                    trace.append({"node_id": current_id, "type": ntype, "outcome": branch})
                else:
                    handler = self.node_handlers.get(ntype)
                    if handler:
                        out = handler(cfg, ctx)
                        ctx.update(out or {})
                    else:
                        ctx[f"last_{ntype.lower()}"] = "ok"
                    trace.append({"node_id": current_id, "type": ntype, "outcome": "ok"})
            except Exception as exc:
                on_err = cfg.get("on_error", "stop")
                trace.append({"node_id": current_id, "type": ntype, "outcome": "error", "error": str(exc)})
                if on_err == "stop":
                    return {"ok": False, "status": "node_error", "failed_node": current_id, "error": str(exc), "trace": trace}
                branch = "error"

            # Chọn node kế tiếp theo branch
            next_id = None
            for e in edges:
                if e["from"] == current_id and e.get("when", "default") == branch:
                    next_id = e["to"]
                    break
            if next_id is None and branch != "default":
                for e in edges:
                    if e["from"] == current_id and e.get("when", "default") == "default":
                        next_id = e["to"]
                        break
            current_id = next_id

        return {"ok": True, "status": "completed", "steps": steps, "trace": trace, "context": ctx}

    def generate_6_fanpage_workflows(self, profiles_path: Path = BASE_DIR / "fanpage_profiles.json") -> List[str]:
        """Tạo 6 file workflow JSON mẫu cho 6 Fanpage."""
        profiles = json.loads(profiles_path.read_text(encoding="utf-8")).get("fanpages", {})
        created: List[str] = []
        for pid, prof in profiles.items():
            wf = {
                "workflow_id": f"autopilot_{pid}_v20",
                "name": f"Quy trình Cloud Autopilot — {prof.get('display_name', pid)}",
                "fanpage_id": pid,
                "timezone": "Asia/Ho_Chi_Minh",
                "created_at": datetime.now(VN_TZ).isoformat(timespec="seconds"),
                "entry_node": "n_schedule",
                "nodes": [
                    {"id": "n_schedule", "type": "Schedule", "config": {"slots": ["06:30", "11:30", "19:30"]}},
                    {"id": "n_insights", "type": "FacebookInsights", "config": {"days": 30, "on_error": "continue"}},
                    {"id": "n_trends", "type": "TrendResearch", "config": {"geo": "VN"}},
                    {"id": "n_script", "type": "ScriptGenerator", "config": {"reels_count": 3, "mix": "70-20-10"}},
                    {"id": "n_img", "type": "ImageRenderer", "config": {"resolution": "1080x1920", "palettes": prof.get("palettes", [])}},
                    {"id": "n_vid", "type": "VideoRenderer", "config": {"duration_sec": 16.0, "mode": "CLOUD", "max_iterations": 2}},
                    {"id": "n_qc", "type": "QualityControl", "config": {"require_9x16": True, "require_audio": True}},
                    {"id": "n_cond_qc", "type": "Condition", "config": {"field": "qc_passed", "operator": "==", "value": True}},
                    {"id": "n_approval", "type": "HumanApproval", "config": {"required_when_first_live": True}},
                    {"id": "n_publish", "type": "Publish", "config": {"dry_run_default": True, "lead_hours": 48}},
                    {"id": "n_comments", "type": "CommentReply", "config": {"safe_categories_only": True}},
                    {"id": "n_learn", "type": "Learning", "config": {"brain": "V70"}},
                    {"id": "n_report", "type": "Report", "config": {"formats": ["html", "json", "xlsx"]}},
                    {"id": "n_notify", "type": "Notification", "config": {"channel": "dashboard_log"}},
                ],
                "edges": [
                    {"from": "n_schedule", "to": "n_insights"},
                    {"from": "n_insights", "to": "n_trends"},
                    {"from": "n_trends", "to": "n_script"},
                    {"from": "n_script", "to": "n_img"},
                    {"from": "n_img", "to": "n_vid"},
                    {"from": "n_vid", "to": "n_qc"},
                    {"from": "n_qc", "to": "n_cond_qc"},
                    {"from": "n_cond_qc", "to": "n_approval", "when": "true"},
                    {"from": "n_cond_qc", "to": "n_notify", "when": "false"},
                    {"from": "n_approval", "to": "n_publish"},
                    {"from": "n_publish", "to": "n_comments"},
                    {"from": "n_comments", "to": "n_learn"},
                    {"from": "n_learn", "to": "n_report"},
                    {"from": "n_report", "to": "n_notify"},
                ],
            }
            p = self.save_workflow(wf, f"{pid}.workflow.json")
            created.append(str(p))
        return created
