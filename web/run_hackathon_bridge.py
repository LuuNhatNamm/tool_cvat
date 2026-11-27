"""Run the optional loopback SAM 3 backend for the public Traffic Label web app."""

import os
import secrets

import uvicorn


if __name__ == "__main__":
    token = secrets.token_urlsafe(24)
    os.environ["TRAFFIC_LABEL_BRIDGE_TOKEN"] = token
    print("Traffic Label SAM 3 · http://127.0.0.1:8766", flush=True)
    print(f"Ma ket noi web: {token}", flush=True)
    print("Giu cua so nay mo khi tao mask. Dong cua so de ngat ket noi.", flush=True)
    uvicorn.run("web.server:app", host="127.0.0.1", port=8766, access_log=False)
