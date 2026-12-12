"""Harbor adapter for gohand, the Go port of Freehand's runtime.

    harbor run -p <task> -a adapter:GoHandAgent -m zai.glm-5 --ak provider=openai-chat ...

Same host-side contract as freehand.integrations.harbor:FreehandAgent (config.json, task.md, prompt.md, session
layout, root probing, meta.json polling, log download, same --ak kwargs), but the in-container runtime is the static
linux/amd64 binary bin/gohand-linux-amd64 (`make build`): no python3 bootstrap, nothing but the binary is uploaded.
FreehandAgent is subclassed so config building and context population stay identical to the Python harness.
"""

from __future__ import annotations

import asyncio
import json
import shlex
import shutil
import tempfile
import time
from pathlib import Path

from harbor.environments.base import BaseEnvironment
from harbor.models.agent.context import AgentContext

from cabundle import CABundleMixin, FreehandCAAgent  # noqa: F401
from freehand.integrations import harbor as upstream
from freehand.integrations.harbor import ENV_NOTE, PROMPT, FreehandAgent

BINARY = Path(__file__).resolve().parents[1] / "bin" / "gohand-linux-amd64"


class GoHandAgent(CABundleMixin, FreehandAgent):
    @staticmethod
    def name() -> str:
        return "gohand"

    def version(self) -> str | None:
        return "go-" + upstream.freehand.__version__

    async def setup(self, environment: BaseEnvironment) -> None:
        u = await environment.exec("id -un 2>/dev/null || id -u")
        self._user = (u.stdout or "").strip() or "an unknown user"
        await self._pick_root(environment)
        q = shlex.quote(self.root)
        r = await environment.exec(f"mkdir -p {q}/src {q}/log {q}/.state")
        if r.return_code != 0:
            raise RuntimeError(f"gohand setup failed: {(r.stdout or '')[-400:]} {(r.stderr or '')[-400:]}")
        await self._upload_ca(environment)
        self.logger.info("gohand: container user %s, root %s", self._user, self.root)

    async def run(self, instruction: str, environment: BaseEnvironment, context: AgentContext) -> None:
        if not BINARY.is_file():
            raise RuntimeError(f"{BINARY} is missing: run `make build` first")
        self._context = context
        self._t0 = time.time()
        cfg = self._config()
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            (tmp / "config.json").write_text(json.dumps(cfg, indent=1) + "\n", encoding="utf-8")
            (tmp / "task.md").write_text(ENV_NOTE.format(user=self._user) + instruction.strip() + "\n", encoding="utf-8")
            shutil.copy2(PROMPT, tmp / "prompt.md")
            shutil.copy2(BINARY, tmp / "gohand")
            for f in ("config.json", "task.md", "prompt.md"):
                (tmp / f).chmod(0o644)
            (tmp / "gohand").chmod(0o755)
            stage = f"{self.root}.stage"
            await environment.exec(f"rm -rf {shlex.quote(stage)} && mkdir -p {shlex.quote(stage)}")
            for f in ("gohand", "prompt.md", "config.json", "task.md"):
                await environment.upload_file(tmp / f, f"{stage}/{f}")
        q = shlex.quote(self.root)
        st = shlex.quote(f"{self.root}.stage")
        install = (
            f"set -ex; cd {q}; mkdir -p src log .state; "
            f"cp {st}/gohand src/gohand; cp {st}/prompt.md {st}/config.json {st}/task.md .; "
            f"rm -rf {st} 2>/dev/null || true; chmod +x src/gohand; chmod -R u+rwX ."
        )
        r = await environment.exec(f"sh -c {shlex.quote(install)} 2>&1")
        if r.return_code != 0:
            raise RuntimeError(f"gohand: could not install the binary into {self.root} "
                               f"(agent user {self._user}, exit {r.return_code}): "
                               f"{((r.stdout or '') + (r.stderr or ''))[-900:]}")
        self.logger.info("gohand: model=%s effort=%s api=%s", cfg["model"], cfg["reasoning_effort"], cfg["api_base"])

        poller = asyncio.create_task(self._poll_meta(environment))
        try:
            cmd = f"cd {q} && mkdir -p log .state && exec src/gohand 2>> log/stderr.log"
            r = await environment.exec(f"bash -c {shlex.quote(cmd)}", cwd=self.root,
                                       env={"FREEHAND_SESSION": self.root})
            self.logger.info("gohand: exited %s", r.return_code)
        finally:
            poller.cancel()
            try:
                await poller
            except (asyncio.CancelledError, Exception):  # noqa: BLE001
                pass
            try:
                await self._refresh(environment)
                if self._context is not None:
                    self._context.metadata = {**(self._context.metadata or {}), "harness": "gohand"}
                await environment.download_dir(self.root, self.logs_dir / "harness")
            except Exception:  # noqa: BLE001
                self.logger.warning("gohand: could not download the harness dir", exc_info=True)
