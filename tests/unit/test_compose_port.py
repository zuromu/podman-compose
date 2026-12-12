import contextlib
import io
import json
import unittest
from argparse import Namespace
from typing import Any
from unittest import mock

from podman_compose import PodmanCompose
from podman_compose import compose_port


class TestComposePort(unittest.IsolatedAsyncioTestCase):
    def make_compose(self, ports: dict[str, Any]) -> PodmanCompose:
        compose = PodmanCompose()
        compose.all_services = {"web"}
        compose.container_names_by_service = {"web": ["project_web_1"]}
        compose.podman = mock.Mock()
        compose.podman.output = mock.AsyncMock(
            return_value=json.dumps([
                {"NetworkSettings": {"Ports": ports}},
            ]).encode("utf-8")
        )
        return compose

    async def test_prints_host_ip_and_port(self) -> None:
        compose = self.make_compose({
            "8080/tcp": [{"HostIp": "0.0.0.0", "HostPort": "8080"}],
        })
        args = Namespace(service="web", private_port=8080, protocol="tcp", index=1)

        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            await compose_port(compose, args)

        self.assertEqual(stdout.getvalue(), "0.0.0.0:8080\n")

    async def test_prints_ipv6_host_ip_in_brackets(self) -> None:
        compose = self.make_compose({
            "8080/tcp": [{"HostIp": "::", "HostPort": "8080"}],
        })
        args = Namespace(service="web", private_port=8080, protocol="tcp", index=1)

        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            await compose_port(compose, args)

        self.assertEqual(stdout.getvalue(), "[::]:8080\n")
