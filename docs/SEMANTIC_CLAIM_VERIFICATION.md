# Semantic claim assessment

SemanticClaimVerifier reads immutable evidence-version links and exact quote spans, checks for at least two distinct source hostnames, and calls an injected structured judge with only the claim and the cited source metadata/quotes. The judge must return an allowed verdict and only known link IDs.

A semantic model verdict is always persisted as NEEDS_REVIEW. It can never mark a scientific claim VERIFIED automatically. A human/independent reviewer must separately inspect source independence, methods, provenance, contradictions, and the actual documents. Distinct hostnames are a weak diversity signal, not proof of independent publishers or research groups. This module is a semantic triage/entailment assistant, not a scientific truth oracle.
