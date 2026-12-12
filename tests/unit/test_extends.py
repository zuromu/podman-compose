# SPDX-License-Identifier: GPL-2.0
from __future__ import annotations

import argparse
import os
import tempfile
import unittest

import yaml

from podman_compose import PodmanCompose


class TestChainedExtends(unittest.TestCase):
    def test_chained_extends_merges_instead_of_crashing(self) -> None:
        compose = {
            "services": {
                "a": {"image": "asdf", "environment": {"BASE": "1"}},
                "b": {"extends": "a", "image": "gggg"},
                "c": {"extends": "b", "image": "ccc"},
            }
        }
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "compose.yaml")
            with open(path, "w", encoding="utf-8") as f:
                yaml.safe_dump(compose, f)

            podman_compose = PodmanCompose()
            podman_compose.global_args = argparse.Namespace()
            podman_compose.global_args.file = [path]
            podman_compose.global_args.project_name = None
            podman_compose.global_args.env_file = None
            podman_compose.global_args.profile = []
            podman_compose.global_args.in_pod = "1"
            podman_compose.global_args.pod_args = None
            podman_compose.global_args.no_normalize = True

            podman_compose._parse_compose_file()  # pylint: disable=protected-access

        self.assertEqual(podman_compose.services["a"]["image"], "asdf")
        self.assertEqual(podman_compose.services["b"]["image"], "gggg")
        self.assertEqual(podman_compose.services["c"]["image"], "ccc")
        self.assertEqual(podman_compose.services["c"]["environment"], {"BASE": "1"})
