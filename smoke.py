"""Offline checks using isolated history. No media or player required."""
import os, runpy, tempfile
from pathlib import Path
from unittest.mock import patch

with tempfile.TemporaryDirectory(prefix="ani test ") as tmp:
    os.environ["ANI_CLI_HIST_DIR"] = tmp
    os.environ["TERM"] = "xterm-256color"
    history = Path(tmp) / "ani-hsts"
    history.write_bytes(b"1\tal:19\tMonster\n")
    app = runpy.run_path(str(Path(__file__).with_name("ani.py")))
    assert app["history"]()[19] == ("Monster", "1")
    assert app["corner"](12, 7, 15, 3)
    flags = app["playback"](19, "1")
    Path(flags["ANI_BOOKMARK"]).write_text("134.5")
    assert "--start=134.500000" in app["playback"](19, "1")["ANI_CLI_PLAYER_FLAGS"]
    if os.name == "nt":
        with patch("msvcrt.getwch", side_effect=["\xe0","P","\xe0","H","s"]):
            assert [app["key"]() for _ in range(3)] == ["j","k","s"]
    assert app["remove_show"](19, ("Monster","1"))
    assert not app["history"]()
    assert not Path(flags["ANI_BOOKMARK"]).exists()
    print("OK: artwork, history, resume, removal and platform input checks")
