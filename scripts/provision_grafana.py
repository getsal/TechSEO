#!/usr/bin/env python3
from __future__ import annotations

import argparse
import base64
import json
import os
import sys
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


DEFAULT_DASHBOARD = Path("grafana/techseo-dashboard.json")
DEFAULT_DATASOURCE_UID = "techseo-json-api"
DEFAULT_DATASOURCE_NAME = "TechSEO JSON API"


def main() -> None:
    parser = argparse.ArgumentParser(description="Provision Grafana JSON API datasource and TechSEO dashboard.")
    parser.add_argument("--grafana-url", default=os.getenv("GRAFANA_URL", "http://127.0.0.1:3000"))
    parser.add_argument("--api-url", default=os.getenv("TECHSEO_API_URL", "http://127.0.0.1:8010"))
    parser.add_argument("--username", default=os.getenv("GRAFANA_USERNAME", "admin"))
    parser.add_argument("--password", default=os.getenv("GRAFANA_PASSWORD", "admin"))
    parser.add_argument("--datasource-name", default=DEFAULT_DATASOURCE_NAME)
    parser.add_argument("--datasource-uid", default=DEFAULT_DATASOURCE_UID)
    parser.add_argument("--dashboard", default=str(DEFAULT_DASHBOARD))
    parser.add_argument("--folder-id", type=int, default=0)
    args = parser.parse_args()

    client = GrafanaClient(args.grafana_url, args.username, args.password)
    print(f"Checking Grafana at {args.grafana_url} ...")
    client.get("/api/health")

    print(f"Creating/updating datasource {args.datasource_name} -> {args.api_url} ...")
    ensure_json_api_datasource(client, args.datasource_name, args.datasource_uid, args.api_url)

    print(f"Importing dashboard {args.dashboard} ...")
    dashboard_uid, dashboard_slug = import_dashboard(client, Path(args.dashboard), args.datasource_uid, args.folder_id)

    print("Done.")
    print(f"Open Grafana: {args.grafana_url}/d/{dashboard_uid}/{dashboard_slug}")


class GrafanaClient:
    def __init__(self, base_url: str, username: str, password: str) -> None:
        self.base_url = base_url.rstrip("/")
        token = base64.b64encode(f"{username}:{password}".encode("utf-8")).decode("ascii")
        self.headers = {
            "Authorization": f"Basic {token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    def get(self, path: str) -> Any:
        return self.request("GET", path)

    def get_optional(self, path: str) -> Any:
        try:
            return self.request("GET", path)
        except NotFound:
            return None

    def post(self, path: str, payload: dict[str, Any]) -> Any:
        return self.request("POST", path, payload)

    def put(self, path: str, payload: dict[str, Any]) -> Any:
        return self.request("PUT", path, payload)

    def request(self, method: str, path: str, payload: dict[str, Any] | None = None) -> Any:
        data = None if payload is None else json.dumps(payload).encode("utf-8")
        request = Request(f"{self.base_url}{path}", data=data, headers=self.headers, method=method)
        try:
            with urlopen(request, timeout=20) as response:
                body = response.read().decode("utf-8")
                return json.loads(body) if body else {}
        except HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            if exc.code == 404:
                raise NotFound(detail) from exc
            raise SystemExit(f"Grafana API {method} {path} failed: HTTP {exc.code}: {detail}") from exc
        except URLError as exc:
            raise SystemExit(f"Cannot reach Grafana at {self.base_url}: {exc}") from exc


def ensure_json_api_datasource(client: GrafanaClient, name: str, uid: str, api_url: str) -> None:
    datasource = {
        "name": name,
        "uid": uid,
        "type": "marcusolsson-json-datasource",
        "access": "proxy",
        "url": api_url.rstrip("/"),
        "isDefault": False,
        "jsonData": {},
        "secureJsonData": {},
    }
    existing = client.get_optional(f"/api/datasources/uid/{uid}")
    if existing and existing.get("id"):
        client.put(f"/api/datasources/uid/{uid}", datasource)
    else:
        client.post("/api/datasources", datasource)


class NotFound(Exception):
    pass


def import_dashboard(client: GrafanaClient, dashboard_path: Path, datasource_uid: str, folder_id: int) -> tuple[str, str]:
    dashboard = json.loads(dashboard_path.read_text(encoding="utf-8"))
    dashboard.pop("__inputs", None)
    dashboard.pop("__requires", None)
    dashboard.pop("__elements", None)
    dashboard["id"] = None
    dashboard["version"] = 0
    replace_datasource_placeholders(dashboard, datasource_uid)
    result = client.post(
        "/api/dashboards/db",
        {
            "dashboard": dashboard,
            "folderId": folder_id,
            "overwrite": True,
            "message": "Provision TechSEO Intelligence Hub dashboard",
        },
    )
    uid = result.get("uid") or dashboard.get("uid")
    slug = result.get("slug") or str(dashboard.get("title", "dashboard")).lower().replace(" ", "-")
    return uid, slug


def replace_datasource_placeholders(value: Any, datasource_uid: str) -> Any:
    if isinstance(value, dict):
        for key, item in value.items():
            if key == "uid" and item == "${DS_TECHSEO_JSON_API}":
                value[key] = datasource_uid
            else:
                replace_datasource_placeholders(item, datasource_uid)
    elif isinstance(value, list):
        for item in value:
            replace_datasource_placeholders(item, datasource_uid)
    return value


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(130)
