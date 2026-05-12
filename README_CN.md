# PaperLens

[English README](README.md)

PaperLens 是一个规划中的、可审计的论文阅读助手。它被设计为通用工具，而不是
VibeResearch 专用包。

第一阶段实现目标是一个本地 Python CLI，可以：

- 从本地 PDF、arXiv ID、DOI、标题或 URL 解析论文输入。
- 通过可插拔 parser 后端解析论文文本和元数据。
- 生成 `skim`、`quick`、`standard`，以及后续的 `deep` 阅读输出。
- 保留稳定 JSON artifacts，用于索引、比较和外部 adapter。
- 导出 card 和 snippet，但不直接写入外部 workspace。

## Architecture

PaperLens 将阅读深度和分析 profile 分开。

Depths:

- `skim`：判断一篇论文是否值得继续看。
- `quick`：生成紧凑的一页阅读卡片。
- `standard`：生成六节详细报告。
- `deep`：增加 claim/evidence、公式、实验、复现和更强的比较。

Profiles:

- `default`
- `reviewer`
- `reproduction`
- `idea`
- `related-work`

core package 不应该硬编码 project wiki、shared knowledge 或私有 workspace 路径。
这些集成属于 adapters。

可选 parser 后端：

```bash
python -m pip install "paperlens[parse-pymupdf]"
PYTHONPATH=src python -m paperlens parse --paper PL-2026-0001 --backend pymupdf

python -m pip install "paperlens[parse-docling]"
PYTHONPATH=src python -m paperlens parse --paper PL-2026-0001 --backend docling
PYTHONPATH=src python -m paperlens parse --paper PL-2026-0001 --backend docling-ocr
```

`docling` 是较重的可选依赖。普通 `docling` backend 默认关闭 OCR，适合带嵌入文本的
PDF。对于扫描版或图片型 PDF，使用 `docling-ocr`；第一次使用时可能会下载或初始化
OCR/model 权重。

LLM-backed reading 使用 OpenAI-compatible API。对于 Ollama 或 LM Studio 这类本地
OpenAI-compatible server，API key 是可选的：

```bash
export PAPERLENS_LLM_PROVIDER="local-openai"
export PAPERLENS_LLM_MODEL="..."
export PAPERLENS_LLM_BASE_URL="http://localhost:11434/v1"
PYTHONPATH=src python -m paperlens llm check
PYTHONPATH=src python -m paperlens read --paper PL-2026-0001 --mode standard --generator llm
```

Metadata resolution:

```bash
PYTHONPATH=src python -m paperlens resolve 1706.03762
PYTHONPATH=src python -m paperlens resolve https://doi.org/10.1145/1234567.1234568
PYTHONPATH=src python -m paperlens resolve "Attention Is All You Need"
PYTHONPATH=src python -m paperlens add --resolve 1706.03762
PYTHONPATH=src python -m paperlens add --resolve "Attention Is All You Need"
PYTHONPATH=src python -m paperlens add --resolve https://doi.org/10.1145/1234567.1234568
PYTHONPATH=src python -m paperlens fetch 1706.03762 --parse --read --mode standard
PYTHONPATH=src python -m paperlens fetch https://example.org/open-paper.pdf --title "Known Open Paper"
PYTHONPATH=src python -m paperlens read --paper PL-2026-0001 --mode deep --profile reviewer --venue ieee
```

DOI 和标题解析在可用时使用 Crossref。设置 `PAPERLENS_CROSSREF_MAILTO` 可以进入
Crossref 的 polite API pool。
较弱的 Crossref 标题匹配会被拒绝，并回退到你提供的标题。

远程 OpenAI-compatible provider 需要配置 key：

```bash
export PAPERLENS_LLM_MODEL="..."
export PAPERLENS_LLM_API_KEY="..."
export PAPERLENS_LLM_BASE_URL="https://api.openai.com/v1"
PYTHONPATH=src python -m paperlens llm check
PYTHONPATH=src python -m paperlens read --paper PL-2026-0001 --mode standard --generator llm
```

## Status

这个仓库处于 early scaffold stage。接口会先围绕 schemas 稳定下来，再继续补 parser 和
LLM backends。

Current accepted stage:

- Stage 0：repository scaffold。
- Stage 1：local library 和 paper record。
- Stage 2：local PDF ingest。
- Stage 2.5：metadata resolution、Crossref enrichment、resolved add flow 和
  remote PDF fetch。
- Stage 3：parser adapter MVP，包含 low-fidelity fallback。
- Stage 4：quick reading scaffold，使用 offline extractive generator。
- Stage 5：standard 六节报告 scaffold，使用 offline extractive generator。
- Stage 6：lightweight local query，并注入 related-work context。
- Stage 7：deep/profile scaffolds，并支持 confidential search exclusion。
- Stage 8：offline rubric registry scaffold，并支持 reviewer venue selection。
- Stage 9：JSON、Markdown card、wiki snippet 和 shared card export contract。

Next target:

- LLM/parser backend integration，然后是 VibeResearch adapter。

参见 [docs/USAGE.md](docs/USAGE.md) 了解本地 workflow，
[docs/ACCEPTANCE.md](docs/ACCEPTANCE.md) 了解 staged acceptance，
[docs/RELEASE.md](docs/RELEASE.md) 了解 release preflight。

## Development

```bash
python -m compileall src tests
PYTHONPATH=src python -m paperlens --version
PYTHONPATH=src python -m paperlens modes
PYTHONPATH=src python -m paperlens schemas
PYTHONPATH=src python scripts/acceptance_smoke.py
python -m pytest
```
