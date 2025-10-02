#!/bin/bash -l
set -e
if [ "$#" -eq 0 ]; then
  exec zmqinference -v docker_config.toml
else
  exec "$@"
fi
