# Codex Reset Credits Skill

一个用于查询 Codex 重置额度的 Codex Skill。

它会读取本机 Codex 登录凭据，调用 ChatGPT/Codex 的 reset credits 接口，并把结果渲染成一张适合直接展示在聊天里的 SVG 状态卡片。

## 功能

- 查询当前可用的 Codex 重置次数
- 展示每条重置额度的发放时间、过期时间、剩余时间
- 按过期时间排序额度记录
- 按北京时间 `Asia/Shanghai` 计算所有可见时间、剩余时间和周期进度
- 输出自包含 SVG 图片
- 请求失败时也会生成错误态 SVG，方便在 Codex 中直接查看问题

## 效果预览

运行示例数据：

```bash
python3 scripts/codex_reset_credits_svg.py --sample --output codex-reset-credits-sample.svg
```

生成真实数据：

```bash
python3 scripts/codex_reset_credits_svg.py --output codex-reset-credits.svg
```

## 安装

把整个目录放到 Codex 的 skills 目录下：

```text
~/.codex/skills/codex-reset-credits
```

目录结构应类似：

```text
codex-reset-credits/
├── SKILL.md
├── README.md
└── scripts/
    └── codex_reset_credits_svg.py
```

安装后，在新的 Codex 会话中可以直接提出类似请求：

```text
查询我的 Codex 重置次数，并返回一张 SVG 图片。
```

## 命令行用法

```bash
python3 scripts/codex_reset_credits_svg.py [options]
```

常用参数：

```text
--output, -o       输出 SVG 文件路径，默认 codex-reset-credits.svg
--auth-path        指定 Codex auth.json 路径，默认 ~/.codex/auth.json
--timezone         指定 IANA 时区，默认 Asia/Shanghai
--sample           使用示例数据，不请求真实接口
```

示例：

```bash
python3 scripts/codex_reset_credits_svg.py \
  --output /tmp/codex-reset-credits.svg
```

指定其他时区：

```bash
python3 scripts/codex_reset_credits_svg.py \
  --timezone America/Vancouver \
  --output /tmp/codex-reset-credits.svg
```

## 工作原理

脚本会读取：

```text
~/.codex/auth.json
```

并使用其中的：

- `tokens.access_token`
- `tokens.account_id`，如果存在

请求接口：

```text
https://chatgpt.com/backend-api/wham/rate-limit-reset-credits
```

随后把接口返回的 `available_count` 和 `credits` 渲染为 SVG。

## 安全说明

这个 skill 不会把 token 写入 SVG，也不会把认证信息输出到终端。

但它会读取本机的 Codex 登录凭据并请求 ChatGPT 后端接口，因此请注意：

- 不要把 `~/.codex/auth.json` 上传到 GitHub
- 不要在 issue、README、截图中暴露 access token
- 只在你自己的可信设备上运行真实查询

## 排错

如果没有生成真实额度，常见原因包括：

- `~/.codex/auth.json` 不存在
- Codex 登录已过期
- `auth.json` 中缺少 `tokens.access_token`
- 网络请求失败
- 接口返回 HTTP 错误

脚本遇到这些情况时仍会生成一张错误态 SVG，里面会显示简短错误信息。

## 开发提示

本 skill 只依赖 Python 标准库：

- `json`
- `urllib`
- `datetime`
- `pathlib`
- `zoneinfo`

不需要额外安装第三方依赖。
