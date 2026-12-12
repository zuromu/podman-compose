# SPDX-License-Identifier: GPL-2.0
from __future__ import annotations

import argparse
import os
import tempfile
import unittest

from podman_compose import PodmanCompose


class TestExtends(unittest.TestCase):
    def _parse_compose(self, yaml_content: str) -> PodmanCompose:
        with tempfile.TemporaryDirectory() as tmp_dir:
            compose_file = os.path.join(tmp_dir, "docker-compose.yaml")
            with open(compose_file, "w", encoding="utf-8") as f:
                f.write(yaml_content)
            podman_compose = PodmanCompose()
            podman_compose.global_args = argparse.Namespace(
                file=[compose_file],
                project_name="test_proj",
                env_file=None,
                profile=[],
                in_pod="false",
                pod_args=None,
                no_normalize=False,
            )
            podman_compose._parse_compose_file()  # pylint: disable=protected-access
            return podman_compose

    def test_chained_extends(self) -> None:
        podman_compose = self._parse_compose(
            """
services:
  base:
    image: base_image
  middle:
    extends: base
    image: middle_image
  final:
    extends: middle
    image: final_image
"""
        )

        services = podman_compose.services
        self.assertEqual(services["base"]["image"], "base_image")
        self.assertEqual(services["middle"]["image"], "middle_image")
        self.assertEqual(services["final"]["image"], "final_image")

        # Dependency fields are derived from the resolved configuration. They must
        # not be inherited through extends (extends is not a runtime dependency).
        for name in ("base", "middle", "final"):
            self.assertEqual(
                {dep.name for dep in services[name].get("_deps", set())},
                set(),
                msg=f"unexpected dependencies on {name}",
            )
            self.assertEqual(
                {dep.name for dep in services[name].get("_dependents", set())},
                set(),
                msg=f"unexpected dependents on {name}",
            )


if __name__ == "__main__":
    unittest.main()
