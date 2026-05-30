---
name: cie-crawler
description: >
  Download CIE (Cambridge IGCSE/A-Level) past papers from cie.fraft.cn.
  Use this skill whenever the user mentions CIE, Cambridge, IGCSE, A-Level exam papers,
  真题, 试卷, 答案, mark scheme, past papers, pastpapers, or any 4-digit CIE subject code
  (0455, 0580, 9709, 9618, etc.) in the context of downloading or organizing exam materials.
  Also triggers when the user references cie.fraft.cn, Frank的CIE工坊, or existing CIE
  crawler files.
---

# CIE Past Papers Crawler

Downloads Cambridge IGCSE and A-Level past papers, mark schemes, and grade thresholds from cie.fraft.cn and saves them to your computer.

## How it works

The bundled script `{skill_dir}/scripts/cie_crawler.py` does all the crawling. You just need to figure out what the user wants and run the script with the right arguments.

## Figuring out what the user wants

当你看到用户提到 CIE 真题，就从他们说的话里提取这些信息：

**Subject_code** — 4位数字，比如 0455（经济）、0580（数学）、9709（高数）、9618（计算机）。这个是必填的，如果用户没说就问他们。

**year** — 比如 2024、2025。用户可能会说"2024到2025年"，那就两年都要。也是必填的。

**season** — 春季/二三月的对应 Mar，夏季/五六月对应 Jun，冬季/十十一月对应 Nov。用户不说的话就三个都下。

**paper_code** — "paper 1" "第一卷" 这种就是 component 1。如果用户说"1和2卷"那就都下。

**file_type** — qp 是试卷，ms 是答案/mark scheme，gt 是分数线，er 是考官报告。默认下 qp 和 ms。

举个例子：
- "0455 2025年 paper 1" → 科目 0455，年份 2025，试卷 1
- "9709 2024夏季 all papers" → 科目 9709，年份 2024，考季 Jun
- "0580 2024到2025年所有试卷和答案" → 科目 0580，年份 2024 和 2025，类型 qp 和 ms

如果不确定用户说的是什么，就问清楚，别瞎猜。

## Running the script

脚本位置：`{skill_dir}/scripts/cie_crawler.py`

用 Bash 运行，比如：

```
python "{skill_dir}/scripts/cie_crawler.py" --subjects 0455 --year-start 2025 --seasons Jun Nov
```

脚本会自动处理限流（遇到 429 会等待重试），已经下载过的文件也会跳过。

## 告诉用户结果

跑完之后跟用户说：
- 下了多少个文件
- 有没有失败的
- 文件存到哪个文件夹了
- 如果有失败的，可以再跑一次试试

## 注意事项

这个脚本需要有 `requests` 库。如果用户没装，你先装一下：`pip install requests`
