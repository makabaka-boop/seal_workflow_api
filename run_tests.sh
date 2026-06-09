#!/bin/bash
set -e

cd "$(dirname "$0")"

echo "========================================="
echo "  印章借用审批工作流 - 单元测试"
echo "========================================="

if ! python3 -c "import pytest" 2>/dev/null; then
    echo "安装测试依赖..."
    python3 -m pip install -r requirements-test.txt
fi

echo ""
echo "运行全部单元测试..."
echo ""

python3 -m pytest tests/ -v --tb=short "$@"

echo ""
echo "测试完成！"
