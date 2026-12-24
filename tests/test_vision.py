import pytest
from conftest import native_ok

for _m in ("numpy", "PIL.Image"):
    _ok, _why = native_ok(_m)
    if not _ok:
        pytest.skip(_why, allow_module_level=True)

import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

from vehicleiq.errors import ModelUnavailableError
from vehicleiq.vision.onnx_yolo import OnnxYoloDetector, decode_yolov8, letterbox

pytestmark = pytest.mark.vision


def _out(rows, nc=3):
    a = np.zeros((len(rows), 4 + nc), np.float32)
    for i, (cx, cy, w, h, c, s) in enumerate(rows):
        a[i, :4] = (cx, cy, w, h); a[i, 4 + c] = s
    return a.T[None]


def test_letterbox_and_decode_roundtrip():
    lb, r, pad = letterbox(Image.new("RGB", (960, 480)), 640)
    assert lb.size == (640, 640) and r == pytest.approx(640 / 960) and pad == (0, 160)   # regression: 480x960 scales to 320x640 => pad 160
    x1, y1, x2, y2 = [v * r for v in (100, 100, 300, 200)]
    cx, cy = (x1 + x2) / 2 + pad[0], (y1 + y2) / 2 + pad[1]
    out = _out([(cx, cy, x2 - x1, y2 - y1, 1, .9), (cx + 2, cy, x2 - x1, y2 - y1, 1, .8), (50, 50, 20, 20, 2, .1)])
    d = decode_yolov8(out, ["a", "car", "c"], .35, .5, r, pad, (960, 480), "t")
    assert len(d) == 1 and d[0].label == "car" and d[0].box == pytest.approx((100, 100, 300, 200), abs=1.0)


def test_decode_empty():
    assert decode_yolov8(_out([(10, 10, 5, 5, 0, .01)]), ["a", "b", "c"], .35, .5, 1, (0, 0), (100, 100), "t") == []


def test_missing_model_file_gives_clear_error(tmp_path):
    with pytest.raises(ModelUnavailableError, match="not found"):
        OnnxYoloDetector(str(tmp_path / "nope.onnx"))


def _write_fixed_output_onnx(path, out):
    """Tiny real ONNX graph: output = constant YOLO-shaped tensor + 0 * sum(input). Exercises real onnxruntime inference."""
    onnx = pytest.importorskip("onnx")
    from onnx import TensorProto, helper, numpy_helper
    inp = helper.make_tensor_value_info("images", TensorProto.FLOAT, [1, 3, 640, 640])
    outp = helper.make_tensor_value_info("output0", TensorProto.FLOAT, list(out.shape))
    nodes = [helper.make_node("ReduceSum", ["images"], ["s"], keepdims=0), helper.make_node("Mul", ["s", "zero"], ["z"]),
             helper.make_node("Add", ["c", "z"], ["output0"])]
    graph = helper.make_graph(nodes, "fixed", [inp], [outp], [numpy_helper.from_array(out, "c"), numpy_helper.from_array(np.zeros((), np.float32), "zero")])
    model = helper.make_model(graph, opset_imports=[helper.make_opsetid("", 13)]); model.ir_version = 8
    onnx.save(model, str(path))


def test_onnx_detector_end_to_end_with_real_inference(tmp_path):
    pytest.importorskip("onnxruntime", reason="onnxruntime not installed or unusable (optional: pip install -r requirements-vision.txt)")
    lb, r, pad = letterbox(Image.new("RGB", (960, 480)), 640)
    x1, y1, x2, y2 = [v * r for v in (100, 100, 300, 200)]
    out = _out([((x1 + x2) / 2 + pad[0], (y1 + y2) / 2 + pad[1], x2 - x1, y2 - y1, 1, .9)]); p = tmp_path / "m.onnx"
    _write_fixed_output_onnx(p, out)
    det = OnnxYoloDetector(str(p), ["a", "car", "c"], conf=.35)
    res = det.detect(Image.new("RGB", (960, 480)))
    assert len(res) == 1 and res[0].label == "car" and res[0].model == "onnx:m.onnx" and res[0].box == pytest.approx((100, 100, 300, 200), abs=1.0)
    from vehicleiq.services.pipeline import analyze
    a = analyze(Image.new("RGB", (960, 480)), det)         # full pipeline with the real ONNX session
    assert a.vehicle_category == "car" and a.identification.generic_mode and a.components
