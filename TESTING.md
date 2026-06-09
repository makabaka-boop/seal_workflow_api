# 印章工作流 API 单元测试说明

## 概述

本模块包含印章工作流 API 的完整单元测试套件，覆盖核心业务逻辑、数据校验、接口处理等关键代码路径。

## 测试覆盖范围

### 1. 模型层测试 (test_models.py)
- **SealApplication 模型**
  - 软删除功能
  - 提交申请（正常场景 + 异常场景）
  - 归还印章
  - 完成归还
  - 取消申请
  - 各种状态转换的边界校验

- **ApprovalRecord 模型**
  - 会签节点审批人数设置
  - 超时检测（自动通过/自动驳回/自动关闭）
  - 审批通过（顺序审批/会签审批）
  - 审批驳回
  - 退回申请人
  - 转交审批
  - 节点流转逻辑
  - 权限校验
  - 重复审批校验

- **ApprovalAction 模型**
  - 基础字段验证

### 2. 序列化器测试 (test_serializers.py)
- **SealApplication 系列序列化器**
  - 列表/详情序列化字段验证
  - 创建序列化器数据校验
  - 必填字段校验

- **ApprovalRecord 系列序列化器**
  - 审批记录序列化验证
  - 审批操作序列化器校验

- **InventoryTask 系列序列化器**
  - 盘点任务创建数据校验
  - 时间范围校验
  - 盘点范围校验（部门/印章类型/指定印章）
  - 盘点项状态校验

### 3. 视图层测试 (test_views.py)
- **SealApplicationViewSet**
  - 列表查询（管理员/普通用户/审批人权限）
  - 创建申请
  - 提交申请
  - 取消申请
  - 归还印章
  - 完成归还（管理员权限）
  - 我的申请
  - 待我审批
  - 统计数据
  - 软删除

- **ApprovalRecordViewSet**
  - 审批通过
  - 审批驳回
  - 退回申请人
  - 转交审批
  - 我的待审批
  - 参数校验和异常处理

- **StatisticsViewSet**
  - 待审批统计
  - 超时流程统计（管理员权限）
  - 印章使用频率统计（支持日期范围）

### 4. 过滤器测试 (test_filters.py)
- **SealApplicationFilter**
  - 按部门、印章、申请人、状态等字段过滤
  - 日期范围过滤
  - 借用日期范围过滤

## 测试特性

### Mock 隔离策略
- 所有外部依赖模块（users、seals、workflow、audit）均通过 mock 隔离
- 数据库操作使用 Django 测试框架的内存数据库
- 时间相关测试使用 mock 固定时间点

### 测试场景覆盖
- ✅ 正常业务流程
- ✅ 边界条件
- ✅ 异常分支
- ✅ 权限控制
- ✅ 参数校验
- ✅ 状态转换验证

## 运行测试

### 方式一：在完整 Django 项目中运行（推荐）

1. 确保 `applications` app 已添加到项目的 `INSTALLED_APPS`
2. 在项目根目录运行：

```bash
# 运行所有测试
python manage.py test applications.tests

# 运行指定测试文件
python manage.py test applications.tests.test_models

# 运行指定测试类
python manage.py test applications.tests.test_models.SealApplicationModelTest

# 运行指定测试方法
python manage.py test applications.tests.test_models.SealApplicationModelTest.test_submit_draft_application_success

# 显示详细输出
python manage.py test applications.tests -v 2

# 生成覆盖率报告（需安装 coverage）
coverage run manage.py test applications.tests
coverage report -m
```

### 方式二：使用 pytest 运行

如果项目配置了 pytest-django：

```bash
# 运行所有测试
pytest applications/tests/ -v

# 运行指定文件
pytest applications/tests/test_models.py -v

# 显示覆盖率
pytest applications/tests/ --cov=applications --cov-report=term-missing
```

### 方式三：使用测试脚本

```bash
# 赋予执行权限
chmod +x run_tests.sh

# 运行测试（需在完整 Django 项目环境中）
./run_tests.sh
```

## 测试文件结构

```
seal_workflow_api/
├── tests/
│   ├── __init__.py
│   ├── base.py              # 测试基类和 Mock 对象
│   ├── conftest.py          # pytest 配置
│   ├── test_settings.py     # 独立测试设置
│   ├── urls.py              # 测试 URL 配置
│   ├── test_models.py       # 模型单元测试
│   ├── test_serializers.py  # 序列化器测试
│   ├── test_views.py        # 视图/API 测试
│   └── test_filters.py      # 过滤器测试
├── run_tests.sh             # 测试运行脚本
└── TESTING.md               # 本文档
```

## 添加新测试

### 测试规范

1. **命名规范**
   - 测试文件：`test_*.py`
   - 测试类：`*Test`
   - 测试方法：`test_*`

2. **测试结构**
   - 每个测试类继承自 `BaseTestCase` 或 `django.test.TestCase`
   - 使用 `setUp()` 方法准备测试数据
   - 每个测试方法只测试一个功能点

3. **Mock 使用**
   - 外部依赖使用 `unittest.mock.patch` 隔离
   - 常用 mock 对象在 `base.py` 中定义

4. **断言规范**
   - 使用明确的断言方法
   - 验证状态变更、方法调用、返回值等

### 示例

```python
from .base import BaseTestCase
from unittest.mock import patch, MagicMock

class MyNewTest(BaseTestCase):
    def setUp(self):
        super().setUp()
        # 准备测试数据
    
    def test_some_feature(self):
        # 1. 准备
        mock_obj = MagicMock()
        
        # 2. 执行
        result = mock_obj.some_method()
        
        # 3. 断言
        self.assertEqual(result, expected_value)
        mock_obj.some_method.assert_called_once()
```

## 测试最佳实践

1. **测试独立性**：每个测试用例应该独立运行，不依赖其他测试的结果
2. **可读性**：测试代码应该清晰易读，测试方法名要描述清楚测试内容
3. **覆盖边界**：不仅测试正常场景，还要测试边界条件和异常场景
4. **快速反馈**：单元测试应该快速运行，避免复杂的集成测试
5. **持续维护**：代码变更时同步更新测试

## 常见问题

### Q: 测试运行时提示缺少模块？
A: 确保在完整的 Django 项目环境中运行测试，所有依赖 app（users、seals、workflow、audit）都已安装。

### Q: 如何只运行失败的测试？
A: 使用 `--failfast` 参数或 pytest 的 `--lf` 选项。

### Q: 测试数据库如何配置？
A: Django 测试框架会自动创建测试数据库，测试完成后自动删除。建议使用 SQLite 内存数据库加快测试速度。

## 维护说明

- 新增功能时同步添加单元测试
- Bug 修复时先添加失败的测试用例，再修复代码
- 定期检查测试覆盖率，确保核心业务逻辑覆盖率 > 80%
- 重构代码时确保测试全部通过
