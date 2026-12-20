.PHONY: setup lint fmt test check

setup:  ## 安装依赖并启用 git 钩子
	uv sync
	uv run pre-commit install

lint:  ## 检查代码风格
	uv run ruff check .
	uv run ruff format --check .

fmt:  ## 自动格式化
	uv run ruff check --fix .
	uv run ruff format .

test:  ## 运行测试
	uv run pytest -v

check: lint test  ## 提交前一键检查
