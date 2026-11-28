#!/usr/bin/env bash
set -euo pipefail

# 容器内使用独立配置目录，避免不同导出任务共享 LibreOffice 用户状态。
readonly default_image="agent-trace-lo:7.3"
readonly default_font_dir="$HOME/.local/share/fonts"

image="${SLIDES_LO_IMAGE:-$default_image}"
font_dir="${SLIDES_LO_FONT_DIR:-$default_font_dir}"
docker_bin="$(command -v docker || true)"

if [[ -z "$docker_bin" ]]; then
  echo "soffice: docker command not found" >&2
  exit 127
fi
if ! "$docker_bin" image inspect "$image" >/dev/null 2>&1; then
  echo "soffice: docker image not found: $image" >&2
  exit 127
fi
if [[ ! -d "$font_dir" ]]; then
  echo "soffice: font directory not found: $font_dir" >&2
  exit 2
fi

# 将调用目录映射到 /work；输入和输出路径应位于当前目录下。
exec "$docker_bin" run --rm --network none \
  --user "$(id -u):$(id -g)" \
  -e HOME=/tmp \
  -e LANG=C.UTF-8 \
  -e LC_ALL=C.UTF-8 \
  -v "$PWD:/work" \
  -v "$font_dir:/usr/share/fonts/truetype/host-fonts:ro" \
  -w /work \
  "$image" \
  /usr/bin/libreoffice \
  -env:UserInstallation=file:///tmp/lo-profile \
  "$@"
