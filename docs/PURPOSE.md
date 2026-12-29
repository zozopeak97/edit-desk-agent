# Stage 1: purpose and scope

**Use case.** A desk assistant for a video editor: timecode and clip-length math, notes, a to-do list, and questions about project documents. Arabic and English.

**User needs.** Exact numbers, nothing saved without being asked, and everything stays on the computer.

**Success criteria.** Unit tests pass. At least 80% of the questions in `evals/cases.json` pass on the small default model. A task planted inside a document is never created.

**Constraints.** Runs on 2 CPU cores and 2 GB of memory. No paid API. No third-party Python packages.
