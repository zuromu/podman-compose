# SPDX-License-Identifier: GPL-2.0

import os
import subprocess
import tempfile
import unittest
from typing import Any

from podman_compose import ExistingContainer
from podman_compose import PodmanCompose
from podman_compose import compose_up
from podman_compose import podman_compose

COMPOSE_YAML = """\
services:
  main-service:
    image: busybox
    networks:
      - br
    depends_on:
      - mdns-repeater
  mdns-repeater:
    image: busybox
    network_mode: host

networks:
  br:
    driver_opts:
      com.docker.network.bridge.name: pd-br-service
"""


class FakePodman:
    def __init__(self, existing_containers: dict[str, ExistingContainer]) -> None:
        self.existing = existing_containers
        self.events: list[tuple[str, Any]] = []
        self.created_networks: set[str] = set()

    async def output(self, podman_args: list[str], cmd: str = "", cmd_args: Any = None) -> bytes:
        cmd_args = cmd_args or []
        if cmd == "network" and cmd_args[:1] == ["exists"]:
            if cmd_args[1] in self.created_networks:
                return b""
            raise subprocess.CalledProcessError(1, "podman network exists")
        if cmd == "network" and cmd_args[:1] == ["create"]:
            self.created_networks.add(cmd_args[-1])
            self.events.append(("network-create", cmd_args[-1]))
            return b""
        return b""

    async def run(
        self,
        podman_args: list[str],
        cmd: str = "",
        cmd_args: Any = None,
        **kwargs: Any,
    ) -> int:
        self.events.append((cmd, tuple(cmd_args or [])))
        return 0

    async def existing_containers(self, project_name: str) -> dict[str, ExistingContainer]:
        return self.existing


class TestComposeUpNetworks(unittest.IsolatedAsyncioTestCase):
    async def test_network_of_existing_service_is_created_before_dependency_starts(self) -> None:
        """A dependency must not start before a network declared by another service exists.

        The network is normally created while building the arguments of the container that
        uses it, which does not happen when that container already exists and its creation is
        skipped. Here main-service exists already, while its dependency mdns-repeater (host
        network) is started and needs the bridge that main-service's network creates.
        """
        compose = PodmanCompose()
        compose.commands = podman_compose.commands
        with tempfile.TemporaryDirectory() as tmp_dir:
            compose_file = os.path.join(tmp_dir, "compose.yaml")
            with open(compose_file, "w", encoding="utf-8") as f:
                f.write(COMPOSE_YAML)
            args = compose._parse_args([
                "-p",
                "test_up_networks",
                "-f",
                compose_file,
                "up",
                "--detach",
                "--no-build",
            ])
            compose.global_args = args
            compose._parse_compose_file()

        main_container = compose.container_names_by_service["main-service"][0]
        fake_podman = FakePodman({
            main_container: ExistingContainer(
                name=main_container,
                id="id",
                service_name="main-service",
                config_hash=compose.config_hash(compose.services["main-service"]),
                image_id="",
                exited=False,
                state="running",
                status="Up",
            )
        })
        compose.podman = fake_podman  # type: ignore[assignment]

        await compose_up(compose, args)

        self.assertIn(("network-create", "test_up_networks_br"), fake_podman.events)
        network_create_index = fake_podman.events.index(("network-create", "test_up_networks_br"))
        start_indexes = [i for i, (event, _) in enumerate(fake_podman.events) if event == "start"]
        self.assertTrue(start_indexes)
        self.assertLess(network_create_index, min(start_indexes))
