#!/bin/bash

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "=========================================="
echo "印章工作流 API 单元测试"
echo "=========================================="

if [ -z "$DJANGO_SETTINGS_MODULE" ]; then
    echo "错误: 请先设置 DJANGO_SETTINGS_MODULE 环境变量"
    echo "例如: export DJANGO_SETTINGS_MODULE=your_project.settings"
    echo ""
    echo "如果在本模块目录下独立运行测试，请使用: ./run_tests.sh --standalone"
    exit 1
fi

if [ "$1" == "--standalone" ]; then
    echo "运行独立测试模式..."
    export PYTHONPATH="$SCRIPT_DIR/..:$PYTHONPATH"
    export DJANGO_SETTINGS_MODULE="applications.tests.test_settings"
fi

echo ""
echo "运行所有测试..."
echo "------------------------------------------"

python -m pytest tests/ -v --tb=short "$@"

TEST_RESULT=$?

echo ""
echo "------------------------------------------"
if [ $TEST_RESULT -eq 0 ]; then
    echo "✅ 所有测试通过!"
else
    echo "❌ 测试失败，请查看上方错误信息"
fi
echo "=========================================="

exit $TEST_RESULT
