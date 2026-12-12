#!/usr/bin/env python3
"""Build docs/results/REPORT.md from Harbor job dirs. stdlib only.
usage: bench/.venv/bin/python bench/report.py [--jobs bench/jobs] [--out docs/results/REPORT.md] [--title-suffix S]
Read-only on the job dirs."""
import argparse, datetime as dt, json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HARNESSES = ("freehand", "gohand")
# GLM-5 on AWS Bedrock (standard, US regions), USD per 1M tokens. Verified 2026-12-12 against the AWS Bedrock
# pricing page (aws.amazon.com/bedrock/pricing) and Portkey's models DB (Portkey-AI/models pricing/bedrock.json,
# zai.glm-5: 0.0001 / 0.00032 cents per token). Bedrock lists no cached-read price for GLM-5, so cached tokens
# are billed at the input price (upper bound).
P_IN, P_OUT = 1.00, 3.20
BUDGET = 20.0
WORST_MULT = 3  # conservative worst-case: every token billed at 3x the verified price
SECRET = re.compile(r"(pk-[A-Za-z0-9_-]{8,}|sk-[A-Za-z0-9_-]{8,}|PORTKEY_API_KEY=\S+|Bearer\s+\S+)")


def red(s):
    return SECRET.sub("[redacted]", s)


def jload(p):
    try:
        return json.loads(Path(p).read_text())
    except Exception:
        return None


def tail(p, n=3, width=200):
    try:
        lines = [l.rstrip() for l in Path(p).read_text(errors="replace").splitlines() if l.strip()]
    except Exception:
        return None
    return [red(l[-width:]) for l in lines[-n:]]


def ts(s):
    try:
        return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
    except Exception:
        return None


def tasks():
    return [l.strip() for l in (ROOT / "bench/tasks.txt").read_text().splitlines()
            if l.strip() and not l.strip().startswith("#")]


def find_trials(jobs, harness):
    """task -> list of trial dirs (oldest first)."""
    out = {}
    base = jobs / harness
    for r in sorted(base.glob("*/*/result.json")) if base.is_dir() else []:
        d = jload(r)
        if not d or "task_name" not in d:
            continue
        out.setdefault(d["task_name"].split("/")[-1], []).append(r.parent)
    return out


def analyse(tdir):
    d = jload(tdir / "result.json")
    ar = d.get("agent_result") or {}
    meta = jload(tdir / "agent/harness/.state/meta.json")
    rew = ((d.get("verifier_result") or {}).get("rewards") or {}).get("reward")
    exc = d.get("exception_info")
    t0, t1 = ts(d.get("started_at") or ""), ts(d.get("finished_at") or "")
    wall = (t1 - t0).total_seconds() if t0 and t1 else None
    inp, cac, out = ar.get("n_input_tokens"), ar.get("n_cache_tokens") or 0, ar.get("n_output_tokens")
    recomputed = None if inp is None or out is None else ((inp) * P_IN + out * P_OUT) / 1e6
    exit_code = None
    tl = tdir / "trial.log"
    if tl.exists():
        m = re.findall(r"exited (-?\d+)", tl.read_text(errors="replace"))
        exit_code = int(m[-1]) if m else None
    status = (meta or {}).get("status")
    reasons = []
    if exc:
        etype = exc.get("exception_type") if isinstance(exc, dict) else str(exc)
        emsg = red(str((exc.get("exception_message") if isinstance(exc, dict) else exc))[:200])
        if etype == "AgentTimeoutError":
            reasons.append(("model", f"agent hit the 1 h cap (AgentTimeoutError)"))
        else:
            reasons.append(("harness", f"exception {etype}: {emsg}"))
    if exit_code not in (None, 0):
        reasons.append(("harness", f"agent process exit code {exit_code}"))
    if meta is None and "agent_result" in d and not (exc and (exc.get("exception_type") == "AgentTimeoutError")):
        reasons.append(("harness", "missing .state/meta.json"))
    if meta and (meta.get("crashes") or status in ("error", "failed", "crashed", "running")):
        reasons.append(("harness", f"meta status={status} crashes={meta.get('crashes')}"))
    if rew is None and not exc:
        reasons.append(("harness", "no verifier reward"))
    harness_bad = [m for k, m in reasons if k == "harness"]
    if harness_bad:
        cls = "harness-caused"
    elif rew is not None and rew >= 1:
        cls = "OK"
    elif reasons or rew is not None:
        cls = "model-failure"
    else:
        cls = "harness-caused"
    ev = [f"reward={rew}", f"exit={exit_code if exit_code is not None else 'n/a'}",
          f"meta.status={status or 'n/a'}", f"exception={'none' if not exc else reasons[0][1]}"]
    if cls != "OK":
        st = tail(tdir / "agent/harness/log/stderr.log")
        ev.append("stderr tail: " + (" / ".join(st) if st else "(empty or absent)"))
        ev += [m for _, m in reasons if m not in ev]
    return dict(reward=rew, exc=bool(exc), wall=wall, inp=inp, cac=cac, out=out,
                metered=ar.get("cost_usd"), recomputed=recomputed, cls=cls, ev=ev, status=status,
                trial=tdir.name)


def fmt(x, f="{:,}", na="n/a"):
    return na if x is None else f.format(x)


def dur(s):
    return "n/a" if s is None else f"{int(s // 60)}m{int(s % 60):02d}s"


def sanity_tasks():
    d = ROOT / "bench/sanity_tasks"
    return sorted(x.name for x in d.iterdir() if (x / "task.toml").exists()) if d.is_dir() else []


def tb2_tasks():
    f = ROOT / "bench/tasks_tb2.txt"
    return [l.strip() for l in f.read_text().splitlines() if l.strip() and not l.strip().startswith("#")] if f.exists() else []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", default=str(ROOT / "bench/jobs"))
    ap.add_argument("--out", default=str(ROOT / "docs/results/REPORT.md"))
    ap.add_argument("--title-suffix", default="")
    a = ap.parse_args()
    jobs, outp = Path(a.jobs), Path(a.out)
    SECTIONS = [("Original 5 TB4 tasks", tasks(), "", "Terminal-Bench 4 (hard tasks picked for low local load)"),
                ("Sanity tasks (custom, NOT Terminal-Bench)", sanity_tasks(), "-sanity",
                 "4 small custom Harbor tasks in `bench/sanity_tasks/` (pytest verifiers, reference solutions validated with Harbor's oracle agent); written to show the agent works end to end on tasks the model can solve"),
                ("Terminal-Bench 2.0 (GLM-5 published: 56.2% with Terminus-2)", tb2_tasks(), "-tb2",
                 "5 Terminal-Bench 2.0 tasks (`bench/tasks_tb2.txt`: the 4 easy tasks plus 1 medium). The 56.2% is Z.ai's published number with a different harness (Terminus-2) on all of TB 2.0; shown as context only, NOT comparable to this 5-task, one-trial-each run")]
    SECTIONS = [x for x in SECTIONS if x[1]]
    tl = tasks()
    R = {}   # (section index, harness) -> {task: analysis}
    X = {}
    for si, (_, stl, tag, _) in enumerate(SECTIONS):
        for h in HARNESSES:
            ft = find_trials(jobs, h + tag)
            R[si, h], X[si, h] = {}, {}
            for t in stl:
                if t in ft:
                    R[si, h][t] = analyse(ft[t][-1])
                    X[si, h][t] = len(ft[t]) - 1
    L = []
    w = L.append
    w(f"# gohand vs Freehand on Terminal-Bench 4 and custom sanity tasks{a.title_suffix}\n")
    w(f"Generated {dt.datetime.now().strftime('%Y-%m-%d %H:%M')} by `bench/report.py` from `{Path(a.jobs).name}` job dirs.\n")
    w("## Configuration\n")
    for l in [
        "Harbor 0.22.0; Terminal-Bench 4 dataset 4.0.0; one trial per task, `-n 1` (one trial at a time)",
        "Model: GLM-5 (`zai.glm-5`) via Portkey, provider `openai-chat`, `api_base=https://api.portkey.ai/v1`",
        "Agent timeout multiplier 0.125 (1 h cap); verifier timeout multiplier 3 (added after the oracle verifier hit its 300 s cap under CPU contention; identical for both harnesses)",
        "`max_cost_usd=15` per trial on the flat status-line meter (about $1.50 of real GLM-5 spend; raised after a run capped at 1.2 stopped agents too early to be informative; the earlier capped run is kept as `bench/archive/REPORT_capped_run.md`) (the agent stops itself when its own metered cost reaches it)",
        "Docker credential-helper workaround: `DOCKER_CONFIG` pointing at a credential-free config dir (Docker Desktop's helper hangs on this Mac; public pulls need no creds)",
        *[f"{n}: " + ", ".join(f"`{t}`" for t in stl) + f" ({d})" for n, stl, _, d in SECTIONS],
        "Harnesses: Python Freehand (`freehand.integrations.harbor:FreehandAgent`, pinned upstream 67a9683) and gohand (`bench/adapter.py:GoHandAgent`, Go binary)",
    ]:
        w(f"- {l}")
    w("")
    w("## Cost basis\n")
    w(f"- Headline cost is recomputed from token counts at GLM-5 on Amazon Bedrock list price (standard mode): **${P_IN:.2f} / 1M input, ${P_OUT:.2f} / 1M output**.")
    w("- Source (verified 2026-12-12): the [AWS Bedrock pricing page](https://aws.amazon.com/bedrock/pricing/) (GLM 5, Standard tier, US East/US West: $1.00 in / $3.20 out per 1M) and [Portkey's model pricing DB](https://github.com/Portkey-AI/models/blob/main/pricing/bedrock.json) (`zai.glm-5`, standard), which agree. Z.ai's [own price list](https://docs.z.ai/guides/overview/pricing) for GLM-5 is also $1 / $3.20 (cached input $0.20).")
    w("- Bedrock lists no cached-input price for GLM-5 (Z.ai's own API lists $0.20); cached tokens are billed at the input price here (upper bound).")
    w("- \"Metered\" is the agent's own status-line cost from the adapter's flat $10 / $1 / $50 pricing. It drives `max_cost_usd` and is shown only as an upper-bound sanity figure. Upstream Freehand pins these flat rates for benchmark runs on purpose (agent.py PRICING comment: 'Benchmark runs pin flat ... rates instead (integrations/harbor.py)'); they are the prices the model sees in its status line, not a billing figure, and overriding them (`pricing_per_token`) would change the prompt and break equivalence with upstream's benchmark setup. Its flat pricing is not the real provider price (it is a generic adapter setting, far above GLM-5's list price), so the <$20 budget is judged on the real price-based cost, with a conservative worst case alongside.\n")
    w("## Per-task results\n")
    tot = {}
    for si, (sname, stl, tag, _) in enumerate(SECTIONS):
        w(f"## {sname}\n")
        for h in HARNESSES:
            w(f"### {sname}: {h}\n")
            w("| Task | Result | Class | Wall | Input tok | Cached tok | Output tok | Metered $ (flat) | Recomputed $ (Bedrock) |")
            w("|---|---|---|---|---|---|---|---|---|")
            passed = ran = 0
            rec = met = 0.0
            for t in stl:
                r = R[si, h].get(t)
                if not r:
                    w(f"| {t} | not run | not run | - | - | - | - | - | - |")
                    continue
                ran += 1
                ok = r["reward"] is not None and r["reward"] >= 1
                passed += ok
                rec += r["recomputed"] or 0
                met += r["metered"] or 0
                label = "PASS" if ok else ("ERROR" if r["exc"] else "FAIL")
                w(f"| {t} | {label} | {r['cls']} | {dur(r['wall'])} | {fmt(r['inp'])} | {fmt(r['cac'])} | {fmt(r['out'])} | "
                  f"{fmt(r['metered'], '${:.2f}')} | {fmt(r['recomputed'], '${:.2f}')} |")
            w("")
            tot[si, h] = dict(passed=passed, ran=ran, rec=rec, met=met)
            if any(X[si, h].values()):
                w("Note: extra trials exist for " + ", ".join(t for t, n in X[si, h].items() if n) + "; the latest per task is shown.\n")
    w("## Accuracy and spend\n")
    w("| Section | Harness | Tasks run | Passed | Accuracy | Metered $ (flat) | Recomputed $ (Bedrock) |")
    w("|---|---|---|---|---|---|---|")
    for si, (sname, stl, _, _) in enumerate(SECTIONS):
        for h in HARNESSES:
            t = tot[si, h]
            acc = f"{t['passed']}/{len(stl)} = {100 * t['passed'] / len(stl):.0f}%"
            w(f"| {sname} | {h} | {t['ran']}/{len(stl)} | {t['passed']} | {acc} | ${t['met']:.2f} | ${t['rec']:.2f} |")
    spend = sum(t["rec"] for t in tot.values())
    smet = sum(t["met"] for t in tot.values())
    w("")
    worst = spend * WORST_MULT
    w(f"Total spend across ALL sections, both harnesses:")
    w(f"- (a) Real GLM-5 price-based cost (${P_IN:.2f} / ${P_OUT:.2f} per 1M, cached billed as input): **${spend:.2f}**. This is the cost basis. (The original-5 section was budgeted against ${BUDGET:.0f}; the later sections were each budgeted at about $8 of additional real spend.)")
    w(f"- (b) Agents' flat status-line meter ($10 / $1 / $50 adapter pricing; not the real provider price), upper-bound sanity figure: ${smet:.2f}.")
    w(f"- Worst case, every token billed at {WORST_MULT}x the verified price: ${worst:.2f}.\n")
    w("## Harness-caused failures\n")
    w("Each trial is classified as OK (reward 1), model-failure (reward 0 from a clean run, including the agent's own 1 h or max-cost stop), or harness-caused (setup/install error, binary crash, non-zero agent exit, missing meta.json, Docker/verifier/infrastructure exception, no reward).\n")
    n_bad = {h: 0 for h in HARNESSES}
    n_all = {h: 0 for h in HARNESSES}
    missing_b = []
    for si, (sname, stl, _, _) in enumerate(SECTIONS):
        for h in HARNESSES:
            w(f"### {sname}: {h}\n")
            for t in stl:
                r = R[si, h].get(t)
                if not r:
                    w(f"- `{t}`: **not run**")
                    if h == "gohand":
                        missing_b.append(t)
                    continue
                n_all[h] += 1
                n_bad[h] += r["cls"] == "harness-caused"
                note = f" (agent stopped: {r['status']})" if r["status"] not in (None, "completed", "idle", "stopped") and r["cls"] != "harness-caused" else ""
                w(f"- `{t}` (`{r['trial']}`): **{r['cls']}**{note} - " + "; ".join(r["ev"]))
            w("")
    w("## Verdict\n")
    nt = sum(len(x[1]) for x in SECTIONS)
    if missing_b:
        v = f"INCOMPLETE: gohand has not run {len(missing_b)} of {nt} tasks ({', '.join(missing_b)}); harness-caused failures so far: {n_bad['gohand']}."
    elif n_bad["gohand"] == 0:
        v = f"gohand had ZERO harness-caused failures across {n_all['gohand']} trials in all sections."
    else:
        v = f"gohand had {n_bad['gohand']} harness-caused failure(s) across {n_all['gohand']} trials: NOT zero."
    w(f"**{v}** (Freehand harness-caused failures: {n_bad['freehand']}.)\n")
    for si, (sname, stl, _, _) in enumerate(SECTIONS):
        w("- " + sname + ": " + "; ".join(f"{h} {tot[si, h]['passed']}/{len(stl)} passed" for h in HARNESSES))
    w("")
    w("## Deviations and caveats\n")
    for l in [
        "CA bundle injection: `bun-sourcemap-leak`'s task image has no usable CA bundle, so HTTPS to api.portkey.ai first failed with a certificate verification error (python: `CERTIFICATE_VERIFY_FAILED`; Go: `x509: certificate signed by unknown authority`) before any model call, for both harnesses (meta.status=error, model_calls=0). That evidence is kept in `bench/archive/bun_tls_failure/`. To restore the original task list, both harnesses now upload certifi's public cacert.pem into the container (`bench/cabundle.py`, shared mixin) and receive `SSL_CERT_FILE`/`REQUESTS_CA_BUNDLE`/`CURL_CA_BUNDLE` via `--ae`; the Python side runs as `adapter:FreehandCAAgent` (upstream FreehandAgent plus the mixin, otherwise unchanged). All 10 trials counted above (5 tasks x 2 harnesses) were run in one uniform pass with this injection; an earlier pass without it (4 of 5 tasks, same outcomes class: all model failures) was superseded and removed (recoverable from git history) and is not counted.",
        "Interim swap: `freecad-platform-drawing` was briefly run in place of `bun-sourcemap-leak` without user approval; the swap was reverted and those jobs are not counted.",
        "Smoke-test trials (`bench/archive/smoke/`) and the oracle check (`bench/jobs/oracle`) are separate runs and are not included in any number above.",
        "The 5-task subset was chosen for low local load (2 CPUs / 4 GB, single container, small images) and shortest expert time estimates, so it is biased toward short tasks. This is a harness-equivalence check, not a leaderboard number; accuracy on 5 tasks has very wide error bars.",
        "Sanity tasks are custom (not Terminal-Bench): `bench/sanity_tasks/{csv-top3,fix-inventory,shell-spec,config-report}`, single-container Harbor tasks (python:3.12-slim + ca-certificates + pytest, verifier = pytest, no LLM judge). Each reference solution passes the verifier under Harbor's oracle agent (reward 1.0 x4) and the verifier gives 0 on the untouched environment. Run with `bench/run_sanity.sh`, identical agent config to the TB4 runs.",
        "Terminal-Bench 2.0 section (`bench/tasks_tb2.txt`, `bench/run_tb2.sh`): task images checked for size (42-468 MB) and for TLS to api.portkey.ai with the injected CA bundle (Portkey 401/403 = TLS ok) before running. An earlier plan to run a second TB4 batch (freecad-*, roy-polymorph-cn, vllm-deepseek-streaming) was stopped partway and replaced by this section; those trials (`bench/jobs_tb4b/`, git-ignored) are excluded from every number here.",
        "TB 2.0 agent cap: a first TB 2.0 pass used the TB4 multiplier 0.125, which cut TB 2.0 agents (task timeouts 600-7200 s) to about 2 minutes. It was discarded (kept in `bench/jobs_tb2_cap112/`, git-ignored) and the section was rerun for both harnesses with a 3600 s agent cap per task (`AGENT_CAP_SEC=3600` in `bench/run_tasks.sh`). Only the rerun is counted.",
        "Excluded runs that still cost real money (about $2.4 for the discarded 112 s-cap TB 2.0 pass and about $4.4 for the stopped TB4 batch 2 pass, mostly Freehand), so extra real spend beyond the counted total is roughly $7. In the stopped TB4 batch 2 pass, gohand's first trial (`freecad-platform-drawing`) died on a persistent upstream Portkey HTTP 500 after the 5-attempt retry budget; Python Freehand's retry loop is the same, so this was provider-side, not a port bug; that pass was abandoned before it could be rerun.",
        "GLM-5 has no published number in the Freehand paper, so there is no reference score to compare against.",
        "One trial per task: model sampling variance means the two harnesses can differ in pass/fail even if behaviourally identical; the equivalence evidence is `make parity`, not these outcomes.",
        "Agent timeout is 0.125x the task timeout (1 h cap) and verifier timeout is 3x; both identical for the two harnesses.",
        "Cost uses a Bedrock list price taken from third-party trackers, while the model was actually served via Portkey; the dollar figures are a standardised estimate, not an invoice.",
    ]:
        w(f"- {l}")
    outp.parent.mkdir(parents=True, exist_ok=True)
    outp.write_text("\n".join(L) + "\n")
    print(f"wrote {outp}")


if __name__ == "__main__":
    main()
