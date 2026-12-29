#!/bin/sh
set -eu
# Resolve the ingress-only alias. Do not listen on the execution-facing interface.
VIEWS3D_FRONT_IP=$(getent hosts views3d-front | awk 'NR == 1 {print $1}')
test -n "$VIEWS3D_FRONT_IP"
export VIEWS3D_FRONT_IP
envsubst '${VIEWS3D_FRONT_IP}' </etc/nginx/views3d.conf.template >/tmp/views3d.conf
exec nginx -g 'daemon off;' -c /etc/nginx/nginx.conf
