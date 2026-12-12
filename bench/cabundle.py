"""CA-bundle injection shared by both harnesses (identical for Python Freehand and gohand).

Some task images (bun-sourcemap-leak) ship no usable CA bundle, so HTTPS to the model endpoint fails inside the
container. Both agent classes upload certifi's public cacert.pem (no secrets) to CA_PATH in setup() and the
run script passes SSL_CERT_FILE/REQUESTS_CA_BUNDLE/CURL_CA_BUNDLE=CA_PATH via --ae. Python's ssl and Go's
crypto/x509 both honour SSL_CERT_FILE. Applied to every task, same for both harnesses.

Python side:  -a adapter:FreehandCAAgent   (upstream FreehandAgent + this mixin, otherwise unchanged)
Go side:      -a adapter:GoHandAgent     (also uses this mixin)
"""

from __future__ import annotations

from pathlib import Path

import certifi
from freehand.integrations.harbor import FreehandAgent

CA_PATH = "/tmp/gohand-cacert.pem"


class CABundleMixin:
    async def _upload_ca(self, environment) -> None:
        await environment.upload_file(Path(certifi.where()), CA_PATH)
        await environment.exec(f"chmod 644 {CA_PATH}")

    async def setup(self, environment) -> None:
        await super().setup(environment)
        await self._upload_ca(environment)


class FreehandCAAgent(CABundleMixin, FreehandAgent):
    pass
