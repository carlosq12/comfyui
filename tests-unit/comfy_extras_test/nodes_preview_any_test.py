import sys
from unittest.mock import MagicMock

mock_nodes = MagicMock()
mock_nodes.MAX_RESOLUTION = 16384
mock_server = MagicMock()

# Stub only `nodes` and `server`, and put back only those two keys.
#
# `patch.dict("sys.modules", ...)` restores the mapping to its exact state on
# entry, which also *evicts* every module the import below pulled in for the
# first time. A later import of one of those in the same process then
# re-initialises an already-loaded C extension: numpy raises "cannot load
# module more than once per process" and torch re-registers
# `torch._inductor.test_operators`, either of which aborts the whole pytest
# run rather than failing one test. That made the order these files are
# collected in load-bearing.
_stubbed = {"nodes": mock_nodes, "server": mock_server}
_original_modules = {name: sys.modules.get(name) for name in _stubbed}
sys.modules.update(_stubbed)
try:
    from comfy_extras.nodes_preview_any import PreviewAny
finally:
    for _name, _original in _original_modules.items():
        if _original is None:
            sys.modules.pop(_name, None)
        else:
            sys.modules[_name] = _original


class TestPreviewAnyMain:
    @staticmethod
    def _exec(source) -> dict:
        return PreviewAny().main(source)

    def test_dict_keeps_non_ascii(self):
        result = self._exec({"greeting": "你好"})
        assert "你好" in result["ui"]["text"][0]
        assert "\\u" not in result["ui"]["text"][0]
        assert result["result"][0] == result["ui"]["text"][0]

    def test_list_keeps_non_ascii(self):
        result = self._exec(["你好", "こんにちは"])
        assert "こんにちは" in result["result"][0]
        assert "\\u" not in result["result"][0]

    def test_string_passthrough(self):
        result = self._exec("你好")
        assert result["ui"]["text"][0] == "你好"
        assert result["result"][0] == "你好"
