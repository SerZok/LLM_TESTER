"""Opt-in real compiler checks. Set DCMF_DOCKER_CONFIG to a YAML profile."""

import os
import subprocess
import pytest
from dcmf.config import load_config
from dcmf.sandbox import CppSandbox


@pytest.mark.skipif(
    "DCMF_DOCKER_CONFIG" not in os.environ, reason="requires Docker profile"
)
def test_real_sandbox():
    cfg = load_config(os.environ["DCMF_DOCKER_CONFIG"]).sandbox
    cfg.run_timeout_seconds = 0.25
    with CppSandbox(cfg) as box:
        assert (
            subprocess.check_output(
                ["docker", "inspect", "-f", "{{.HostConfig.NetworkMode}}", box.name],
                text=True,
            ).strip()
            == "none"
        )
        limits = box.info["compiler_and_limits"]
        assert str(int(cfg.memory_limit[:-1]) * 1024**2) in limits
        assert box.compile_and_run("int main( {", "").status == "compilation_error"
        assert (
            box.compile_and_run("int main(){return 2;}", "").status == "runtime_error"
        )
        assert box.compile_and_run("int main(){for(;;){}}", "").status == "timeout"
        source = "#include <iostream>\nint main(){int x;std::cin>>x;std::cout<<x+1;}"
        assert box.compile_and_run(source, "5").stdout == "6"
        assert box.compile_and_run(source, "7").stdout == "8"
        assert len(box.compiled) == 4
