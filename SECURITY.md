# Security policy

## Reporting
Report vulnerabilities in this project privately through GitHub's "Report a vulnerability" (Security tab).
Please do not open public issues for them. Issues in Rattle itself belong to the upstream project.

## What this project does and does not claim
- Unofficial and experimental. Not affiliated with Anthropic.
- Upstream states that Rattle is not security audited and must not be used to verify untrusted or
  malicious code. The same applies here.
- Not production ready. Linux x86-64 with AVX2 only.
- The index field `proofs: verified` is a record produced by the publisher's `rattle-package verify`; it is not a signature or an audit (see README).
- Archives are source code. Do not build packages you do not trust; upstream warns that a check does not defend against hostile build inputs.
