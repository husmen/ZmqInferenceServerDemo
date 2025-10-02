"""Default configuration file contents"""

# Remember to add tests for keys into test_zmqinference.py
DEFAULT_CONFIG_STR = """
[zmq]
pub_sockets = ["ipc:///tmp/zmqinference_pub.sock", "tcp://*:54528"]
rep_sockets = ["ipc:///tmp/zmqinference_rep.sock", "tcp://*:54529"]

""".lstrip()
