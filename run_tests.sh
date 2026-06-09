#!/bin/bash

echo "=========================================="
echo "运行 seal_workflow_api 单元测试"
echo "=========================================="

cd "$(dirname "$0")"

echo ""
echo "[1/3] 检查依赖..."
python3 -c "import pytest; import django; import rest_framework" 2>/dev/null
if [ $? -ne 0 ]; then
    echo "安装测试依赖..."
    pip3 install -r requirements-test.txt
fi

echo ""
echo "[2/3] 运行所有单元测试..."
python3 -m pytest tests/ -v

echo ""
echo "[3/3] 运行覆盖率报告..."
python3 -m pytest tests/ --cov=tests.models --cov-report=term-missing 2>/dev/null || echo "（覆盖率可选，如需报告请安装 pytest-cov）"

echo ""
echo "=========================================="
echo "测试完成！"
echo "=========================================="
