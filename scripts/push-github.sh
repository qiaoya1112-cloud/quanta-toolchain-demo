#!/bin/bash
# Push committed changes on the current branch to this project's GitHub repository.
set -euo pipefail

usage() {
  cat <<'EOF'
用法：bash scripts/push-github.sh [--check]

关闭 Clash、连接飞连后运行。推送当前分支中已经提交的内容。
--check  仅检查 GitHub 连接，不推送。
脚本仅对本次命令清除代理；不会自动提交文件或合并远程更改。
EOF
}

case "${1:-}" in
  -h|--help) usage; exit 0 ;;
  ''|--check) ;;
  *) usage >&2; exit 2 ;;
esac
if [ "$#" -gt 1 ]; then usage >&2; exit 2; fi

script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$script_dir/.."
repo_root="$(git rev-parse --show-toplevel)"
cd "$repo_root"

# Use the normal Git executable and authentication helpers. Do not change security
# software, TLS validation, persistent Git settings, or shell startup files.
unset http_proxy https_proxy all_proxy HTTP_PROXY HTTPS_PROXY ALL_PROXY
unset no_proxy NO_PROXY
direct_git() {
  git -c http.proxy= \
    -c http.https://github.com.proxy= \
    -c http.https://github.com/qiaoya1112-cloud/quanta-toolchain-demo.git.proxy= \
    -c http.version=HTTP/1.1 \
    -c http.lowSpeedLimit=1 -c http.lowSpeedTime=20 \
    -c pack.threads=1 -c pack.windowMemory=32m \
    -c pack.deltaCacheSize=16m -c pack.window=5 "$@"
}

failed() {
  local status="$1"
  printf '\n操作失败（退出码 %s）。\n' "$status" >&2
  if [ "$status" -eq 137 ]; then
    printf '%s\n' 'Git 进程被强制终止；代理和打包配置无法保证解决，需要检查本机进程终止原因。' >&2
  else
    printf '%s\n' '请查看上方错误：连接失败请检查飞连下的 GitHub 可达性；认证失败请通过 GitHub 凭据管理器或访问令牌登录。不要把令牌写进脚本或远程地址。' >&2
  fi
  exit "$status"
}

expected_url='https://github.com/qiaoya1112-cloud/quanta-toolchain-demo.git'
push_url="$(git remote get-url --push origin)"
if [ "$push_url" != "$expected_url" ]; then
  printf '%s\n' 'origin 推送地址与本项目 GitHub 地址不一致，请检查 git remote -v。' >&2
  exit 1
fi
branch="$(git symbolic-ref --quiet --short HEAD)" || {
  printf '%s\n' '当前处于游离 HEAD 状态，请先切换到需要推送的分支。' >&2
  exit 1
}
printf '目标：%s\n分支：%s\n正在检查直连 GitHub…\n' "$expected_url" "$branch"
direct_git ls-remote "$expected_url" HEAD >/dev/null || failed "$?"
if [ "${1:-}" = '--check' ]; then
  printf '%s\n' 'GitHub 直连读取成功。实际推送仍需具备仓库和分支的写入权限。'
  exit 0
fi

if [ -n "$(git status --porcelain)" ]; then
  printf '%s\n' '提示：存在尚未提交的文件；本次只推送已有提交。'
fi
printf '%s\n' '正在推送…'
# A normal push rejects a non-fast-forward update, preserving remote changes.
direct_git push --porcelain origin "HEAD:refs/heads/$branch" || failed "$?"
local_commit="$(git rev-parse HEAD)"
remote_line="$(direct_git ls-remote "$expected_url" "refs/heads/$branch")" || failed "$?"
remote_commit="${remote_line%%[[:space:]]*}"
if [ "$local_commit" != "$remote_commit" ]; then
  printf '%s\n' '推送命令已完成，但远程提交核对不一致，请检查远程分支。' >&2
  exit 1
fi
printf '推送成功，已核实 GitHub %s：%s\n' "$branch" "$local_commit"
