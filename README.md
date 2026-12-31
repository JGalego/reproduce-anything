<p align="center"><img src="docs/banner.svg" alt="reproduce-anything: bug report in, failing test out. Three pinned beetles labeled with real bugs." width="100%"></p>

<h3 align="center">"Works on my machine" is not an answer.</h3>

<p align="center">
<a href="#catch-your-first-bug">Quick start</a> · <a href="#what-counts-as-caught">How it decides</a> · <a href="bench/README.md">Benchmark</a> · <a href="#safe-by-design">Safety</a>
</p>

Every bug fix starts with the same chore: making the bug happen. Hand that part over. Give `reproduce` a GitHub issue, a stack trace or a CI log, and it
hands back **one small pytest test that fails because of that bug**. If it can't, it tells you what it tried.

## A bug from 2022, caught in 33 seconds

In May 2022 someone [told RDFLib](https://github.com/RDFLib/rdflib/issues/1967) that a query over a long list dies with "maximum recursion depth". It was fixed in
December 2026. We gave `reproduce` that issue and the code from just before the fix. It wrote this, for 12 cents:

```python
def test_select_all_items_of_long_list() -> None:
    """A property path over a long RDF list yields every item of the list."""
    size = 2000
    graph = Graph()
    nodes = [EX.list] + [BNode() for _ in range(size - 1)]
    for index, node in enumerate(nodes):
        rest = nodes[index + 1] if index + 1 < size else RDF.nil
        graph.add((node, RDF.first, Literal(index)))
        graph.add((node, RDF.rest, rest))

    # The list itself is well-formed.
    assert len(Collection(graph, EX.list)) == size

    result = graph.query(
        "SELECT ?item WHERE { ex:list rdf:rest*/rdf:first ?item . }",
        initNs={"ex": EX, "rdf": RDF},
    )

    assert sorted(row[0].toPython() for row in result) == list(range(size))
```

On the old code it fails every time. With RDFLib's real fix, which the tool never saw, it passes every time.

**We tried 20 real bugs like this one. It caught 19.** The median took 64 seconds and 19 cents. [See all 20 tests, including the one that got away.](bench/README.md)

## Catch your first bug

You need Docker, git, [uv](https://docs.astral.sh/uv/) and [Claude Code](https://claude.com/claude-code), signed in. Issue links also need the
[GitHub CLI](https://cli.github.com/). From the root of this repository:

```sh
uv tool install .
reproduce https://github.com/OWNER/REPO/issues/123
```

```console
REPRODUCED: failed 5 of 5 runs with AssertionError
  shows: "the shares only add up to 9.99"
  test:  repro-out/test_split_bill_remainder.py  (belongs at tests/test_split_bill_remainder.py)
(21s, $0.05)
```

Other ways to feed it:

```sh
reproduce crash.log --repo . --commit HEAD~3      # a stack trace or CI log, against your own code
reproduce report.md --repo . --fix fix.patch      # and check that your fix turns the test green
pbpaste | reproduce - --repo .                    # whatever a user just sent you (macOS)
```

**Inside Claude Code**, add the skill and just say "reproduce issue 123":

```sh
cp -r skills/reproduce ~/.claude/skills/
```

## What counts as caught

Anyone can write a test that fails. The hard part is failing *for the right reason*, so the agent doesn't get to mark its own homework.

```mermaid
flowchart LR
    R[Bug report] --> A[Claude explores<br>in a sealed sandbox]
    A -->|submits a test| G{The gate<br>plain code}
    G -->|rejected, with the reason| A
    G -->|passes| J{Second look<br>separate Claude call}
    J -->|different bug| A
    J -->|same bug| T[Failing test]
    A -->|can't show it| N[Not reproduced,<br>and what was tried]
```

**The gate** runs the test on a clean copy of the project. To get through, it must:

- fail 5 times out of 5, with the same kind of error each time
- fail in the test itself, not through a broken import or setup
- be a single new test that overwrites nothing
- quote the exact words in the report that it demonstrates

**The second look** sees only the report, the test and its output, and it can only say no.

**Your fix is the final proof.** Pass it with `--fix` and the same test has to turn green. Without one, "reproduced" means it fails reliably and looks like the
reported bug.

## Safe by design

A bug report is text from a stranger, and reproducing it means running code. So:

- **No network, no privileges.** The agent's commands and every test run in a locked-down container with limits on memory, CPU and processes.
- **Claude stays outside it.** Its built-in tools are off. It can run a command in the sandbox, submit a test or give up, so it can't touch your files, and your
  credentials never enter the sandbox.
- **One exception:** installing the project needs the network, and runs the project's install scripts inside a container.

The report and the code Claude reads are sent to Anthropic, as in any Claude Code session.

## Options

| Option | What it does |
|---|---|
| `--repo` | Path or git URL. Defaults to the issue's repository, or the current folder. |
| `--commit` | A commit where the bug exists. Defaults to `HEAD`. Uncommitted changes are not included. |
| `--project` | Subfolder that holds the Python project, for monorepos. |
| `--fix` | A patch that fixes the bug. The test must pass with it. |
| `--budget` | Most the agent may spend, in USD. Defaults to 1.5. The second look is extra, usually a few cents. |
| `--model` | Claude model to use. Defaults to `claude-opus-5-6`. |
| `--out` | Where to put the test and the evidence. Defaults to `repro-out`. |

Exit code 0 means reproduced (and green with the fix, if you gave one). Anything else is non-zero.

## Not yet

This is an early prototype.

- **Python and pytest only.**
- **No heavyweights.** Projects that need PyTorch, TensorFlow, JAX or vLLM are refused as too large.
- **No outside help.** Bugs that need a database, a remote service, special hardware or another operating system usually end in "not reproduced".
- **Setup can fail.** Projects with unusual installs may not build.
- **Sandboxes stay on disk**, so the next run on the same commit is quick. To clear them: `docker rmi $(docker images -q reproduce-anything)`.

## Develop

```sh
uv run pytest     # under a second, no Docker or Claude needed
```

| File | Job |
|---|---|
| [`gate.py`](src/reproduce_anything/gate.py) | Decides what counts. Start here. |
| [`sandbox.py`](src/reproduce_anything/sandbox.py) | Builds and locks down the containers |
| [`agent.py`](src/reproduce_anything/agent.py) | The instructions Claude gets |
| [`server.py`](src/reproduce_anything/server.py) | The three tools Claude can use |
| [`judge.py`](src/reproduce_anything/judge.py) | The second look |

## License

[MIT](LICENSE)
