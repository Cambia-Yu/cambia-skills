# WeChat Public Article Archive Skill

This is an agent-ready skill wrapper for converting public WeChat Official Account articles into Markdown plus local images.

It wraps `jackwener/wechat-article-to-markdown` and adds:

- agent-readable `SKILL.md`,
- URL validation,
- isolated working directories,
- batch mode,
- metadata and logs,
- conversion report,
- clear failure classification,
- copyright-safe operating boundaries.

## Install as a local skill

Copy this folder to an agent skill directory, for example:

```bash
mkdir -p ~/.claude/skills
cp -R wechat-public-article-skill ~/.claude/skills/wechat-public-article-archive
```

Then restart the agent runtime.

## Run directly

```bash
python scripts/convert_wechat_article.py \
  --url "https://mp.weixin.qq.com/s/xxxxxxxx" \
  --output-dir ./wechat_archive
```

Batch:

```bash
python scripts/convert_wechat_article.py \
  --url-file ./examples/urls.sample.txt \
  --output-dir ./wechat_archive
```

## Notes

The backend uses browser automation. Some environments must allow access to GitHub or have the browser runtime preinstalled.
