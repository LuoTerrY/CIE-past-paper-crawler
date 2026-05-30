# CIE 真题下载器

这个工具可以帮你从 Frank 的 CIE 工坊（cie.fraft.cn）下载 IGCSE 和 A-Level 的历年真题和答案。

推荐下载skill到agent，方便管理下载文件，同时不需要敲复杂指令。

## 用法

装依赖：

```
pip install -r requirements.txt
```

运行：

```
python cie_crawler.py
```

默认会从 2001 年到现在所有科目所有考季的试卷都下一遍。如果你只想下某科某几年的，可以加参数：

```
python cie_crawler.py --subjects 0580 --year-start 2020
```

这样只下数学（0580）2020 年以后的试卷。

```
python cie_crawler.py --subjects 0580 9709 --year-start 2022 --seasons Jun Nov
```

这样下ig数学和al数学 2022 年以后的夏季和冬季试卷。

所有可用的参数：

| 参数 | 作用 | 默认值 |
|------|------|--------|
| `--subjects` | 科目代码，多个用空格隔开 | 全部科目 |
| `--year-start` | 从哪年开始 | 2001 |
| `--year-end` | 到哪年结束 | 今年 |
| `--seasons` | 考季（Mar Jun Nov） | 三个都下 |
| `--output` | 保存到哪个目录 | ./cie_papers |
| `--delay` | 每次请求间隔秒数 | 1.5 |
| `--subject-delay` | 换科目时的额外间隔 | 3.0 |

## 注意事项

网站有访问频率限制，脚本已经做了限流处理，如果遇到 429 错误会自动等待重试。已经下载过的文件不会重复下载。

## 作为 Claude Code Skill 安装

如果你想在 Claude Code 里直接用，可以这样装：

```
npx skills add LuoTerrY/CIE-past-paper-crawler --subdir skill
```

装好之后在 Claude Code 里说"帮我下 9618 2024 年的试卷"就会自动跑了。

