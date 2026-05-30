# CIE Past Papers Crawler

Download IGCSE and A-Level past papers and mark schemes from [Frank的CIE工坊](https://cie.fraft.cn/).

## Usage

```bash
pip install -r requirements.txt
python cie_crawler.py [options]
```

### Options

| Argument | Description | Default |
|----------|-------------|---------|
| `--output, -o` | Output directory | `./cie_papers` |
| `--year-start` | Start year | `2001` |
| `--year-end` | End year | current year |
| `--seasons` | Seasons (`Mar`, `Jun`, `Nov`) | all |
| `--subjects` | Subject codes (e.g., `0580 9709`) | all subjects |
| `--delay` | Base delay between requests (seconds) | `1.5` |
| `--subject-delay` | Extra delay between subjects (seconds) | `3.0` |

### Examples

```bash
# Download all subjects, all years
python cie_crawler.py

# Download specific subject (0580 - Mathematics) for recent years
python cie_crawler.py --subjects 0580 --year-start 2020

# Download multiple subjects
python cie_crawler.py --subjects 0580 9709 9618 --year-start 2022 --seasons Jun Nov
```

## Notes

- Rate limiting is built in — the crawler respects server limits with exponential backoff.
- Already downloaded files are skipped automatically.
