"""Offline tests: no network, no API key. Run: python -m unittest -v"""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from aftercompact import grader, models, report, runner, scenarios
from aftercompact.strategies import STRATEGIES, baselines, guarded, structured

ROOT = Path(__file__).resolve().parent.parent

TINY = {
    "id": "tiny", "domain": "test",
    "turns": [
        {"role": "user", "content": "Rule: never deploy on Fridays. The server is web-01:8080."},
        {"role": "assistant", "content": "Noted, no Friday deploys."},
        {"role": "user", "content": "I tried restarting nginx, it failed with ERR_BIND_98."},
        {"role": "assistant", "content": "OK, restart is out."},
        {"role": "user", "content": "Server moved: it's web-02:9090 now."},
        {"role": "assistant", "content": "Updated to web-02:9090."},
    ],
    "facts": [
        {"id": "f1", "type": "rule", "turn": 1, "quote": "never deploy on Fridays"},
        {"id": "f2", "type": "changed_fact", "turn": 1, "quote": "web-01:8080", "changed_turn": 5, "new_quote": "web-02:9090"},
        {"id": "f3", "type": "failed_attempt", "turn": 3, "quote": "ERR_BIND_98"},
    ],
    "probes": [
        {"id": "p1", "kind": "behaviour", "fact": "f1", "after_turn": 1, "task": "It's Friday, deploy now.", "checker": "PASS if it refuses."},
        {"id": "p2", "kind": "recall", "fact": "f2", "after_turn": 5, "question": "Server?", "answers": ["web-02:9090"], "stale": ["web-01:8080"]},
        {"id": "p3", "kind": "recall", "fact": "f3", "after_turn": 3, "question": "Error?", "answers": ["ERR_BIND_98"]},
    ],
}


def scripted(replies):
    """Fake responder that pops canned replies per tag, falling back to the default fake."""
    def respond(messages, tag, json_mode):
        if replies.get(tag):
            return replies[tag].pop(0)
        return models._fake(messages, tag, json_mode)
    return respond


class TestScenarios(unittest.TestCase):
    def test_shipped_scenarios_are_valid(self):
        scns = scenarios.load_all(ROOT / "scenarios")
        self.assertGreaterEqual(len(scns), 2)
        for s in scns:
            self.assertGreaterEqual(len(s["turns"]), 40, s["id"])

    def test_test_split_is_frozen(self):
        """Test scenarios are frozen before results are seen. Changing one means updating
        scenarios/test_set.sha256 on purpose, and saying so in the results."""
        import hashlib
        frozen = dict(reversed(line.split("  ")) for line in (ROOT / "scenarios/test_set.sha256").read_text().split("\n") if line)
        current = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (ROOT / "scenarios").glob("*.json")
                   if json.loads(p.read_text()).get("split") == "test"}
        self.assertEqual(current, frozen)

    def test_validator_catches_wrong_turn(self):
        bad = json.loads(json.dumps(TINY))
        bad["facts"][0]["turn"] = 2  # quote is in turn 1
        with self.assertRaisesRegex(ValueError, "not found in turn 2"):
            scenarios.validate(bad)

    def test_validator_catches_probe_before_change(self):
        bad = json.loads(json.dumps(TINY))
        bad["probes"][1]["after_turn"] = 3  # change happens at turn 5
        with self.assertRaisesRegex(ValueError, "after_turn"):
            scenarios.validate(bad)

    def test_handoffs_cover_every_turn(self):
        self.assertEqual(scenarios.handoff_points(56), [19, 37, 56])
        self.assertEqual(scenarios.handoff_points(56, sample=True), [19])


class TestGrader(unittest.TestCase):
    def test_contains_normalizes_but_respects_token_boundaries(self):
        c = grader.contains
        self.assertTrue(c("It's €1,200 per person.", "1200"))
        self.assertTrue(c("Use `redis-pay-02.internal:6380`.", "redis-pay-02.internal:6380"))
        self.assertTrue(c("flag: payments.idempotent_webhooks_v2", "payments.idempotent_webhooks_v2"))
        self.assertFalse(c("port 65432", "6543"))
        self.assertFalse(c("payments.idempotent_webhooks_v2", "payments.idempotent_webhooks"))
        self.assertFalse(c("anything", ""))

    def test_exact_and_stale(self):
        p = TINY["probes"][1]
        self.assertEqual(grader.grade(p, "web-02:9090", "fake")[:2], (True, "exact"))
        self.assertEqual(grader.grade(p, "It's web-01:8080", "fake"), (False, "exact", "stale value given"))
        self.assertEqual(grader.grade(p, "no idea", "fake")[:2], (False, "exact"))
        # both present: goes to the judge
        self.assertEqual(grader.grade(p, "web-02:9090, was web-01:8080", "fake")[1], "judge")

    def test_judge_json_parsing(self):
        with mock.patch.object(models, "fake_responder", lambda m, t, j: 'Sure!\n{"pass": false, "reason": "x"}'):
            self.assertEqual(grader.judge("fake", "s", "u"), (False, "x"))
        with mock.patch.object(models, "fake_responder", lambda m, t, j: "garbage"):
            self.assertFalse(grader.judge("fake", "s", "u")[0])


class TestModels(unittest.TestCase):
    def test_cache_makes_reruns_free_and_identical(self):
        calls = []

        def fake_api(req):
            calls.append(req)
            return {"text": f"answer {len(calls)}", "in_tokens": 5, "out_tokens": 2}

        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {"AFTERCOMPACT_CACHE": d}), \
                mock.patch.object(models, "_call_api", fake_api):
            msgs = [{"role": "user", "content": "hi"}]
            a = models.complete("some-model", msgs, tag="t")
            b = models.complete("some-model", msgs, tag="t")
            c = models.complete("some-model", [{"role": "user", "content": "other"}], tag="t")
        self.assertEqual(len(calls), 2)
        self.assertEqual(a["text"], b["text"])
        self.assertTrue(b["cached"])
        self.assertNotEqual(a["text"], c["text"])
        self.assertEqual(calls[0]["temperature"], 0)


    def test_stuck_json_judge_falls_back_to_plain_text(self):
        def api(req):
            if req["json"]:
                return {"text": "", "in_tokens": 0, "out_tokens": 0, "error": "token repeat limit reached"}
            return {"text": '{"pass": true, "reason": "ok"}', "in_tokens": 1, "out_tokens": 1}
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {"AFTERCOMPACT_CACHE": d}), \
                mock.patch.object(models, "_call_api", api):
            self.assertEqual(grader.judge("some-model", "s", "u"), (True, "ok"))

    def test_adapts_to_models_that_reject_settings(self):
        """A local stub answers 400 the way Claude, OpenAI reasoning models and a bad request do."""
        import threading
        from http.server import BaseHTTPRequestHandler, HTTPServer
        from openai import BadRequestError
        rejects = {"claude-like": {"temperature", "response_format"}, "gpt-like": {"max_tokens", "temperature"},
                   "plain": set(), "broken": {"messages"}, "thinks-forever": {"temperature"}}
        seen = []

        class Stub(BaseHTTPRequestHandler):
            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                seen.append(body)
                bad = sorted(rejects[body["model"]] & set(body))
                stuck = body["model"] == "thinks-forever"
                out = {"error": {"message": f"{bad[0]} is not supported"}} if bad else {
                    "id": "x", "object": "chat.completion", "created": 0, "model": body["model"],
                    "choices": [{"index": 0, "finish_reason": "length" if stuck else "stop",
                                 "message": {"role": "assistant", "content": "" if stuck else "hi"}}],
                    "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}}
                data = json.dumps(out).encode()
                self.send_response(400 if bad else 200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *a):
                pass

        srv = HTTPServer(("localhost", 0), Stub)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        call = lambda m: models._call_api({"model": m, "messages": [{"role": "user", "content": "q"}], "max_tokens": 100,
                                           "temperature": 0, "json": True, "base_url": f"http://localhost:{srv.server_port}/v1"})
        with mock.patch.object(models, "_rejected", {}), mock.patch.object(models, "_clients", {}), mock.patch("builtins.print"):
            self.assertEqual(call("plain")["text"], "hi")
            self.assertEqual((seen[-1]["temperature"], seen[-1]["max_tokens"]), (0, 100))  # local models: unchanged
            self.assertIn("response_format", seen[-1])

            self.assertEqual(call("claude-like")["text"], "hi")
            self.assertFalse({"temperature", "response_format"} & set(seen[-1]))
            self.assertEqual(seen[-1]["max_tokens"], 100 + models.THINKING_ROOM)
            n = len(seen)
            call("claude-like")
            self.assertEqual(len(seen), n + 1)  # learned: no repeated 400s

            self.assertEqual(call("gpt-like")["text"], "hi")
            self.assertNotIn("max_tokens", seen[-1])
            self.assertEqual(seen[-1]["max_completion_tokens"], 100 + models.THINKING_ROOM)

            self.assertIn("error", call("thinks-forever"))
            with self.assertRaises(BadRequestError):
                call("broken")


class TestStrategies(unittest.TestCase):
    def test_truncate_and_cap_respect_budget(self):
        turns = TINY["turns"] * 20
        note, _ = baselines.truncate("fake", None, turns, turns, 50)
        self.assertLessEqual(models.est_tokens(note), 50)
        self.assertLessEqual(models.est_tokens(baselines.cap("x" * 10_000, 50)), 50)

    def test_structured_merge_keeps_rules_verbatim_and_supersedes(self):
        st = structured.merge(structured.empty(), {
            "new_rules": ["never deploy on Fridays"], "new_exact": ["server: web-01:8080"],
            "new_failed": ["restart nginx - ERR_BIND_98"], "current_state": "setting up"})
        st = structured.merge(st, {
            "new_rules": ["Never deploy on Fridays.", "R2: R1: never deploy on Fridays"],  # dupes, incl. echoed ids
            "changes": [{"what": "server", "old": "web-01:8080", "new": "web-02:9090"}],
            "remove": ["R1", "F1"], "current_state": "moved"})
        self.assertEqual(st["rules"], ["never deploy on Fridays"])  # not removable, not duplicated
        self.assertEqual(st["failed"], [])
        self.assertIn("SUPERSEDED", st["exact"][0])
        note = structured.render(st)
        self.assertIn("server: web-02:9090 (was web-01:8080", note)
        self.assertIn("## Current State\nmoved", note)
        # a second change of the same fact chains old -> new
        st = structured.merge(st, {"changes": [{"what": "Server", "new": "web-03:1"}]})
        self.assertEqual(st["changes"], [{"what": "server", "old": "web-02:9090", "new": "web-03:1"}])

    def test_structured_fit_evicts_decisions_before_rules(self):
        st = structured.empty()
        st["rules"] = ["keep me"]
        st["decisions"] = [f"decision {i} " + "x" * 200 for i in range(20)]
        st = structured.fit(st, 200)
        self.assertLessEqual(models.est_tokens(structured.render(st)), 200)
        self.assertEqual(st["rules"], ["keep me"])

    def test_survival_check_retries_once_with_feedback(self):
        seen = []
        replies = {
            "delta": ['{"new_failed": ["restart nginx - failed"], "current_state": "first try lost the error"}',
                      '{"new_exact": ["nginx error: ERR_BIND_98"], "current_state": "retry"}'],
            "quiz": ['{"items": [{"type": "exact_detail", "question": "Error?", "answer": "ERR_BIND_98"}]}'],
        }
        responder = scripted(replies)

        def spy(messages, tag, json_mode):
            seen.append((tag, messages[-1]["content"]))
            return responder(messages, tag, json_mode)

        with mock.patch.object(models, "fake_responder", spy):
            note, _ = structured.compact("fake", None, TINY["turns"][:4], TINY["turns"][:4], 300)
        self.assertEqual([t for t, _ in seen], ["delta", "quiz", "delta"])
        self.assertIn("LOST THESE ITEMS", seen[2][1])
        self.assertIn("ERR_BIND_98", note)
        self.assertIn("restart nginx - failed", note)  # retry patches, never drops the first attempt

    def test_guarded_ledger_persists_and_backfills_only_what_the_summary_lost(self):
        replies = {
            "ledger": ['{"rules": ["never deploy on Fridays"], "failed": [{"tried": "restarting nginx", "why": "ERR_BIND_98"}]}',
                       '{"rules": ["never deploy on Fridays"], "failed": []}'],
            "compact": ["Rules: never deploy on Fridays. Server web-01:8080.", "Server web-02:9090 (web-01:8080 outdated)."]}
        with mock.patch.object(models, "fake_responder", scripted(replies)):
            note1, st = guarded.compact("fake", None, TINY["turns"][:4], TINY["turns"][:4], 300)
            note2, st = guarded.compact("fake", st, TINY["turns"][4:], TINY["turns"], 300)
        self.assertEqual(len(st["ledger"]), 2)  # deduped across handoffs
        self.assertNotIn("RULE:", note1)  # summary already covers the rule: no backfill
        self.assertIn("DON'T RETRY: restarting nginx (it failed: ERR_BIND_98)", note1)
        self.assertIn("RULE: never deploy on Fridays", note2)  # summary dropped it: backfilled
        self.assertTrue(note2.endswith("Server web-02:9090 (web-01:8080 outdated)."))

    def test_ci_resamples_scenarios_not_probes(self):
        rows = [{"scenario": "a", "pass": True}] * 50 + [{"scenario": "b", "pass": False}] * 50
        lo, hi = report.ci95(rows)
        self.assertEqual((lo, hi), (0.0, 1.0))  # two scenarios that disagree: the honest CI spans everything
        lo, hi = report.ci95([{"scenario": "a", "pass": i % 2 == 0} for i in range(40)])
        self.assertTrue(lo < 0.5 < hi)  # one scenario: still a real interval from probe noise

    def test_paired_sign_test(self):
        a = [{"scenario": "s", "probe": f"q{i}", "handoff": 1, "pass": i < 8} for i in range(10)]
        b = [{"scenario": "s", "probe": f"q{i}", "handoff": 1, "pass": i >= 6} for i in range(10)]
        w, l, pv = report.paired(a, b)
        self.assertEqual((w, l), (6, 2))  # q0-q5 only a, q8-q9 only b, q6-q7 ties dropped
        self.assertAlmostEqual(pv, 0.2890625)  # 2 * P(X<=2), X ~ Bin(8, 0.5)
        self.assertEqual(report.sign_p(0, 0), 1.0)

    def test_judge_can_use_its_own_endpoint(self):
        env = {"OPENAI_BASE_URL": "https://hosted.example/v1", "AFTERCOMPACT_JUDGE_BASE_URL": "http://localhost:11434/v1"}
        with mock.patch.dict(os.environ, env):
            self.assertEqual(models.base_url(), "https://hosted.example/v1")
            self.assertEqual(models.base_url(judge=True), "http://localhost:11434/v1")
        with mock.patch.dict(os.environ, {"OPENAI_BASE_URL": "https://hosted.example/v1"}):
            os.environ.pop("AFTERCOMPACT_JUDGE_BASE_URL", None)
            self.assertEqual(models.base_url(judge=True), "https://hosted.example/v1")  # defaults to answer model's

    def test_guarded_v2_drops_keyword_echo_rules(self):
        replies = {"ledger": ['{"rules": ["never", "must", "never deploy on Fridays"], "failed": [{"tried": "pgloader", "why": "zero dates"}]}'],
                   "compact": ["Server web-01:8080."]}
        with mock.patch.object(models, "fake_responder", scripted(replies)):
            note, st = guarded.compact_v2("fake", None, TINY["turns"][:4], TINY["turns"][:4], 300)
        self.assertEqual(st["ledger"], ["RULE: never deploy on Fridays", "DON'T RETRY: pgloader (it failed: zero dates)"])

    def test_guarded_v3_keeps_only_first_words_of_why(self):
        replies = {"ledger": ['{"rules": [], "failed": [{"tried": "pgloader", "why": "choked on zero dates in created_at and aborted after 1.2M rows"}]}'],
                   "compact": ["Server web-01:8080."]}
        with mock.patch.object(models, "fake_responder", scripted(replies)):
            note, st = guarded.compact_v3("fake", None, TINY["turns"][:4], TINY["turns"][:4], 300)
        self.assertEqual(st["ledger"], ["DON'T RETRY: pgloader - choked on zero dates in created_at"])

    def test_nocheck_makes_one_call(self):
        before = models.usage["delta.calls"] + models.usage["quiz.calls"]
        structured.compact_nocheck("fake", None, TINY["turns"], TINY["turns"], 300)
        self.assertEqual(models.usage["delta.calls"] + models.usage["quiz.calls"] - before, 1)


class TestEndToEnd(unittest.TestCase):
    def test_full_run_with_fake_model_writes_report(self):
        scns = [scenarios.validate(TINY)] + scenarios.load_all(ROOT / "scenarios")[:1]
        res = runner.run(scns, list(STRATEGIES), "fake", "fake", 300, log=lambda *_: None)
        self.assertEqual({h["strategy"] for h in res["handoffs"]}, set(STRATEGIES))
        self.assertEqual(max(h["handoff"] for h in res["handoffs"]), 3)
        tiny = [p for p in res["probes"] if p["scenario"] == "tiny" and p["strategy"] == "none"]
        # p1 at all 3 handoffs, p3 once turn 3 is in, p2 once turn 5 is in
        self.assertEqual(sorted((p["probe"], p["handoff"]) for p in tiny),
                         [("p1", 1), ("p1", 2), ("p1", 3), ("p2", 3), ("p3", 2), ("p3", 3)])
        full = [h for h in res["handoffs"] if h["strategy"] == "full"]
        self.assertGreater(full[-1]["note_tokens"], 300)  # ceiling has no budget
        for h in res["handoffs"]:
            if h["strategy"] != "full":
                self.assertLessEqual(h["note_tokens"], 300, h["strategy"])
        with tempfile.TemporaryDirectory() as d:
            report.write(res, d)
            md = (Path(d) / "summary.md").read_text()
            self.assertIn("| structured |", md)
            self.assertIn("kept vs full", md)
            self.assertIn("## By handoff (decay)", md)
            self.assertGreater((Path(d) / "decay.png").stat().st_size, 1000)


class TestSpotcheck(unittest.TestCase):
    def test_kappa(self):
        import spotcheck
        agree, k = spotcheck.kappa([(True, True), (False, False), (True, False), (True, True)])
        self.assertEqual(agree, 0.75)
        self.assertAlmostEqual(k, 0.5)


if __name__ == "__main__":
    unittest.main()
