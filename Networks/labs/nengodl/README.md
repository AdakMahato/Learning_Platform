# NengoDL laboratories (optional, separate environment)

The Cognitive Computing course app runs on Python 3.11 with NumPy 2.4 and **never imports NengoDL or TensorFlow**. The laboratory scripts in this folder run in a separate, optional **Python 3.10, CPU-only**
environment that you create yourself. Do not install these packages into the course's own environment: NengoDL 3.6.0 needs TensorFlow 2.10, which needs NumPy 1.x and protobuf below 3.20, and that conflicts
with the app's requirements.

## Scripts
| Script | Lab | What it writes |
|---|---|---|
| `snn_temporal_order.py` | CC7-M7 (CLO3): train a small spiking network in NengoDL on a temporal-order task | `snn_result.json` (a compact result: schema, versions, seed, run time, two configurations, per-case predictions) |
| `snn_tuning.py` | CC7-M7 (G1 tuning): choose between up to three spiking designs on validation cases, then score the chosen one once on the test cases | `snn_tuning_result.json` (`ccbench.snntune.v1`) |
| `lmu_delay_memory.py` | CC8-M7 (G2): a Legendre Memory Unit that must recall the input 10 steps ago; compare memory horizon and order | `lmu_delay_memory_result.json` (`ccbench.lmu.v1`) |
| `spa_retrieval.py` | CC5-M6 (G3): optimise a Nengo semantic-pointer role-filler retrieval network, with hard (look-alike) and easy cases | `spa_retrieval_result.json` (`ccbench.spa.v1`) |
| `spa_temporal_memory.py` | CC6-M7 (G4): a semantic-pointer working memory through a delay and a distractor, with a time-indexed trace | `spa_temporal_memory_result.json` (`ccbench.spatime.v1`) |
| `lab_common.py` | shared protocol of the four selection labs (selection rule, option parsing, result writing); no heavy imports | - |

**The protocol of the four selection labs.** Every candidate is trained on the training cases only and scored on the validation cases; the best validation score selects the candidate (ties go to fewer
trainable parameters, then to the one listed first - the objective and the tie-break are written into the result file); only the selected candidate is trained again and scored once on the test cases. The file
lists each candidate's validation predictions and the selected model's test predictions, never the other candidates' test predictions. Each script takes `--candidates` (2 or 3), `--epochs` (at most 12), `--seed`,
`--mode` and `--out`; `--dump-fixture` prints the task's fixture hash and test ids without needing NengoDL.

The files in `reference/` (`snn_temporal_order_reference.json`, `snn_tuning_reference.json`, `lmu_delay_memory_reference.json`, `spa_retrieval_reference.json`, `spa_temporal_memory_reference.json`) are **reference results**: the outputs of those scripts, run by the maintainer in the environment below with `--mode reference_run` and the default options. Analysing it earns credit for
interpreting a result, not for running NengoDL yourself.

## The environment (verified, 2026-10-28)
These are the versions the scripts and the reference result were produced with (see `requirements-nengodl.txt`): Python 3.10, NumPy 1.23.5, protobuf 3.19.6, TensorFlow 2.10.1, Nengo 3.2.0, NengoDL 3.6.0.
One way to create it (conda is assumed; any Python 3.10 virtual environment works):

    conda create -n cc_nengodl python=3.10
    conda activate cc_nengodl
    pip install -r labs/nengodl/requirements-nengodl.txt

Run a lab from the repository root, in that environment:

    python labs/nengodl/snn_temporal_order.py --out snn_result.json

On a laptop CPU the default runs took about nine seconds (`snn_temporal_order.py`), fourteen (`snn_tuning.py`), fifteen (`spa_retrieval.py`), thirty-four (`lmu_delay_memory.py`) and fifty-six to fifty-nine seconds (`spa_temporal_memory.py`) in the maintainer's runs; yours will differ. GPUs are not needed and are not supported by this specification
(TensorFlow 2.10 is the last release with native-Windows GPU support, and nothing here depends on one).

## Honest limits
* The course cannot verify that a result file came from a real run on your machine: this is self-study, not a proctored or authenticated run. The course app checks that the file is well formed, consistent
  with its own task and internally consistent, and recomputes every metric from the predictions.
* NengoDL 3.6.0 (January 2023) is the last release; the environment is frozen, not current.
* The scripts use only synthetic data generated from a fixed seed. Nothing is downloaded.
* Two documented adaptations: the LMU lab removes the official example's hidden-to-hidden recurrence so that the Legendre memory is the only memory (otherwise a short horizon can still learn the task through the recurrence); the
  semantic-pointer labs use `nengo.spa.Vocabulary` (Nengo 3.2.0) with a fixed seed, and their "hard" cases are look-alike fault codes built into the vocabulary on purpose.
* Outcomes are what the runs gave, not what would teach best: the tuning lab ends in a three-way tie on validation (the smaller model is chosen), and the temporal lab's untrained memory is already strong on short delays.
