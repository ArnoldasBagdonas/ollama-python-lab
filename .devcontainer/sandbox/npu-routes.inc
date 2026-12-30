location = /terminal-openapi.json {
    resolver 127.0.0.11 valid=10s ipv6=off;
    set $runner sandbox-runner:8000;
    proxy_pass http://$runner/openapi.json;
}

location ~ ^/(openapi\.json|npu/(models|inspect-reference|transcribe))$ {
    resolver 127.0.0.11 valid=10s ipv6=off;
    set $npu_bridge workspace:8766;
    proxy_pass http://$npu_bridge;
    proxy_read_timeout 240s;
}
