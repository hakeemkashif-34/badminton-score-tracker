#!/usr/bin/env bash
# Makes the gRPC code from the .proto files. The made code is committed, so
# this is only needed after changing a .proto file.
#
# Needs protoc, protoc-gen-go, protoc-gen-go-grpc and pip install grpcio-tools.
#   brew install protobuf
#   go install google.golang.org/protobuf/cmd/protoc-gen-go@v1.36.10
#   go install google.golang.org/grpc/cmd/protoc-gen-go-grpc@v1.5.1
set -euo pipefail
cd "$(dirname "$0")/.."

PROTOS="match.proto match_history.proto rules.proto"

# Go: each Go service has its own copy, so each builds on its own in Docker.
for module in scoreboard_server match_history; do
  mkdir -p "$module/pb"
  maps=""
  for proto in $PROTOS; do
    maps="$maps,M$proto=badminton-score-tracker/$module/pb"
  done
  protoc -I proto \
    --go_out="$module/pb" --go_opt=paths=source_relative"$maps" \
    --go-grpc_out="$module/pb" --go-grpc_opt=paths=source_relative"$maps" \
    $PROTOS
done

# Python: imported as badminton_tracker.protos. protoc writes "import match_pb2",
# so point those imports at the package.
python -m grpc_tools.protoc -I proto \
  --python_out=badminton_tracker/protos --grpc_python_out=badminton_tracker/protos $PROTOS
for made in badminton_tracker/protos/*_pb2*.py; do
  sed -i.bak -E 's/^import ([a-z_]+_pb2) as/from badminton_tracker.protos import \1 as/' "$made"
  rm "$made.bak"
done
echo "Made the gRPC code."
