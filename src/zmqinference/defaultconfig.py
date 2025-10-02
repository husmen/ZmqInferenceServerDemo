"""Default configuration file contents"""

# Remember to add tests for keys into test_zmqinference.py
DEFAULT_CONFIG_STR = """
[zmq]
pub_sockets = ["ipc:///tmp/zmqinference_pub.sock", "tcp://*:54528"]
rep_sockets = ["ipc:///tmp/zmqinference_rep.sock", "tcp://*:54529"]

[model]
model_path = "models/yolov8n.onnx"
confidence_threshold = 0.25
iou_threshold = 0.45
input_size = [640, 640]
device = "cpu"

[image_download]
timeout_seconds = 10
max_file_size_mb = 10
allowed_formats = ["jpg", "jpeg", "png", "webp"]
max_concurrent_downloads = 5

""".lstrip()
