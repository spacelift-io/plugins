"""Tests for PluginGenerator binary handling."""

from pathlib import Path
from typing import Dict, List

import pytest

from spaceforge.cls import Binary
from spaceforge.generator import PluginGenerator
from spaceforge.plugin import SpaceforgePlugin


class TestPluginGeneratorBinaries:
    """Test binary extraction and installation command generation."""

    def test_should_extract_binaries_when_defined(self) -> None:
        """Should extract and return binary list when plugin defines them."""

        # Arrange
        class BinaryPlugin(SpaceforgePlugin):
            __binaries__ = [
                Binary(
                    name="test-cli",
                    download_urls={
                        "amd64": "https://example.com/test-cli-amd64",
                        "arm64": "https://example.com/test-cli-arm64",
                    },
                )
            ]

        generator = PluginGenerator()
        generator.plugin_class = BinaryPlugin

        # Act
        binaries = generator.get_plugin_binaries()

        # Assert
        assert binaries is not None
        assert len(binaries) == 1
        assert binaries[0].name == "test-cli"
        assert "amd64" in binaries[0].download_urls
        assert "arm64" in binaries[0].download_urls

    def test_should_return_none_when_no_binaries_defined(self) -> None:
        """Should return None when plugin has no binaries."""

        # Arrange
        class NoBinariesPlugin(SpaceforgePlugin):
            pass

        generator = PluginGenerator()
        generator.plugin_class = NoBinariesPlugin

        # Act
        binaries = generator.get_plugin_binaries()

        # Assert
        assert binaries is None

    def test_should_generate_binary_install_command_for_multi_arch(self) -> None:
        """Should generate installation commands for multiple architectures."""

        # Arrange
        class MultiArchPlugin(SpaceforgePlugin):
            __binaries__ = [
                Binary(
                    name="multi-cli",
                    download_urls={
                        "amd64": "https://example.com/multi-cli-amd64",
                        "arm64": "https://example.com/multi-cli-arm64",
                    },
                )
            ]

        generator = PluginGenerator()
        generator.plugin_class = MultiArchPlugin
        generator.plugin_working_directory = "/mnt/workspace/plugins/multiarch"
        generator.config = {
            "setup_virtual_env": "cd /mnt/workspace/plugins/multiarch && python -m venv ./venv && source venv/bin/activate && pip install spaceforge",
            "plugin_mounted_path": "/mnt/workspace/plugins/multiarch/plugin.py",
        }

        hooks: Dict[str, List[str]] = {"before_init": []}
        mounted_files: List = []

        # Act
        generator._generate_binary_install_command(hooks, mounted_files)

        # Assert
        # Should have added a script execution to hooks
        assert len(hooks["before_init"]) == 1
        command = hooks["before_init"][0]

        # Should have added a mounted file with script content
        assert len(mounted_files) == 1
        script_content = mounted_files[0].content

        # Check that hook command runs the script
        assert "chmod +x" in command
        assert "binary_install_multi-cli.sh" in command

        # Check script content contains binary installation logic
        assert "multi-cli" in script_content
        assert "https://example.com/multi-cli-amd64" in script_content
        assert "https://example.com/multi-cli-arm64" in script_content

    def test_should_not_add_commands_when_no_binaries(self) -> None:
        """Should not add installation commands when plugin has no binaries."""

        # Arrange
        class NoBinariesPlugin(SpaceforgePlugin):
            pass

        generator = PluginGenerator()
        generator.plugin_class = NoBinariesPlugin
        generator.plugin_working_directory = "/mnt/workspace/plugins/nobinaries"
        generator.config = {
            "setup_virtual_env": "cd /mnt/workspace/plugins/nobinaries && python -m venv ./venv && source venv/bin/activate && pip install spaceforge",
            "plugin_mounted_path": "/mnt/workspace/plugins/nobinaries/plugin.py",
        }

        hooks: Dict[str, List[str]] = {"before_init": []}
        mounted_files: List = []

        # Act
        generator._generate_binary_install_command(hooks, mounted_files)

        # Assert
        # No binaries should mean no new commands or files added
        assert len(hooks["before_init"]) == 0
        assert len(mounted_files) == 0

    def test_should_raise_error_when_binary_has_no_download_urls(self) -> None:
        """Should raise ValueError when binary has empty download URLs."""

        # Arrange
        class InvalidBinaryPlugin(SpaceforgePlugin):
            __binaries__ = [Binary(name="invalid", download_urls={})]

        generator = PluginGenerator()
        generator.plugin_class = InvalidBinaryPlugin
        generator.plugin_working_directory = "/mnt/workspace/plugins/invalidbinary"
        generator.config = {
            "setup_virtual_env": "cd /mnt/workspace/plugins/invalidbinary && python -m venv ./venv && source venv/bin/activate && pip install spaceforge",
            "plugin_mounted_path": "/mnt/workspace/plugins/invalidbinary/plugin.py",
        }

        hooks: Dict[str, List[str]] = {"before_init": []}
        mounted_files: List = []

        # Act & Assert
        with pytest.raises(ValueError, match="must have at least one download URL"):
            generator._generate_binary_install_command(hooks, mounted_files)

    def test_should_handle_single_architecture_binary(self) -> None:
        """Should generate appropriate commands for single architecture binary."""

        # Arrange
        class SingleArchPlugin(SpaceforgePlugin):
            __binaries__ = [
                Binary(
                    name="single-arch",
                    download_urls={"amd64": "https://example.com/binary-amd64"},
                )
            ]

        generator = PluginGenerator()
        generator.plugin_class = SingleArchPlugin
        generator.plugin_working_directory = "/mnt/workspace/plugins/singlearch"
        generator.config = {
            "setup_virtual_env": "cd /mnt/workspace/plugins/singlearch && python -m venv ./venv && source venv/bin/activate && pip install spaceforge",
            "plugin_mounted_path": "/mnt/workspace/plugins/singlearch/plugin.py",
        }

        hooks: Dict[str, List[str]] = {"before_init": []}
        mounted_files: List = []

        # Act
        generator._generate_binary_install_command(hooks, mounted_files)

        # Assert
        # Should have added a script execution to hooks
        assert len(hooks["before_init"]) == 1
        command = hooks["before_init"][0]

        # Should have added a mounted file with script content
        assert len(mounted_files) == 1
        script_content = mounted_files[0].content

        # Check that hook command runs the script
        assert "chmod +x" in command
        assert "binary_install_single-arch.sh" in command

        # Check script content contains the binary URL
        assert "https://example.com/binary-amd64" in script_content


GOOD_SHA = "a" * 64
OTHER_SHA = "B" * 64


def _render_install_script(binary: Binary) -> str:
    class ChecksumPlugin(SpaceforgePlugin):
        __binaries__ = [binary]

    generator = PluginGenerator()
    generator.plugin_class = ChecksumPlugin
    generator.plugin_working_directory = "/mnt/workspace/plugins/checksum"
    generator.config = {
        "setup_virtual_env": "true",
        "plugin_mounted_path": "/mnt/workspace/plugins/checksum/plugin.py",
    }
    hooks: Dict[str, List[str]] = {"before_init": []}
    mounted_files: List = []
    generator._generate_binary_install_command(hooks, mounted_files)
    return str(mounted_files[0].content)


class TestBinaryChecksums:
    """Test SHA-256 verification of downloaded binaries."""

    def test_should_embed_expected_checksum_per_architecture(self) -> None:
        script = _render_install_script(
            Binary(
                name="tool",
                download_urls={
                    "amd64": "https://example.com/tool-amd64.tar.gz",
                    "arm64": "https://example.com/tool-arm64.tar.gz",
                },
                checksums={"amd64": GOOD_SHA, "arm64": OTHER_SHA},
            )
        )

        assert f'EXPECTED_SHA256="{GOOD_SHA}"' in script
        # Checksums are normalised to lower case so they compare with sha256sum output
        assert f'EXPECTED_SHA256="{OTHER_SHA.lower()}"' in script
        assert 'verify_checksum "$ARCHIVE"' in script

    def test_should_verify_raw_binary_before_moving_it_into_place(self) -> None:
        script = _render_install_script(
            Binary(
                name="tool",
                download_urls={"amd64": "https://example.com/tool-amd64"},
                checksums={"amd64": GOOD_SHA},
            )
        )

        assert script.index('verify_checksum "') < script.index(
            'mv "/mnt/workspace/plugins/plugin_binaries/tool.download"'
        )

    def test_should_leave_checksum_empty_when_not_configured(self) -> None:
        script = _render_install_script(
            Binary(name="tool", download_urls={"amd64": "https://example.com/tool"})
        )

        assert 'EXPECTED_SHA256=""' in script

    def test_should_reject_checksum_for_architecture_without_url(self) -> None:
        with pytest.raises(ValueError, match="no download URL"):
            Binary(
                name="tool",
                download_urls={"amd64": "https://example.com/tool"},
                checksums={"arm64": GOOD_SHA},
            )

    def test_should_reject_malformed_checksum(self) -> None:
        with pytest.raises(ValueError, match="64 character hex"):
            Binary(
                name="tool",
                download_urls={"amd64": "https://example.com/tool"},
                checksums={"amd64": "not-a-sha"},
            )

    @pytest.mark.parametrize("matching", [True, False])
    def test_generated_script_accepts_match_and_rejects_mismatch(
        self, tmp_path: Path, matching: bool
    ) -> None:
        """Run the verify_checksum shell function against a real file."""
        import hashlib
        import re
        import subprocess

        payload = tmp_path / "payload"
        payload.write_bytes(b"hello")
        digest = hashlib.sha256(b"hello").hexdigest() if matching else "0" * 64

        script = _render_install_script(
            Binary(
                name="tool",
                download_urls={"amd64": "https://example.com/tool"},
                checksums={"amd64": digest},
            )
        )
        func = re.search(r"verify_checksum\(\) \{.*?\n\}\n", script, re.S)
        assert func is not None

        result = subprocess.run(
            [
                "sh",
                "-c",
                f'URL=u\nEXPECTED_SHA256="{digest}"\n{func.group(0)}\nverify_checksum "{payload}"',
            ],
            capture_output=True,
            text=True,
        )

        assert (result.returncode == 0) is matching
        if not matching:
            assert "checksum mismatch" in result.stdout
