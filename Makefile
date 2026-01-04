.PHONY: claude codex gemini test test-watch format print-tree

CLAUDE_CODE_VERSION ?= 2.0.71

claude:
	docker build -t kaytree-claude -f docker/Dockerfile --build-arg AI_TOOL=claude --build-arg CLAUDE_CODE_VERSION=$(CLAUDE_CODE_VERSION) .
	docker run -it --rm \
		-e COLORTERM=truecolor \
		-e TERM=xterm-256color \
		-v "$(shell pwd):/workspace/kaytree" \
		-v "/Users/kay/Documents/aitree/claudetree/data/sources:/workspace/previous_algorithm_sources" \
		-v "$(shell pwd)/AGENTS.md:/workspace/AGENTS.md:ro" \
		-w /workspace/kaytree \
		kaytree-claude \
		claude
		# -v "$(shell pwd)/../claudetree:/workspace/claudetree:ro" \
		# -v "$(shell pwd)/../codextree:/workspace/codextree:ro" \
		# -v "$(shell pwd)/../geminitree:/workspace/geminitree:ro" \

codex:
	docker build -t kaytree-codex -f docker/Dockerfile --build-arg AI_TOOL=codex .
	docker run -it --rm \
		-e COLORTERM=truecolor \
		-e TERM=xterm-256color \
		-v "$(shell pwd):/workspace/kaytree" \
		-v "$(HOME)/.codex:/home/node/.codex" \
		-w /workspace/kaytree \
		kaytree-codex \
		codex
		# -v "$(shell pwd)/../claudetree:/workspace/claudetree:ro" \
		# -v "$(shell pwd)/../codextree:/workspace/codextree:ro" \
		# -v "$(shell pwd)/../geminitree:/workspace/geminitree:ro" \

gemini:
	docker build -t kaytree-gemini -f docker/Dockerfile --build-arg AI_TOOL=gemini .
	docker run -it --rm \
		-e COLORTERM=truecolor \
		-e TERM=xterm-256color \
		-v "$(shell pwd):/workspace/kaytree" \
		-v "$(shell pwd)/AGENTS.md:/workspace/AGENTS.md:ro" \
		-v "gemini-cli-config:/home/node/.gemini" \
		-w /workspace/kaytree \
		kaytree-gemini \
		gemini
		# -v "$(shell pwd)/../claudetree:/workspace/claudetree:ro" \
		# -v "$(shell pwd)/../codextree:/workspace/codextree:ro" \
		# -v "$(shell pwd)/../geminitree:/workspace/geminitree:ro" \

test:
	uv run pytest

test-watch:
	uv run pytest-watcher . --now

format:
	uv run ruff format .
	uv run ruff check --fix .

print-tree:
	uv run python -m kaytree.cli print-tree data/init_converted init:self
