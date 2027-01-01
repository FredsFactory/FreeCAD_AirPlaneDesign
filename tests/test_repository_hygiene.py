"""Repository hygiene (roadmap 7.11): no secret file is tracked, and the editor commands name an environment
variable, never a literal proxy. (The value found in the history is not repeated here.)"""
import pathlib
import re
import subprocess

ROOT = pathlib.Path(__file__).resolve().parent.parent


def _git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)


def _tracked():
    done = _git("ls-files")
    return done.stdout.splitlines() if done.returncode == 0 else None


def test_no_environment_or_key_file_is_tracked():
    files = _tracked()
    if files is None:
        return  # not a git checkout (an installed copy)
    bad = [f for f in files if re.search(r"(^|/)\.env(\.|$)|\.pem$|\.key$|id_rsa", f)]
    assert not bad, bad


def test_the_local_environment_file_is_ignored():
    if _tracked() is None:
        return
    assert _git("check-ignore", "freecad/AirPlaneDesign/.env.local").stdout.strip()


def test_editor_commands_use_the_environment_not_a_literal_proxy():
    for path in (ROOT / ".vscode").glob("*.json"):
        for line in path.read_text().splitlines():
            if "http.proxy" in line or "https_proxy" in line.lower():
                assert re.search(r"\$\{?[A-Z_]+\}?|--unset", line), "%s has a literal proxy: %s" % (path.name, line.strip()[:80])
