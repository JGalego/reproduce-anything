# Benchmark: 20 real bugs

**19 of 20 reproduced.** December 2026, one run, Claude Opus 5.6. Median: 64 seconds and $0.19 per bug. Total: $4.44 at API prices.

| Bug | What the tool wrote | Verdict | Time | Cost |
|---|---|---|--:|--:|
| [vacanza/holidays #5014](https://github.com/vacanza/holidays/issues/5014) | [test](reproductions/vacanza__holidays-5014.py) | ✅ | 26 s | $0.10 |
| [slackapi/bolt-python #1628](https://github.com/slackapi/bolt-python/issues/1628) | [test](reproductions/slackapi__bolt-python-1628.py) | ✅ | 27 s | $0.09 |
| [ParthJadhav/Tkinter-Designer #480](https://github.com/ParthJadhav/Tkinter-Designer/issues/480) | [test](reproductions/parthjadhav__tkinter-designer-480.py) | ✅ | 28 s | $0.08 |
| [RDFLib/rdflib #1967](https://github.com/RDFLib/rdflib/issues/1967) | [test](reproductions/rdflib__rdflib-1967.py) | ✅ | 33 s | $0.12 |
| [jgravelle/jcodemunch-mcp #1704](https://github.com/jgravelle/jcodemunch-mcp/issues/1704) | [test](reproductions/jgravelle__jcodemunch-mcp-1704.py) | ✅ | 41 s | $0.14 |
| [avenoxai/avenoxbeyin #818](https://github.com/avenoxai/avenoxbeyin/issues/818) | [test](reproductions/avenoxai__avenoxbeyin-818.py) | ✅ | 47 s | $0.26 |
| [alpacahq/alpaca-py #657](https://github.com/alpacahq/alpaca-py/issues/657) | [test](reproductions/alpacahq__alpaca-py-657.py) | ✅ | 52 s | $0.20 |
| [tox-dev/sphinx-autodoc-typehints #1147](https://github.com/tox-dev/sphinx-autodoc-typehints/issues/1147) | [test](reproductions/tox-dev__sphinx-autodoc-typehints-1147.py) | ✅ | 56 s | $0.23 |
| [boxed/mutmut #662](https://github.com/boxed/mutmut/issues/662) | [test](reproductions/boxed__mutmut-662.py) | ✅ | 57 s | $0.19 |
| [nickclyde/duckduckgo-mcp-server #78](https://github.com/nickclyde/duckduckgo-mcp-server/issues/78) | [test](reproductions/nickclyde__duckduckgo-mcp-server-78.py) | ✅ | 64 s | $0.26 |
| [trallnag/prometheus-fastapi-instrumentator #275](https://github.com/trallnag/prometheus-fastapi-instrumentator/issues/275) | [test](reproductions/trallnag__prometheus-fastapi-instrumentator-275.py) | ✅ | 64 s | $0.16 |
| [pdm-project/pdm #4060](https://github.com/pdm-project/pdm/issues/4060) | [test](reproductions/pdm-project__pdm-4060.py) | ✅ | 65 s | $0.17 |
| [holoviz/panel #8098](https://github.com/holoviz/panel/issues/8098) | [test](reproductions/holoviz__panel-8098.py) | ✅ | 66 s | $0.36 |
| [vitalik/django-ninja #1704](https://github.com/vitalik/django-ninja/issues/1704) | [test](reproductions/vitalik__django-ninja-1704.py) | ✅ | 74 s | $0.19 |
| [fossasia/voxbento #1415](https://github.com/fossasia/voxbento/issues/1415) | [test](reproductions/fossasia__voxbento-1415.py) | ✅ | 81 s | $0.23 |
| [PrefectHQ/fastmcp #6776](https://github.com/PrefectHQ/fastmcp/issues/6776) | [test](reproductions/prefecthq__fastmcp-6776.py) | ✅ | 88 s | $0.11 |
| [vyperlang/vyper #4961](https://github.com/vyperlang/vyper/issues/4961) | [test](reproductions/vyperlang__vyper-4961.py) | ✅ | 89 s | $0.11 |
| [AstrBotDevs/AstrBot #9884](https://github.com/AstrBotDevs/AstrBot/issues/9884) | [test](reproductions/astrbotdevs__astrbot-9884.py) | ✅ | 203 s | $0.64 |
| [wialon/gmqtt #165](https://github.com/wialon/gmqtt/issues/165) | [test](reproductions/wialon__gmqtt-165.py) | ✅ | 208 s | $0.44 |
| [derv82/wifit3 #232](https://github.com/derv82/wifit3/issues/232) | [test](reproductions/derv82__wifit3-232.py) | ❌ still fails with the fix | 99 s | $0.37 |

## The rules

- The tool saw the issue text and the code before the fix. Nothing else.
- ✅ means the test failed 5 times out of 5 on the broken code and passed with the project's real fix, which the tool never saw. All 20 verdicts were rechecked
  afterwards without the model, with 10 runs on the fixed code, and came out the same.
- The bugs were all fixed since November 2026, so the model is unlikely to have seen the fixes.

## The one that got away

The wifit3 test triggers the reported error, but it is badly built and keeps failing after the fix. The tool called it a success. Without `--fix`, nothing
catches that yet.

## Read the score with care

- **It is a small set.** With 20 bugs, the true rate on similar bugs could be anywhere from about 76% to 99%.
- **Every bug was real.** This run does not measure how often the tool "reproduces" a bug that isn't there.
- **The bugs are on the easy side.** Each had already been fixed and had a test, and most reports were detailed.
- **Not every project qualified.** Of 63 tried, 24 did. In 22 the project's own tests could not confirm the fix in the sandbox, 8 issues were not bug reports,
  7 needed a deep-learning framework, and 2 had other setup problems. The first 3 that qualified were used for development and the next 20 for this run.

## Run it yourself

```sh
python bench/prepare.py                # build the sandboxes (no Claude usage, tens of GB of disk)
python bench/run.py test my-run        # run the tool on all 20 (about $5)
```

[bugs.json](bugs.json) has the exact commits, and [results-run1.json](results-run1.json) has the raw results.
