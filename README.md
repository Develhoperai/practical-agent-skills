# Practical Agent Skills

Offline, testable skills for human and agent-assisted workflows. Each skill includes a `SKILL.md` with its intended use, a Python standard-library tool, a data contract and fictional examples. No remote model, API key or dependency installation is required. See the individual evaluation for tested Python versions. A tool accepting an input does not prove its underlying facts.

**Use a skill:** copy its complete directory under `skills/` into your agent's configured skills directory, or open its `SKILL.md` and follow the local command directly. Keep the folder name unchanged. Automatic discovery and script execution depend on your agent and its permissions. Before using real inputs, review the tool and authorize the local data being read; don't send customer records to a model.

### Channel increment ledger
Use two complete order/spend ledgers and exposure counts to compare a treatment group with a control group. The procedure keeps a descriptive contribution difference separate from a causal claim. It requests corrections when inputs cannot be reconciled. It does not calculate a causal interval or authorize budget changes. The Python calculator includes exact fractions, duplicate checks and a refund-maturity gate.

From the repository root:
```sh
cd skills/channel-increment-ledger
python3 -I -B ledger.py --json examples/input.json
```
The fictional example yields `BOUNDED_TEST`, not permission to expand a campaign. Read the [contract](skills/channel-increment-ledger/CONTRACT.md) for mapping the input and interpreting the result.

**Measured scope:** in a preregistered local JSON comparison, 36 new scenarios produced 168 correct results in 168 tool/reference executions. On 5,000, 15,000 and 35,000 orders plus the same number of spend records, median elapsed time was 68, 133 and 265 ms here, versus 117, 277 and 605 ms for a separate SQLite implementation. This measures the tested high-volume JSON workload on one Mac. It is not a general speed guarantee, a claim about CSV, or a test of an agent’s ability to select a tool.

**Independent evaluation: 8.6/10.** Weighted scores (out of ten): added value 8.5 (25%); correctness 9.0 (20%); reliability 8.5 (15%); workflow synthesis 8.0 (10%); efficiency 8.5 (10%); usability 8.5 (10%); evidence, rights and privacy 8.5 (10%). The weighted total is 8.55, rounded to one decimal. This is a scoped engineering assessment, not a certification. Cold-start checks used Python 3.11, 3.13, 3.14 and 3.15 on macOS. Linux and Windows were not tested.

## Scope and license

These are decision-support procedures. They do not change your live systems. Tool-level correctness and speed are not evidence that every model will choose the right tool or interpret its outputs correctly. Performance depends on data shape, hardware, runtime and the comparison implementation.

Original project material: Apache License 2.0. See [LICENSE](LICENSE) and [NOTICE](NOTICE). Public technical references are linked for context only.
